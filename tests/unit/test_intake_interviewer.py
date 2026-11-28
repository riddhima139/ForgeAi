"""Unit tests for the Intake Interviewer module (mocked LLM)."""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

import json
import pytest
from unittest.mock import patch

import config
from modules.intake_interviewer import IntakeInterviewer, _extract_doc_summary
from pipeline.state import AgentSpec, RequirementsJSON, ToneEnum


_SPEC_DICT = {
    "domain": "HR Policy",
    "persona_name": "Alex",
    "persona_role": "HR policy assistant for Acme Corp employees",
    "tone": "friendly",
    "knowledge_sources": ["handbook.txt", "leave.csv"],
    "tool_allowlist": ["calculator"],
    "refusal_policy": "Refuse all legal, medical, and salary advice.",
    "success_criteria": [
        "Explain annual leave entitlement",
        "Explain expense reimbursement limits",
    ],
    "out_of_scope": ["Legal advice", "Medical advice"],
    "language": "English",
    "session_memory": False,
}

_REQ_DICT = {
    "domain": "HR Policy",
    "purpose": "Help Acme Corp employees understand HR leave and expense policies.",
    "primary_audience": "Acme Corp employees",
    "tone": "friendly",
    "language": "English",
    "must_answer": [
        {
            "topic": "Annual leave entitlement",
            "rationale": "Core HR policy question",
            "example_questions": ["How many days of annual leave do I get?"],
        }
    ],
    "must_refuse": [
        {
            "topic": "Legal advice",
            "rationale": "Outside HR policy scope",
            "suggested_redirect": "Please consult Legal Counsel.",
        }
    ],
    "knowledge_sources": ["handbook.txt", "leave.csv"],
    "tool_allowlist": ["calculator"],
    "success_criteria": _SPEC_DICT["success_criteria"],
    "out_of_scope": _SPEC_DICT["out_of_scope"],
    "session_memory": False,
}

_DUAL_RESPONSE = (
    json.dumps(_SPEC_DICT)
    + "\n<<<REQUIREMENTS>>>\n"
    + json.dumps(_REQ_DICT)
)


class TestDocSummary:
    def test_extracts_topics_from_txt(self):
        raw = b"Annual leave entitlement is 20 days. Parental leave is 12 weeks. Leave requests require approval."
        summary = _extract_doc_summary("handbook.txt", raw)
        assert summary["filename"] == "handbook.txt"
        assert summary["char_count"] > 0
        assert "leave" in summary["topics"]

    def test_extracts_topics_from_csv(self):
        raw = b"policy,days,notes\nannual_leave,20,paid\nsick_leave,10,paid\n"
        summary = _extract_doc_summary("leave.csv", raw)
        assert summary["filename"] == "leave.csv"
        assert summary["char_count"] > 0


class TestIntakeInterviewer:
    def test_interactive_flow_produces_spec_and_requirements_json(self, tmp_path, monkeypatch):
        monkeypatch.setattr(config, "DATA_DIR", tmp_path)
        files = [
            ("handbook.txt", b"Annual leave is 20 days. Expenses under $100 need receipts."),
            ("leave.csv", b"type,days\nannual,20\nsick,10\n"),
        ]
        responses = iter([
            {"content": "Who is the primary audience for this HR assistant?"},
            {"content": _DUAL_RESPONSE},
        ])

        with patch("modules.intake_interviewer.chat", side_effect=lambda *a, **kw: next(responses)):
            interviewer = IntakeInterviewer()
            q1 = interviewer.start("Build an HR policy chatbot.", files)
            assert q1 == "Who is the primary audience for this HR assistant?"

            q2 = interviewer.submit_answer("All Acme Corp employees")
            assert q2 is None

            spec = interviewer.compile_spec()
            req = interviewer.requirements

        assert isinstance(spec, AgentSpec)
        assert spec.domain == "HR Policy"
        assert spec.tone == ToneEnum.friendly
        assert "handbook.txt" in spec.knowledge_sources
        assert "leave.csv" in spec.knowledge_sources

        assert isinstance(req, RequirementsJSON)
        assert req.purpose.startswith("Help Acme Corp")
        assert req.primary_audience == "Acme Corp employees"
        assert len(req.must_answer) == 1
        assert len(req.must_refuse) == 1

        req_file = tmp_path / spec.session_id / "requirements.json"
        assert req_file.exists()
        saved = json.loads(req_file.read_text(encoding="utf-8"))
        assert saved["must_answer"][0]["topic"] == "Annual leave entitlement"
        assert saved["must_refuse"][0]["topic"] == "Legal advice"

    def test_respects_max_5_questions_cap(self, tmp_path, monkeypatch):
        monkeypatch.setattr(config, "DATA_DIR", tmp_path)
        monkeypatch.setattr(config, "MAX_INTAKE_QUESTIONS", 5)

        call_count = 0

        def fake_chat(messages, **kwargs):
            nonlocal call_count
            call_count += 1
            # First 5 calls return questions; 6th call is _force_compile
            if call_count <= 5:
                return {"content": f"Clarifying question {call_count}?"}
            return {"content": _DUAL_RESPONSE}

        with patch("modules.intake_interviewer.chat", side_effect=fake_chat):
            interviewer = IntakeInterviewer()
            q = interviewer.start("Build a bot", [("doc.txt", b"Sample text")])
            asked = 0
            while q is not None:
                asked += 1
                q = interviewer.submit_answer(f"Answer {asked}")

        assert asked == 5
        assert interviewer.compile_spec().domain == "HR Policy"

    def test_fallback_synthesises_requirements_when_delimiter_absent(self, tmp_path, monkeypatch):
        monkeypatch.setattr(config, "DATA_DIR", tmp_path)
        with patch("modules.intake_interviewer.chat", return_value={"content": json.dumps(_SPEC_DICT)}):
            interviewer = IntakeInterviewer()
            spec = interviewer.run_batch("Build an HR bot", [("handbook.txt", b"Leave is 20 days.")])

        assert spec.requirements is not None
        assert len(spec.requirements.must_answer) == len(_SPEC_DICT["success_criteria"])
        assert len(spec.requirements.must_refuse) == len(_SPEC_DICT["out_of_scope"])

    def test_error_handling_submit_before_start(self):
        interviewer = IntakeInterviewer()
        with pytest.raises(RuntimeError, match="No pending question"):
            interviewer.submit_answer("hello")

    def test_error_handling_invalid_json(self):
        with patch("modules.intake_interviewer.chat", return_value={"content": "{not valid json"}):
            interviewer = IntakeInterviewer()
            with pytest.raises(ValueError, match="Agent spec JSON parsing failed"):
                interviewer.run_batch("brief", [])

    def test_error_handling_llm_failure(self):
        with patch("modules.intake_interviewer.chat", side_effect=ConnectionError("API down")):
            interviewer = IntakeInterviewer()
            with pytest.raises(RuntimeError, match="LLM call failed"):
                interviewer.start("brief", [])
