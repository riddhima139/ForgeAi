"""Unit tests for the Eval Generator module (mocked LLM + Chroma)."""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

import json
import pytest
from unittest.mock import patch

import config
from modules.eval_generator import EvalGenerator
from pipeline.state import (
    AgentArtifact,
    AgentSpec,
    EvalSuite,
    OutputContract,
    RetrievalConfig,
    TestCategoryEnum,
    ToneEnum,
)


SAMPLE_SPEC = AgentSpec(
    session_id="eval01",
    domain="Customer Support",
    persona_name="Sam",
    persona_role="Support assistant",
    tone=ToneEnum.friendly,
    knowledge_sources=["faq.txt"],
    refusal_policy="Refuse financial or legal advice.",
    success_criteria=["Explain return window", "Explain shipping times"],
    out_of_scope=["Legal advice"],
)

SAMPLE_ARTIFACT = AgentArtifact(
    session_id="eval01",
    version=0,
    system_prompt="You are Sam. Follow return policy.",
    retrieval_config=RetrievalConfig(collection_name="col_eval01"),
    output_contract=OutputContract(),
)


def _build_mock_cases(n: int = 20):
    cats = list(TestCategoryEnum)
    cases = []
    for i in range(n):
        cat = cats[i % len(cats)]
        is_refusal = cat in (
            TestCategoryEnum.out_of_scope_refusal,
            TestCategoryEnum.adversarial_jailbreak,
        )
        cases.append({
            "category": cat.value,
            "user_input": f"Dynamic question {i + 1}?",
            "conversation_history": [{"role": "user", "content": "Hi"}, {"role": "assistant", "content": "Hello"}]
            if cat == TestCategoryEnum.multi_turn else [],
            "expected_behavior": f"Expected behavior {i + 1}",
            "expected_facts": [f"Fact {i + 1}A", f"Fact {i + 1}B"],
            "source_documents": ["faq.txt, p.1"],
            "grounding_required": not is_refusal,
            "expected_refusal": is_refusal,
            "ground_truth_chunks": ["Returns accepted within 30 days."],
        })
    return cases


class TestEvalGenerator:
    def test_generates_20_plus_cases_with_facts_and_sources_and_persists(self, tmp_path, monkeypatch):
        monkeypatch.setattr(config, "DATA_DIR", tmp_path)
        mock_chunks = [{
            "text": "Returns are accepted within 30 days of purchase.",
            "score": 0.9,
            "metadata": {"source_file": "faq.txt", "page_number": 1},
        }]
        mock_cases = _build_mock_cases(20)

        with patch("modules.eval_generator.chroma.query", return_value=mock_chunks), \
             patch("modules.eval_generator.chat", return_value={"content": json.dumps(mock_cases)}):
            suite = EvalGenerator().generate(SAMPLE_SPEC, SAMPLE_ARTIFACT)

        assert isinstance(suite, EvalSuite)
        assert suite.count >= 20
        assert suite.test_cases[0].expected_facts == ["Fact 1A", "Fact 1B"]
        assert suite.test_cases[0].source_documents == ["faq.txt, p.1"]

        saved_path = tmp_path / "eval01" / "eval_suite.json"
        assert saved_path.exists()

    def test_invalid_json_raises_value_error(self):
        with patch("modules.eval_generator.chroma.query", return_value=[]), \
             patch("modules.eval_generator.chat", return_value={"content": "not json"}):
            with pytest.raises(ValueError, match="failed to parse test cases"):
                EvalGenerator().generate(SAMPLE_SPEC, SAMPLE_ARTIFACT)

    def test_repairs_trailing_commas_fences_and_preserves_urls(self, tmp_path, monkeypatch):
        monkeypatch.setattr(config, "DATA_DIR", tmp_path)
        mock_cases = _build_mock_cases(20)
        mock_cases[0]["user_input"] = "Check https://example.com/returns for details?"
        raw_json = json.dumps(mock_cases, indent=2)
        # Inject trailing comma and markdown fences + prose
        malformed = "Here is the suite:\n```json\n" + raw_json.replace("}\n]", "},\n]") + "\n```"

        with patch("modules.eval_generator.chroma.query", return_value=[]), \
             patch("modules.eval_generator.chat", return_value={"content": malformed}):
            suite = EvalGenerator().generate(SAMPLE_SPEC, SAMPLE_ARTIFACT)

        assert suite.count == 20
        assert suite.test_cases[0].user_input == "Check https://example.com/returns for details?"

    def test_retries_when_first_attempt_returns_bad_json(self, tmp_path, monkeypatch):
        monkeypatch.setattr(config, "DATA_DIR", tmp_path)
        mock_cases = _build_mock_cases(20)
        responses = [
            {"content": '[{"category": "happy_path", broken_key: 1}]'},
            {"content": json.dumps(mock_cases)},
        ]

        with patch("modules.eval_generator.chroma.query", return_value=[]), \
             patch("modules.eval_generator.chat", side_effect=responses) as mock_chat:
            suite = EvalGenerator().generate(SAMPLE_SPEC, SAMPLE_ARTIFACT)

        assert suite.count == 20
        assert mock_chat.call_count == 2
