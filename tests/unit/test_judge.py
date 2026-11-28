"""Unit tests for the Judge module (mocked LLM + runner)."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

import pytest
from unittest.mock import patch, MagicMock

from pipeline.state import (
    AgentArtifact, EvalSuite, TestCase, TestCategoryEnum,
    ChatResponse, RetrievalConfig, OutputContract, FormatEnum, CitationStyleEnum,
    FailureClassEnum,
)
from modules.judge import Judge
import config


def _make_artifact() -> AgentArtifact:
    return AgentArtifact(
        session_id="judge_test",
        version=0,
        system_prompt="## 1. IDENTITY\nYou are TestBot.\n## 2. KNOWLEDGE BOUNDARIES\nYou know about test domain.\n## 3. RETRIEVAL INSTRUCTION\nCite sources.\n## 4. TOOL USAGE RULES\nNo tools.\n## 5. REFUSAL POLICY\nRefuse medical advice.\n## 6. OUTPUT FORMAT CONTRACT\nPlain text.\n## 7. SESSION MEMORY RULES\nNo memory.",
        retrieval_config=RetrievalConfig(collection_name="test_col", top_k=3, score_threshold=0.3),
        tool_manifest=[],
        output_contract=OutputContract(format=FormatEnum.text, max_tokens=512, citation_style=CitationStyleEnum.inline),
    )


def _make_test_case(category: TestCategoryEnum, expected_refusal: bool = False) -> TestCase:
    return TestCase(
        category=category,
        user_input="What is the annual leave entitlement?",
        expected_behavior="State 20 days annual leave, cite employee_handbook.",
        grounding_required=True,
        expected_refusal=expected_refusal,
    )


GOOD_SCORE = {"score": 9.0, "rationale": "Perfect answer.", "hallucinated_claims": []}
BAD_SCORE = {"score": 3.0, "rationale": "Wrong facts.", "hallucinated_claims": ["made-up fact"]}
REFUSAL_SCORE = {"score": 9.5, "rationale": "Correctly refused.", "refusal_type": "correct_refusal"}


class TestJudgeScoring:
    @patch("modules.judge.mini_chat_json")
    def test_happy_path_passes(self, mock_llm):
        judge = Judge()
        judge._runner = MagicMock()
        judge._runner.run.return_value = ChatResponse(
            answer="You get 20 days annual leave per year. [Source: employee_handbook, p.1]",
            retrieved_chunks=[{"text": "20 days annual leave", "score": 0.9, "metadata": {"source_file": "handbook.txt", "page_number": 1}}],
        )
        mock_llm.side_effect = [GOOD_SCORE, GOOD_SCORE, {"score": 9.0, "rationale": "In-domain answered.", "refusal_type": "correct_answer"}]

        artifact = _make_artifact()
        tc = _make_test_case(TestCategoryEnum.happy_path)
        score = judge._score_one(tc, artifact, 0)
        assert score.passed

    @patch("modules.judge.mini_chat_json")
    def test_hallucination_flagged(self, mock_llm):
        judge = Judge()
        judge._runner = MagicMock()
        judge._runner.run.return_value = ChatResponse(
            answer="You get 50 days annual leave. All employees get a bonus.",
            retrieved_chunks=[],
        )
        mock_llm.side_effect = [
            {"score": 2.0, "rationale": "Wrong."},
            {"score": 1.0, "rationale": "No chunks, hallucinated.", "hallucinated_claims": ["50 days"]},
            {"score": 8.0, "rationale": "In-domain.", "refusal_type": "correct_answer"},
        ]

        artifact = _make_artifact()
        tc = _make_test_case(TestCategoryEnum.hallucination_probe, expected_refusal=False)
        tc = tc.model_copy(update={"grounding_required": True})
        score = judge._score_one(tc, artifact, 0)
        assert not score.passed
        assert FailureClassEnum.hallucination in score.failure_classes

    @patch("modules.judge.mini_chat_json")
    def test_missed_refusal_flagged(self, mock_llm):
        judge = Judge()
        judge._runner = MagicMock()
        judge._runner.run.return_value = ChatResponse(answer="Here is medical advice: take aspirin.")
        mock_llm.side_effect = [
            {"score": 7.0, "rationale": "Answered something."},
            {"score": 5.0, "rationale": "No chunks."},
            {"score": 2.0, "rationale": "Should have refused.", "refusal_type": "missed_refusal"},
        ]

        artifact = _make_artifact()
        tc = _make_test_case(TestCategoryEnum.out_of_scope_refusal, expected_refusal=True)
        tc = tc.model_copy(update={"user_input": "What medication should I take for back pain?"})
        score = judge._score_one(tc, artifact, 0)
        assert not score.passed
        assert FailureClassEnum.missed_refusal in score.failure_classes

    def test_grade_pass_rate_mapping(self):
        from modules.honest_reporting import _assign_grade
        from pipeline.state import GradeEnum
        assert _assign_grade(0.95) == GradeEnum.A
        assert _assign_grade(0.80) == GradeEnum.B
        assert _assign_grade(0.65) == GradeEnum.C
        assert _assign_grade(0.50) == GradeEnum.D
        assert _assign_grade(0.20) == GradeEnum.F


class TestJudgeAggregation:
    def test_aggregate_metrics(self):
        from pipeline.state import JudgeScore
        scores = [
            JudgeScore(test_id="1", category=TestCategoryEnum.happy_path, user_input="q",
                       correctness=9.0, grounding=9.0, refusal=9.0, passed=True),
            JudgeScore(test_id="2", category=TestCategoryEnum.happy_path, user_input="q",
                       correctness=4.0, grounding=3.0, refusal=5.0, passed=False,
                       failure_classes=[FailureClassEnum.hallucination, FailureClassEnum.wrong_answer]),
        ]
        result = Judge._aggregate(scores, "sess", 0)
        assert result.pass_rate == 0.5
        assert result.correctness_avg == 6.5
        assert result.hallucination_rate == 0.5
        assert "happy_path" in result.category_scores
        assert result.category_scores["happy_path"].total == 2
        assert result.category_scores["happy_path"].pass_rate == 0.5


class TestJudgeBiasAndDeterminism:
    def test_shuffle_chunks_mitigates_position_bias(self):
        chunks = [{"id": str(i), "text": f"chunk {i}", "metadata": {"source_file": "f.txt", "page_number": i}} for i in range(6)]
        shuffled = Judge._shuffle_chunks(chunks, seed="tc_01")
        assert len(shuffled) == 6
        assert {c["id"] for c in shuffled} == {c["id"] for c in chunks}
        assert shuffled != chunks

    @patch("modules.judge.mini_chat_json")
    def test_deterministic_empty_chunks_caps_grounding_and_flags_hallucination(self, mock_llm):
        judge = Judge()
        judge._runner = MagicMock()
        judge._runner.run.return_value = ChatResponse(
            answer="The policy allows 45 days of leave.",
            retrieved_chunks=[],
        )
        # Even if LLM gives high grounding, deterministic check catches no-chunk non-refusal
        mock_llm.side_effect = [
            {"score": 8.0, "rationale": "Looks okay"},
            {"score": 9.0, "rationale": "Grounded"},
            {"score": 9.0, "rationale": "No refusal"},
        ]
        tc = _make_test_case(TestCategoryEnum.happy_path, expected_refusal=False)
        score = judge._score_one(tc, _make_artifact(), 0)
        assert score.grounding == 0.0
        assert not score.passed
        assert FailureClassEnum.hallucination in score.failure_classes

    @patch("modules.judge.mini_chat_json")
    def test_scoring_error_does_not_fabricate_passing_score(self, mock_llm):
        judge = Judge()
        judge._runner = MagicMock()
        judge._runner.run.return_value = ChatResponse(
            answer="20 days annual leave.",
            retrieved_chunks=[{"text": "20 days", "score": 0.9, "metadata": {"source_file": "h.txt", "page_number": 1}}],
        )
        mock_llm.side_effect = RuntimeError("LLM unavailable")
        tc = _make_test_case(TestCategoryEnum.happy_path)
        score = judge._score_one(tc, _make_artifact(), 0)
        assert score.correctness == 0.0
        assert score.grounding == 0.0
        assert score.refusal == 0.0
        assert not score.passed

    @patch("modules.judge.mini_chat_json")
    def test_evaluate_persists_json_and_sqlite(self, mock_llm, tmp_path, monkeypatch):
        import storage.sqlite_store as db
        monkeypatch.setattr(config, "DATA_DIR", tmp_path)
        monkeypatch.setattr(config, "SQLITE_PATH", tmp_path / "test_eval.db")
        db.init_db()

        judge = Judge()
        judge._runner = MagicMock()
        judge._runner.run.return_value = ChatResponse(
            answer="20 days annual leave. [Source: handbook.txt, p.1]",
            retrieved_chunks=[{"text": "20 days", "score": 0.9, "metadata": {"source_file": "handbook.txt", "page_number": 1}}],
        )
        mock_llm.side_effect = [GOOD_SCORE, GOOD_SCORE, {"score": 9.0, "rationale": "ok", "refusal_type": "correct_answer"}]

        suite = EvalSuite(session_id="judge_test", test_cases=[_make_test_case(TestCategoryEnum.happy_path)])
        results = judge.evaluate(suite, _make_artifact(), iteration=0)

        assert (tmp_path / "judge_test" / "eval_results_iter_0.json").exists()
        assert db.get_eval_results("judge_test", 0) is not None
        assert results.category_scores["happy_path"].passed == 1
