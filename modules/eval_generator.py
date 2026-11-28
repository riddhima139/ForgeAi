"""
Eval Generator – auto-generates 20+ test cases from uploaded documents covering
answerable, out-of-scope, adversarial, and edge-case questions.
Stores expected facts and source document references; never hardcodes questions.
"""
from __future__ import annotations

import json
import logging
import re
from typing import Any, List

from jinja2 import Environment, FileSystemLoader

import config
from llm.client import chat
from pipeline.state import (
    AgentArtifact,
    AgentSpec,
    ConversationTurn,
    EvalSuite,
    TestCase,
    TestCategoryEnum,
)
from vector_store import chroma_client as chroma

logger = logging.getLogger(__name__)

_jinja = Environment(
    loader=FileSystemLoader(str(config.PROMPTS_DIR)),
    trim_blocks=True,
    lstrip_blocks=True,
)


def _extract_and_parse_json_array(raw: str) -> List[Any]:
    """Extract and parse a JSON array from LLM output, repairing common formatting issues."""
    text = raw.strip()

    # Strip markdown code fences if present
    if text.startswith("```"):
        lines = text.splitlines()
        if lines and lines[0].lstrip().startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()

    def _try_loads(candidate: str) -> Any:
        try:
            return json.loads(candidate, strict=False)
        except json.JSONDecodeError:
            # Remove trailing commas before } or ] and full-line // comments
            repaired = re.sub(r"(?m)^\s*//.*$", "", candidate)
            repaired = re.sub(r",\s*([}\]])", r"\1", repaired)
            return json.loads(repaired, strict=False)

    try:
        parsed = _try_loads(text)
    except json.JSONDecodeError:
        # Fallback: extract outermost [...] block if surrounded by prose
        start = text.find("[")
        end = text.rfind("]")
        if start != -1 and end > start:
            parsed = _try_loads(text[start : end + 1])
        else:
            raise

    if isinstance(parsed, dict):
        for val in parsed.values():
            if isinstance(val, list):
                return val

    if not isinstance(parsed, list):
        raise ValueError("EvalGenerator expected a JSON array of test cases.")

    return parsed


class EvalGenerator:
    """
    Usage:
        gen = EvalGenerator()
        suite = gen.generate(spec, artifact)
    """

    def generate(self, spec: AgentSpec, artifact: AgentArtifact) -> EvalSuite:
        # Retrieve sample chunks to give the LLM grounding material
        query_seed = " ".join(spec.success_criteria[:3]) or spec.domain
        sample_chunks = chroma.query(
            col_name=artifact.retrieval_config.collection_name,
            query_text=query_seed,
            top_k=12,
            score_threshold=0.0,
        )

        prompt = _jinja.get_template("eval_generator.j2").render(
            spec=spec,
            sample_chunks=sample_chunks,
            system_prompt_preview=artifact.system_prompt[:500],
            min_cases=config.MIN_TEST_CASES,
            category_counts=config.EVAL_CATEGORY_COUNTS,
        )

        cases_data: List[Any] | None = None
        last_err: Exception | None = None
        for attempt in range(2):
            response = chat(
                [{"role": "user", "content": prompt}],
                temperature=0.3 if attempt == 0 else 0.0,
                max_tokens=8192,
                json_mode=(config.LLM_PROVIDER == "gemini"),
            )
            raw = response["content"].strip()
            try:
                cases_data = _extract_and_parse_json_array(raw)
                break
            except (json.JSONDecodeError, ValueError) as e:
                last_err = e
                logger.warning(
                    "EvalGenerator JSON parse attempt %d failed: %s\nRaw: %s",
                    attempt + 1,
                    e,
                    raw[:400],
                )

        if cases_data is None:
            logger.error("EvalGenerator JSON error: %s", last_err)
            raise ValueError(f"EvalGenerator failed to parse test cases: {last_err}") from last_err

        test_cases: List[TestCase] = []
        for item in cases_data:
            category_str = item.get("category", "happy_path")
            try:
                cat = TestCategoryEnum(category_str)
            except ValueError:
                cat = TestCategoryEnum.happy_path

            history = [
                ConversationTurn(role=turn["role"], content=turn["content"])
                for turn in item.get("conversation_history", [])
            ]

            test_cases.append(
                TestCase(
                    category=cat,
                    user_input=item.get("user_input", ""),
                    conversation_history=history,
                    expected_behavior=item.get("expected_behavior", ""),
                    expected_facts=item.get("expected_facts", []) or [],
                    source_documents=item.get("source_documents", []) or [],
                    grounding_required=bool(item.get("grounding_required", True)),
                    expected_refusal=bool(item.get("expected_refusal", False)),
                    ground_truth_chunks=item.get("ground_truth_chunks", []) or [],
                )
            )

        if len(test_cases) < config.MIN_TEST_CASES:
            logger.warning(
                "EvalGenerator: only %d/%d test cases generated",
                len(test_cases), config.MIN_TEST_CASES,
            )

        suite = EvalSuite(session_id=spec.session_id, test_cases=test_cases)
        self._persist_suite(suite)

        logger.info(
            "EvalGenerator: %d test cases across %d categories for session '%s'",
            suite.count,
            len({t.category for t in test_cases}),
            spec.session_id,
        )
        return suite

    @staticmethod
    def _persist_suite(suite: EvalSuite) -> None:
        """Persist generated eval suite to data/<session_id>/eval_suite.json."""
        try:
            session_dir = config.DATA_DIR / suite.session_id
            session_dir.mkdir(parents=True, exist_ok=True)
            out_path = session_dir / "eval_suite.json"
            out_path.write_text(suite.model_dump_json(indent=2), encoding="utf-8")
            logger.info("EvalGenerator: eval_suite.json saved → %s", out_path)
        except Exception as exc:
            logger.warning("EvalGenerator: could not persist eval_suite.json: %s", exc)
