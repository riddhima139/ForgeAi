"""
Critic-Optimizer – classifies failures (retrieval miss, prompt defect,
hallucination, wrong refusal), diagnoses root causes, applies targeted
configuration patches without regenerating the entire agent, re-runs the
complete evaluation set, compares before/after scores, and maintains
detailed iteration logs. Maximum 3 iterations.
"""
from __future__ import annotations

import json
import logging
from typing import Any, Callable, Dict, List, Optional, Tuple

from jinja2 import Environment, FileSystemLoader

import config
import storage.sqlite_store as db
from llm.client import chat
from modules.agent_generator import AgentGenerator
from modules.judge import Judge
from pipeline.state import (
    AgentArtifact,
    EvalResults,
    EvalSuite,
    FailureClassEnum,
    PatchEntry,
    PatchLog,
)

logger = logging.getLogger(__name__)

_jinja = Environment(
    loader=FileSystemLoader(str(config.PROMPTS_DIR)),
    trim_blocks=True,
    lstrip_blocks=True,
)


class CriticOptimizer:
    """
    Usage:
        co = CriticOptimizer()
        final_artifact, patch_log, all_results = co.optimize(
            initial_results, eval_suite, artifact
        )
    """

    def __init__(self) -> None:
        self._generator = AgentGenerator()
        self._judge = Judge()

    def optimize(
        self,
        initial_results: EvalResults,
        eval_suite: EvalSuite,
        artifact: AgentArtifact,
        progress_cb: Optional[Callable[[str], None]] = None,
    ) -> Tuple[AgentArtifact, PatchLog, List[EvalResults]]:
        """
        Run up to MAX_OPTIMIZER_ITERATIONS improvement cycles.
        Re-runs the complete evaluation set each iteration and stops early if:
          - pass_rate >= PASS_RATE_TARGET
          - no actionable failures remain
          - no improvement occurs after applying patches
        Returns (final_artifact, patch_log, all_eval_results_per_iteration).
        """
        all_results: List[EvalResults] = [initial_results]
        patch_log = PatchLog(session_id=artifact.session_id)
        current_artifact = artifact
        current_results = initial_results

        for iteration in range(1, config.MAX_OPTIMIZER_ITERATIONS + 1):
            if current_results.pass_rate >= config.PASS_RATE_TARGET:
                if progress_cb:
                    progress_cb(
                        f"✅ Pass rate {current_results.pass_rate:.0%} ≥ target "
                        f"{config.PASS_RATE_TARGET:.0%}. Stopping early."
                    )
                break

            failed = current_results.failed_scores()
            if not failed:
                if progress_cb:
                    progress_cb("✅ No actionable failures remain. Stopping.")
                break

            if progress_cb:
                progress_cb(
                    f"Iteration {iteration}/{config.MAX_OPTIMIZER_ITERATIONS}: "
                    f"{len(failed)} failed test(s) (pass rate {current_results.pass_rate:.0%})"
                )

            # Classify failures, diagnose root causes, and generate targeted patches
            failure_analysis, patches = self._generate_patches(
                failed, current_artifact, eval_suite, iteration
            )

            if not patches:
                logger.info(
                    "CriticOptimizer: no actionable patches generated in iteration %d; stopping.",
                    iteration,
                )
                if progress_cb:
                    progress_cb("ℹ️ No actionable fixes remain. Stopping.")
                break

            before_pass_rate = current_results.pass_rate
            before_correctness = current_results.correctness_avg

            # Apply targeted patches incrementally (never regenerate the whole agent)
            candidate_artifact = current_artifact
            iter_entries: List[PatchEntry] = []
            for patch in patches:
                candidate_artifact = self._generator.apply_patch(candidate_artifact, patch)
                raw_fc = str(patch.get("failure_class", "PROMPT_DEFECT")).upper()
                try:
                    fc = FailureClassEnum(raw_fc)
                except ValueError:
                    fc = FailureClassEnum.prompt_defect

                entry = PatchEntry(
                    iteration=iteration,
                    failure_class=fc,
                    failure_category=patch.get("failure_category", ""),
                    test_ids_affected=patch.get("test_ids_affected", [s.test_id for s in failed]),
                    diagnosis=patch.get("diagnosis", ""),
                    patch_description=patch.get("patch_description", ""),
                    reason=patch.get("reason", ""),
                    patch_target=patch.get("patch_target", "system_prompt"),
                    before_pass_rate=before_pass_rate,
                    before_correctness=before_correctness,
                )
                iter_entries.append(entry)

            # Re-run the COMPLETE evaluation set to verify fixes and detect regressions
            if progress_cb:
                progress_cb(
                    f"Re-running complete evaluation set ({eval_suite.count} tests)…"
                )

            new_results = self._judge.evaluate(
                eval_suite=eval_suite,
                artifact=candidate_artifact,
                iteration=iteration,
                test_ids=None,
                progress_cb=lambda msg, i, t: progress_cb(msg) if progress_cb else None,
            )

            after_pass_rate = new_results.pass_rate
            after_correctness = new_results.correctness_avg

            # Record after-scores on each patch entry & persist to SQLite
            for entry in iter_entries:
                entry.after_pass_rate = after_pass_rate
                entry.after_correctness = after_correctness
                patch_log.patches.append(entry)
                try:
                    db.save_patch(
                        artifact.session_id,
                        iteration,
                        entry.failure_class.value,
                        entry.patch_description,
                    )
                except Exception as exc:
                    logger.warning("CriticOptimizer: failed to save patch to SQLite: %s", exc)

            improved = (
                after_pass_rate > before_pass_rate
                or (after_pass_rate == before_pass_rate and after_correctness > before_correctness)
            )

            iter_log_record: Dict[str, Any] = {
                "iteration": iteration,
                "failure_ids": [s.test_id for s in failed],
                "failure_analysis": failure_analysis,
                "changes": [
                    {
                        "failure_class": e.failure_class.value,
                        "category": e.failure_category,
                        "target": e.patch_target,
                        "diagnosis": e.diagnosis,
                        "patch_description": e.patch_description,
                        "reason": e.reason,
                    }
                    for e in iter_entries
                ],
                "before_scores": {
                    "pass_rate": before_pass_rate,
                    "correctness_avg": before_correctness,
                    "grounding_avg": current_results.grounding_avg,
                    "refusal_precision": current_results.refusal_precision,
                },
                "after_scores": {
                    "pass_rate": after_pass_rate,
                    "correctness_avg": after_correctness,
                    "grounding_avg": new_results.grounding_avg,
                    "refusal_precision": new_results.refusal_precision,
                },
                "improved": improved,
            }
            patch_log.iteration_logs.append(iter_log_record)
            all_results.append(new_results)

            logger.info(
                "CriticOptimizer iteration %d: pass_rate=%.0f%% (was %.0f%%), improved=%s",
                iteration,
                after_pass_rate * 100,
                before_pass_rate * 100,
                improved,
            )

            if not improved:
                if progress_cb:
                    progress_cb(
                        f"⏹️ No improvement in iteration {iteration} "
                        f"({after_pass_rate:.0%} vs {before_pass_rate:.0%}). Stopping."
                    )
                # Keep the higher-scoring artifact if the candidate regressed
                if after_pass_rate >= before_pass_rate:
                    current_artifact = candidate_artifact
                    current_results = new_results
                break

            current_artifact = candidate_artifact
            current_results = new_results

        self._persist_iteration_logs(patch_log)
        return current_artifact, patch_log, all_results

    # ── Internal ──────────────────────────────────────────────────────────────

    def _generate_patches(
        self,
        failed_scores,
        artifact: AgentArtifact,
        eval_suite: EvalSuite,
        iteration: int,
    ) -> Tuple[List[dict], List[dict]]:
        failures_ctx = []
        for score in failed_scores:
            tc = next(
                (t for t in eval_suite.test_cases if t.id == score.test_id), None
            )
            failures_ctx.append(
                {
                    "test_id": score.test_id,
                    "category": score.category.value,
                    "user_input": score.user_input,
                    "actual_answer": score.actual_answer[:400],
                    "correctness": score.correctness,
                    "grounding": score.grounding,
                    "refusal": score.refusal,
                    "expected_behavior": tc.expected_behavior if tc else "",
                    "retrieved_chunks": score.retrieved_chunks,
                }
            )

        prompt = _jinja.get_template("critic_optimizer.j2").render(
            domain=artifact.session_id,
            system_prompt=artifact.system_prompt,
            retrieval_config=artifact.retrieval_config,
            failures=failures_ctx,
            iteration=iteration,
        )

        response = chat(
            [{"role": "user", "content": prompt}],
            temperature=0.0,
            max_tokens=2000,
        )
        raw = response["content"].strip()
        if raw.startswith("```"):
            parts = raw.split("```")
            raw = parts[1] if len(parts) > 1 else raw
            if raw.startswith("json"):
                raw = raw[4:]

        try:
            data = json.loads(raw.strip())
        except json.JSONDecodeError as e:
            logger.error("CriticOptimizer JSON error: %s", e)
            return [], []

        return data.get("failure_analysis", []) or [], data.get("patches", []) or []

    @staticmethod
    def _persist_iteration_logs(patch_log: PatchLog) -> None:
        """Persist iteration_logs.json to data/<session_id>/iteration_logs.json."""
        try:
            session_dir = config.DATA_DIR / patch_log.session_id
            session_dir.mkdir(parents=True, exist_ok=True)
            out_path = session_dir / "iteration_logs.json"
            out_path.write_text(patch_log.model_dump_json(indent=2), encoding="utf-8")
            logger.info("CriticOptimizer: iteration_logs.json saved → %s", out_path)
        except Exception as exc:
            logger.warning("CriticOptimizer: could not persist iteration_logs.json: %s", exc)
