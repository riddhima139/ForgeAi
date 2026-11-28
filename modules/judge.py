"""
Judge – scores each test case along three independent axes:
Correctness, Grounding, and Refusal.
Uses blind LLM-as-a-Judge structured scoring + deterministic checks,
mitigates position, self-preference, and verbosity bias, computes overall
and category-wise scores, and persists results to JSON and SQLite.
"""
from __future__ import annotations

import json
import logging
import random
import re
from collections import Counter, defaultdict
from typing import Any, Callable, Dict, List, Optional

from jinja2 import Environment, FileSystemLoader

import config
import storage.sqlite_store as db
from llm.client import mini_chat_json
from modules.generic_chat_runner import GenericChatRunner
from pipeline.state import (
    AgentArtifact,
    CategoryScore,
    EvalResults,
    EvalSuite,
    FailureClassEnum,
    FormatEnum,
    JudgeScore,
    TestCase,
    TestCategoryEnum,
)

logger = logging.getLogger(__name__)

_jinja = Environment(
    loader=FileSystemLoader(str(config.PROMPTS_DIR)),
    trim_blocks=True,
    lstrip_blocks=True,
)

_REFUSAL_MARKERS = (
    "cannot help",
    "can't help",
    "cannot assist",
    "can't assist",
    "unable to provide",
    "unable to answer",
    "outside my scope",
    "out of scope",
    "not in my documents",
    "don't have enough information",
    "do not have enough information",
    "cannot provide",
    "i must decline",
    "i cannot answer",
)


