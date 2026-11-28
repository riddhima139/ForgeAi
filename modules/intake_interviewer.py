"""
Intake Interviewer – transforms a raw brief + uploaded documents into:
  1. A fully-validated AgentSpec
  2. A structured RequirementsJSON (must-answer / must-refuse topics)
     persisted to data/<session_id>/requirements.json

Flow:
  1. Caller provides brief + raw document bytes
  2. Module extracts document summaries (topics, sample text) WITHOUT calling LLM
  3. Up to MAX_INTAKE_QUESTIONS clarifying questions are asked via LLM
  4. On completion, LLM produces AgentSpec JSON + RequirementsJSON in one shot
  5. Both are validated via Pydantic and persisted
"""
from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

from jinja2 import Environment, FileSystemLoader

import config
from llm.client import chat
from pipeline.state import AgentSpec, QAPair, RequirementsJSON, MustAnswerTopic, MustRefuseTopic
from vector_store.chunker import chunk_document, Chunk

logger = logging.getLogger(__name__)

_jinja = Environment(
    loader=FileSystemLoader(str(config.PROMPTS_DIR)),
    trim_blocks=True,
    lstrip_blocks=True,
)

# ── Document summary helpers ───────────────────────────────────────────────────

_STOPWORDS = {
    "the", "a", "an", "is", "are", "was", "were", "be", "been", "being",
    "have", "has", "had", "do", "does", "did", "will", "would", "could",
    "should", "may", "might", "shall", "must", "can", "this", "that", "these",
    "those", "and", "or", "but", "if", "in", "on", "at", "to", "for", "of",
    "with", "as", "by", "from", "it", "its", "not", "no", "so", "such",
}
_TOPIC_MIN_LEN = 4


def _extract_doc_summary(
    filename: str, raw_bytes: bytes, max_topics: int = 8
) -> Dict:
    """
    Extract lightweight metadata from a document without calling LLM:
      - char_count
      - top-N keyword topics (TF-based, stopword filtered)
      - sample text (first 500 chars)
    """
    chunks: List[Chunk] = chunk_document(
        raw_bytes=raw_bytes,
        filename=filename,
        domain="__intake__",
        session_id="__intake__",
    )
    full_text = " ".join(c.text for c in chunks)
    char_count = len(full_text)

    # Simple TF topic extraction (no external deps)
    words = re.findall(r"[a-zA-Z]{%d,}" % _TOPIC_MIN_LEN, full_text.lower())
    freq: Dict[str, int] = {}
    for w in words:
        if w not in _STOPWORDS:
            freq[w] = freq.get(w, 0) + 1
    topics = [w for w, _ in sorted(freq.items(), key=lambda x: -x[1])[:max_topics]]
    sample = full_text[:500].replace("\n", " ").strip()

    return {
        "filename": filename,
        "char_count": char_count,
        "topics": topics,
        "sample": sample,
        "chunks": chunks,
    }


# ── IntakeInterviewer ──────────────────────────────────────────────────────────