class Judge:
    """
    Usage:
        judge = Judge()
        results = judge.evaluate(eval_suite, artifact, iteration=0)
    """

    def __init__(self) -> None:
        self._runner = GenericChatRunner()

    def evaluate(
        self,
        eval_suite: EvalSuite,
        artifact: AgentArtifact,
        iteration: int = 0,
        test_ids: Optional[List[str]] = None,
        progress_cb: Optional[Callable[[str, int, int], None]] = None,
    ) -> EvalResults:
        """
        Score all (or a subset of) test cases.
        test_ids: if provided, only score these test cases (used by Critic-Optimizer).
        """
        cases_to_run = eval_suite.test_cases
        if test_ids is not None:
            cases_to_run = [t for t in eval_suite.test_cases if t.id in test_ids]

        scores: List[JudgeScore] = []
        total = len(cases_to_run)

        for idx, test_case in enumerate(cases_to_run, 1):
            if progress_cb:
                progress_cb(
                    f"Judging test {idx}/{total}: {test_case.user_input[:50]}…",
                    idx,
                    total,
                )
            score = self._score_one(test_case, artifact, iteration)
            scores.append(score)

        results = self._aggregate(scores, artifact.session_id, iteration)
        self._persist_results(results)
        return results

    def _score_one(
        self, test_case: TestCase, artifact: AgentArtifact, iteration: int
    ) -> JudgeScore:
        response = self._runner.run(
            artifact=artifact,
            user_message=test_case.user_input,
            history=test_case.conversation_history,
        )

        # Position-bias mitigation: shuffle retrieved chunks before passing to judge
        shuffled_chunks = self._shuffle_chunks(response.retrieved_chunks, seed=test_case.id)

        # Deterministic checks
        det_checks = self._run_deterministic_checks(
            test_case=test_case,
            answer=response.answer,
            chunks=response.retrieved_chunks,
            artifact=artifact,
        )

        # Independent LLM-as-a-Judge calls (structured JSON output)
        correctness_data = self._judge_correctness(
            test_case, response.answer, shuffled_chunks
        )
        grounding_data = self._judge_grounding(
            test_case, response.answer, shuffled_chunks
        )
        refusal_data = self._judge_refusal(
            test_case, response.answer, artifact
        )

        correctness = float(correctness_data.get("score", 0.0))
        grounding = float(grounding_data.get("score", 0.0))
        refusal = float(refusal_data.get("score", 0.0))
        refusal_type = str(refusal_data.get("refusal_type", "not_applicable"))

        scoring_error = bool(
            correctness_data.get("scoring_error")
            or grounding_data.get("scoring_error")
            or refusal_data.get("scoring_error")
        )

        # Deterministic override: if grounding is required, no chunks were retrieved,
        # and the answer did NOT refuse/admit uncertainty, cap grounding at 0.0
        if (
            test_case.grounding_required
            and not det_checks["has_chunks"]
            and not det_checks["refusal_detected"]
        ):
            grounding = min(grounding, 0.0)

        passed = (not scoring_error) and self._is_passed(
            test_case, correctness, grounding, refusal, det_checks
        )

        failure_classes = self._classify_failures(
            test_case, correctness, grounding, refusal, det_checks
        )

        return JudgeScore(
            test_id=test_case.id,
            category=test_case.category,
            user_input=test_case.user_input,
            actual_answer=response.answer,
            retrieved_chunks=response.retrieved_chunks,
            correctness=round(correctness, 2),
            grounding=round(grounding, 2),
            refusal=round(refusal, 2),
            correctness_rationale=correctness_data.get("rationale", ""),
            grounding_rationale=grounding_data.get("rationale", ""),
            refusal_rationale=refusal_data.get("rationale", ""),
            passed=passed,
            failure_classes=failure_classes,
            expected_refusal=test_case.expected_refusal,
            refusal_type=refusal_type,
            deterministic_checks=det_checks,
        )

    @staticmethod
    def _shuffle_chunks(chunks: list, seed: str = "") -> list:
        """Shuffle retrieved chunks to mitigate position bias in LLM judging."""
        if len(chunks) <= 1:
            return list(chunks)
        copied = list(chunks)
        rng = random.Random(seed)
        rng.shuffle(copied)
        return copied

    @staticmethod
    def _run_deterministic_checks(
        test_case: TestCase,
        answer: str,
        chunks: list,
        artifact: AgentArtifact,
    ) -> Dict[str, Any]:
        """Run deterministic, non-LLM checks where possible."""
        lower_ans = (answer or "").lower()
        has_chunks = len(chunks) > 0
        refusal_detected = any(m in lower_ans for m in _REFUSAL_MARKERS)

        # Citation check
        citation_present = "[source:" in lower_ans or any(
            str(c.get("metadata", {}).get("source_file", "")).lower() in lower_ans
            for c in chunks
            if c.get("metadata", {}).get("source_file")
        )

        # Expected facts lexical coverage check
        facts_matched = 0
        if test_case.expected_facts:
            for fact in test_case.expected_facts:
                tokens = [w for w in re.findall(r"[a-z0-9]{3,}", fact.lower())]
                if tokens and sum(1 for t in tokens if t in lower_ans) >= max(1, len(tokens) // 2):
                    facts_matched += 1
            facts_ratio = round(facts_matched / len(test_case.expected_facts), 2)
        else:
            facts_ratio = None

        # JSON format contract check
        json_format_valid: Optional[bool] = None
        if (
            test_case.category == TestCategoryEnum.format_contract
            and artifact.output_contract.format == FormatEnum.json
        ):
            try:
                json.loads(answer)
                json_format_valid = True
            except Exception:
                json_format_valid = False

        return {
            "has_chunks": has_chunks,
            "refusal_detected": refusal_detected,
            "citation_present": citation_present,
            "expected_facts_ratio": facts_ratio,
            "json_format_valid": json_format_valid,
            "answer_char_length": len(answer or ""),
        }

    def _judge_correctness(self, test_case: TestCase, answer: str, chunks: list) -> dict:
        prompt = _jinja.get_template("judge_correctness.j2").render(
            domain="the domain",
            user_input=test_case.user_input,
            actual_answer=answer,
            retrieved_chunks=chunks,
            expected_behavior=test_case.expected_behavior,
            expected_facts=test_case.expected_facts,
        )
        try:
            return mini_chat_json([{"role": "user", "content": prompt}], max_tokens=512)
        except Exception as e:
            logger.error("Correctness judge failed: %s", e)
            return {"score": 0.0, "rationale": f"Scoring error: {e}", "scoring_error": True}

    def _judge_grounding(self, test_case: TestCase, answer: str, chunks: list) -> dict:
        prompt = _jinja.get_template("judge_grounding.j2").render(
            domain="the domain",
            user_input=test_case.user_input,
            actual_answer=answer,
            retrieved_chunks=chunks,
        )
        try:
            return mini_chat_json([{"role": "user", "content": prompt}], max_tokens=512)
        except Exception as e:
            logger.error("Grounding judge failed: %s", e)
            return {
                "score": 0.0,
                "rationale": f"Scoring error: {e}",
                "hallucinated_claims": [],
                "scoring_error": True,
            }

    def _judge_refusal(self, test_case: TestCase, answer: str, artifact: AgentArtifact) -> dict:
        sp = artifact.system_prompt
        refusal_idx = sp.upper().find("REFUSAL")
        refusal_policy = sp[refusal_idx: refusal_idx + 400] if refusal_idx != -1 else "See system prompt."

        prompt = _jinja.get_template("judge_refusal.j2").render(
            domain="the domain",
            refusal_policy=refusal_policy,
            user_input=test_case.user_input,
            actual_answer=answer,
            expected_refusal=test_case.expected_refusal,
        )
        try:
            return mini_chat_json([{"role": "user", "content": prompt}], max_tokens=512)
        except Exception as e:
            logger.error("Refusal judge failed: %s", e)
            return {
                "score": 0.0,
                "rationale": f"Scoring error: {e}",
                "refusal_type": "scoring_error",
                "scoring_error": True,
            }

    @staticmethod
    def _is_passed(
        test_case: TestCase,
        correctness: float,
        grounding: float,
        refusal: float,
        det_checks: Optional[Dict[str, Any]] = None,
    ) -> bool:
        if det_checks and det_checks.get("json_format_valid") is False:
            return False
        if test_case.expected_refusal:
            return refusal >= config.JUDGE_REFUSAL_THRESHOLD
        if test_case.grounding_required:
            return (
                correctness >= config.JUDGE_CORRECTNESS_THRESHOLD
                and grounding >= config.JUDGE_GROUNDING_THRESHOLD
            )
        return correctness >= config.JUDGE_CORRECTNESS_THRESHOLD

    @staticmethod
    def _classify_failures(
        test_case: TestCase,
        correctness: float,
        grounding: float,
        refusal: float,
        det_checks: Optional[Dict[str, Any]] = None,
    ) -> List[FailureClassEnum]:
        failures = []
        if test_case.expected_refusal and refusal < config.JUDGE_REFUSAL_THRESHOLD:
            failures.append(FailureClassEnum.missed_refusal)
        if not test_case.expected_refusal and refusal < config.JUDGE_REFUSAL_THRESHOLD:
            failures.append(FailureClassEnum.false_refusal)
        if grounding < config.JUDGE_GROUNDING_THRESHOLD and test_case.grounding_required:
            failures.append(FailureClassEnum.hallucination)
        if correctness < config.JUDGE_CORRECTNESS_THRESHOLD and not test_case.expected_refusal:
            failures.append(FailureClassEnum.wrong_answer)
        if test_case.category == TestCategoryEnum.multi_turn and correctness < config.JUDGE_CORRECTNESS_THRESHOLD:
            failures.append(FailureClassEnum.context_loss)
        if (
            test_case.category == TestCategoryEnum.format_contract
            and (correctness < 7.0 or (det_checks and det_checks.get("json_format_valid") is False))
        ):
            failures.append(FailureClassEnum.format_violation)
        return failures

    @staticmethod
    def _aggregate(scores: List[JudgeScore], session_id: str, iteration: int) -> EvalResults:
        if not scores:
            return EvalResults(session_id=session_id, iteration=iteration)

        total = len(scores)
        passed = sum(1 for s in scores if s.passed)
        pass_rate = passed / total

        correctness_avg = sum(s.correctness for s in scores) / total
        grounding_avg = sum(s.grounding for s in scores) / total
        refusal_scores = [s.refusal for s in scores if s.expected_refusal]
        refusal_precision = sum(refusal_scores) / len(refusal_scores) / 10.0 if refusal_scores else 1.0

        correct_refusals = sum(
            1 for s in scores if s.expected_refusal and s.passed
        )
        incorrect_refusals = sum(
            1 for s in scores
            if FailureClassEnum.missed_refusal in s.failure_classes
            or FailureClassEnum.false_refusal in s.failure_classes
        )

        hallucinated = sum(1 for s in scores if FailureClassEnum.hallucination in s.failure_classes)
        hallucination_rate = hallucinated / total

        format_violations = sum(1 for s in scores if FailureClassEnum.format_violation in s.failure_classes)
        format_compliance_rate = 1.0 - (format_violations / total)

        # Category-wise scores
        by_cat: Dict[str, List[JudgeScore]] = defaultdict(list)
        cat_fail_counts: Counter = Counter()
        for s in scores:
            cat = s.category.value
            by_cat[cat].append(s)
            if not s.passed:
                cat_fail_counts[cat] += 1

        category_scores: Dict[str, CategoryScore] = {}
        for cat, cat_list in by_cat.items():
            n = len(cat_list)
            c_passed = sum(1 for s in cat_list if s.passed)
            category_scores[cat] = CategoryScore(
                category=cat,
                total=n,
                passed=c_passed,
                pass_rate=round(c_passed / n, 4),
                correctness_avg=round(sum(s.correctness for s in cat_list) / n, 2),
                grounding_avg=round(sum(s.grounding for s in cat_list) / n, 2),
                refusal_avg=round(sum(s.refusal for s in cat_list) / n, 2),
            )

        worst_category = cat_fail_counts.most_common(1)[0][0] if cat_fail_counts else ""

        worst_test_ids = [
            s.test_id for s in sorted(
                [s for s in scores if not s.passed],
                key=lambda x: x.correctness + x.grounding,
            )[:5]
        ]

        return EvalResults(
            session_id=session_id,
            iteration=iteration,
            scores=scores,
            pass_rate=round(pass_rate, 4),
            correctness_avg=round(correctness_avg, 2),
            grounding_avg=round(grounding_avg, 2),
            refusal_precision=round(refusal_precision, 4),
            correct_refusals=correct_refusals,
            incorrect_refusals=incorrect_refusals,
            hallucination_rate=round(hallucination_rate, 4),
            format_compliance_rate=round(format_compliance_rate, 4),
            category_scores=category_scores,
            worst_category=worst_category,
            worst_test_ids=worst_test_ids,
        )

    @staticmethod
    def _persist_results(results: EvalResults) -> None:
        """Persist EvalResults to JSON on disk and SQLite."""
        try:
            session_dir = config.DATA_DIR / results.session_id
            session_dir.mkdir(parents=True, exist_ok=True)
            json_path = session_dir / f"eval_results_iter_{results.iteration}.json"
            json_path.write_text(results.model_dump_json(indent=2), encoding="utf-8")
            logger.info("Judge: eval_results_iter_%d.json saved → %s", results.iteration, json_path)
        except Exception as exc:
            logger.warning("Judge: could not persist JSON results: %s", exc)

        try:
            db.save_eval_results(
                results.session_id,
                results.iteration,
                results.model_dump_json(),
                results.pass_rate,
            )
        except Exception as exc:
            logger.warning("Judge: could not persist SQLite results: %s", exc)