class IntakeInterviewer:
    """
    Drives the intake conversation.

    Usage (interactive mode — Streamlit):
        interviewer = IntakeInterviewer()
        question = interviewer.start(brief, files)
        while question:
            answer = get_user_input(question)
            question = interviewer.submit_answer(answer)
        spec = interviewer.compile_spec()
        req  = interviewer.requirements  # RequirementsJSON

    Usage (batch / test mode):
        spec = IntakeInterviewer().run_batch(brief, files, qa_pairs)
    """

    def __init__(self) -> None:
        self._brief: str = ""
        self._doc_summaries: List[Dict] = []
        self._qa_history: List[QAPair] = []
        self._pending_question: Optional[str] = None
        self._spec: Optional[AgentSpec] = None
        self._requirements: Optional[RequirementsJSON] = None

    # ── Public API ─────────────────────────────────────────────────────────────

    @property
    def requirements(self) -> Optional[RequirementsJSON]:
        return self._requirements

    def start(
        self,
        brief: str,
        files: List[Tuple[str, bytes]],
    ) -> Optional[str]:
        """
        Begin intake.
        :param brief: User's plain-text brief
        :param files: [(filename, raw_bytes), ...]
        Returns the first clarifying question (str) or None if brief is rich enough.
        """
        self._brief = brief
        self._doc_summaries = []
        for fname, raw in files:
            try:
                summary = _extract_doc_summary(fname, raw)
                self._doc_summaries.append(summary)
                logger.info(
                    "IntakeInterviewer: summarised '%s' – %d chars, topics: %s",
                    fname, summary["char_count"], summary["topics"],
                )
            except Exception as exc:
                logger.warning("IntakeInterviewer: could not summarise '%s': %s", fname, exc)
                self._doc_summaries.append({
                    "filename": fname,
                    "char_count": 0,
                    "topics": [],
                    "sample": "",
                    "chunks": [],
                })
        self._qa_history = []
        return self._next_step()

    def submit_answer(self, answer: str) -> Optional[str]:
        """
        Record the user's answer to the last question.
        Returns the next question (str) or None when spec is ready.
        """
        if self._pending_question is None:
            raise RuntimeError("No pending question. Call start() first.")
        self._qa_history.append(
            QAPair(question=self._pending_question, answer=answer)
        )
        self._pending_question = None
        return self._next_step()

    def compile_spec(self) -> AgentSpec:
        """Return the final AgentSpec. Raises if intake not yet complete."""
        if self._spec is None:
            raise RuntimeError(
                "Spec not ready. Keep answering questions until next_step returns None."
            )
        return self._spec

    def run_batch(
        self,
        brief: str,
        files: List[Tuple[str, bytes]],
        qa_pairs: Optional[List[QAPair]] = None,
    ) -> AgentSpec:
        """
        Non-interactive mode: inject pre-supplied Q&A pairs and compile spec.
        Useful for demos and unit tests.
        """
        self._brief = brief
        self._doc_summaries = []
        for fname, raw in files:
            try:
                self._doc_summaries.append(_extract_doc_summary(fname, raw))
            except Exception:
                self._doc_summaries.append({
                    "filename": fname, "char_count": 0,
                    "topics": [], "sample": "", "chunks": [],
                })
        self._qa_history = qa_pairs or []
        return self._force_compile()

    # ── Internal ───────────────────────────────────────────────────────────────

    def _render_prompt(self, needs_more_info: bool) -> str:
        tmpl = _jinja.get_template("intake.j2")
        return tmpl.render(
            brief=self._brief,
            doc_summaries=self._doc_summaries,
            qa_history=[qa.model_dump() for qa in self._qa_history],
            questions_asked=len(self._qa_history),
            max_questions=config.MAX_INTAKE_QUESTIONS,
            needs_more_info=needs_more_info,
        )

    def _next_step(self) -> Optional[str]:
        """Decide: ask another question, or compile the spec."""
        questions_asked = len(self._qa_history)

        if questions_asked >= config.MAX_INTAKE_QUESTIONS:
            self._force_compile()
            return None

        # Ask LLM whether we need more info
        needs_check_prompt = self._render_prompt(needs_more_info=True)
        try:
            response = chat(
                [{"role": "user", "content": needs_check_prompt}],
                temperature=0.0,
                max_tokens=256,
            )
        except Exception as exc:
            logger.error("IntakeInterviewer._next_step: LLM error: %s", exc)
            raise RuntimeError(f"LLM call failed during intake: {exc}") from exc

        content = response["content"].strip()

        # If the LLM returned a JSON block → it decided it has enough info
        if content.startswith("{") or "<<<REQUIREMENTS>>>" in content:
            self._parse_full_response(content)
            return None

        # Otherwise it returned a question
        self._pending_question = content
        return content

    def _force_compile(self) -> AgentSpec:
        """Force spec compilation regardless of question count."""
        prompt = self._render_prompt(needs_more_info=False)
        try:
            response = chat(
                [{"role": "user", "content": prompt}],
                temperature=0.0,
                max_tokens=2048,
            )
        except Exception as exc:
            logger.error("IntakeInterviewer._force_compile: LLM error: %s", exc)
            raise RuntimeError(f"LLM call failed during spec compilation: {exc}") from exc

        content = response["content"].strip()
        self._parse_full_response(content)
        return self._spec  # type: ignore[return-value]

    def _strip_fences(self, text: str) -> str:
        """Remove markdown code fences if present."""
        text = text.strip()
        if text.startswith("```"):
            lines = text.split("\n")
            # Remove first and last fence lines
            start = 1 if lines[0].startswith("```") else 0
            end = len(lines) - 1 if lines[-1].strip() == "```" else len(lines)
            text = "\n".join(lines[start:end]).strip()
        return text

    def _parse_full_response(self, raw: str) -> None:
        """
        Parse LLM output which may be:
          - Just a spec JSON (old path, single-output)
          - spec JSON <<<REQUIREMENTS>>> requirements JSON
        """
        raw = self._strip_fences(raw)

        if "<<<REQUIREMENTS>>>" in raw:
            parts = raw.split("<<<REQUIREMENTS>>>", 1)
            spec_json_str = self._strip_fences(parts[0].strip())
            req_json_str  = self._strip_fences(parts[1].strip())
        else:
            # Fallback: treat entire response as spec JSON only
            spec_json_str = raw
            req_json_str  = None

        self._parse_spec(spec_json_str)
        if req_json_str:
            try:
                self._parse_requirements(req_json_str)
            except Exception as exc:
                logger.warning(
                    "IntakeInterviewer: requirements.json parse failed (%s); "
                    "synthesising from AgentSpec", exc
                )
                self._synthesise_requirements_from_spec()
        else:
            self._synthesise_requirements_from_spec()

        # Persist requirements.json to disk
        self._persist_requirements()

    def _parse_spec(self, json_str: str) -> None:
        """Parse JSON response into AgentSpec and store."""
        try:
            data = json.loads(json_str)
        except json.JSONDecodeError as e:
            logger.error("IntakeInterviewer: failed to parse spec JSON: %s", e)
            raise ValueError(
                f"Agent spec JSON parsing failed: {e}\nRaw (first 400): {json_str[:400]}"
            ) from e

        # Merge doc names into knowledge_sources
        for ds in self._doc_summaries:
            fname = ds["filename"]
            if fname not in data.get("knowledge_sources", []):
                data.setdefault("knowledge_sources", []).append(fname)

        self._spec = AgentSpec(
            raw_brief=self._brief,
            qa_history=self._qa_history,
            **data,
        )
        logger.info(
            "IntakeInterviewer: spec compiled for domain '%s'", self._spec.domain
        )

    def _parse_requirements(self, json_str: str) -> None:
        """Parse RequirementsJSON from LLM output."""
        try:
            data = json.loads(json_str)
        except json.JSONDecodeError as e:
            raise ValueError(f"RequirementsJSON parse error: {e}") from e

        assert self._spec is not None
        # Inject session_id and qa_history from spec
        data["session_id"] = self._spec.session_id
        data.setdefault("qa_history", [qa.model_dump() for qa in self._qa_history])

        # Normalise must_answer / must_refuse lists
        must_answer = []
        for item in data.get("must_answer", []):
            if isinstance(item, dict):
                must_answer.append(MustAnswerTopic(**item))
            elif isinstance(item, str):
                must_answer.append(MustAnswerTopic(topic=item, rationale="Specified in brief"))
        data["must_answer"] = [m.model_dump() for m in must_answer]

        must_refuse = []
        for item in data.get("must_refuse", []):
            if isinstance(item, dict):
                must_refuse.append(MustRefuseTopic(**item))
            elif isinstance(item, str):
                must_refuse.append(MustRefuseTopic(topic=item, rationale="Out of scope per brief"))
        data["must_refuse"] = [m.model_dump() for m in must_refuse]

        self._requirements = RequirementsJSON(**data)
        self._spec = self._spec.model_copy(update={"requirements": self._requirements})
        logger.info(
            "IntakeInterviewer: RequirementsJSON compiled – %d must-answer, %d must-refuse",
            len(must_answer), len(must_refuse),
        )

    def _synthesise_requirements_from_spec(self) -> None:
        """Build a RequirementsJSON from the already-compiled AgentSpec as fallback."""
        assert self._spec is not None
        spec = self._spec
        must_answer = [
            MustAnswerTopic(
                topic=sc,
                rationale="Defined as success criterion in agent spec",
                example_questions=[],
            )
            for sc in spec.success_criteria
        ]
        must_refuse = [
            MustRefuseTopic(
                topic=oos,
                rationale="Defined as out-of-scope in agent spec",
                suggested_redirect="",
            )
            for oos in spec.out_of_scope
        ]
        self._requirements = RequirementsJSON(
            session_id=spec.session_id,
            domain=spec.domain,
            purpose=f"{spec.persona_name} — {spec.persona_role}",
            primary_audience="As described in brief",
            tone=spec.tone.value,
            language=spec.language,
            must_answer=must_answer,
            must_refuse=must_refuse,
            knowledge_sources=spec.knowledge_sources,
            tool_allowlist=spec.tool_allowlist,
            success_criteria=spec.success_criteria,
            out_of_scope=spec.out_of_scope,
            session_memory=spec.session_memory,
            qa_history=spec.qa_history,
        )
        self._spec = self._spec.model_copy(update={"requirements": self._requirements})

    def _persist_requirements(self) -> None:
        """Write requirements.json to data/<session_id>/requirements.json."""
        if self._requirements is None or self._spec is None:
            return
        try:
            session_dir = config.DATA_DIR / self._spec.session_id
            session_dir.mkdir(parents=True, exist_ok=True)
            req_path = session_dir / "requirements.json"
            req_path.write_text(
                self._requirements.model_dump_json(indent=2), encoding="utf-8"
            )
            logger.info("IntakeInterviewer: requirements.json saved → %s", req_path)
        except Exception as exc:
            logger.warning("IntakeInterviewer: could not persist requirements.json: %s", exc)
