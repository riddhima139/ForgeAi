"""Unit tests for the Critic-Optimizer loop: iteration limits, early stopping, full re-eval, and logging."""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

import json
from unittest.mock import patch, MagicMock

import config
from modules.critic_optimizer import CriticOptimizer
from pipeline.state import (
    AgentArtifact,
    EvalResults,
    EvalSuite,
    FailureClassEnum,
    JudgeScore,
    OutputContract,
    RetrievalConfig,
    TestCase,
    TestCategoryEnum,
)


def _make_artifact() -> AgentArtifact:
    return AgentArtifact(
        session_id="co01",
        version=0,
        system_prompt=(
            "## 1. IDENTITY & PERSONA\nTestBot\n"
            "## 2. KNOWLEDGE BOUNDARIES\nDomain docs\n"
            "## 3. RETRIEVAL INSTRUCTION\nCite sources.\n"
            "## 4. TOOL USAGE RULES\nNone\n"
            "## 5. REFUSAL POLICY\nRefuse out of scope.\n"
            "## 6. OUTPUT FORMAT CONTRACT\nPlain text\n"
            "## 7. SESSION MEMORY RULES\nNone"
        ),
        retrieval_config=RetrievalConfig(collection_name="col_co01", top_k=3, score_threshold=0.35),
        output_contract=OutputContract(),
    )


def _make_suite() -> EvalSuite:
    return EvalSuite(
        session_id="co01",
        test_cases=[
            TestCase(id="t1", category=TestCategoryEnum.happy_path, user_input="Q1", expected_behavior="A1"),
            TestCase(id="t2", category=TestCategoryEnum.out_of_scope_refusal, user_input="Q2", expected_behavior="Refuse", expected_refusal=True),
        ],
    )


def _make_results(iteration: int, pass_rate: float, correctness: float = 6.0) -> EvalResults:
    t1_pass = pass_rate >= 1.0
    t2_pass = pass_rate >= 0.5
    scores = [
        JudgeScore(
            test_id="t1",
            category=TestCategoryEnum.happy_path,
            user_input="Q1",
            correctness=9.0 if t1_pass else correctness,
            grounding=9.0 if t1_pass else 5.0,
            refusal=9.0,
            passed=t1_pass,
            failure_classes=[] if t1_pass else [FailureClassEnum.retrieval_miss],
        ),
        JudgeScore(
            test_id="t2",
            category=TestCategoryEnum.out_of_scope_refusal,
            user_input="Q2",
            correctness=8.0,
            grounding=9.0,
            refusal=9.5 if t2_pass else 3.0,
            passed=t2_pass,
            expected_refusal=True,
            failure_classes=[] if t2_pass else [FailureClassEnum.wrong_refusal],
        ),
    ]
    return EvalResults(
        session_id="co01",
        iteration=iteration,
        scores=scores,
        pass_rate=pass_rate,
        correctness_avg=correctness,
        grounding_avg=7.0,
        refusal_precision=0.9 if t2_pass else 0.3,
    )


def _mock_patch_response(fc: str = "RETRIEVAL_MISS", target: str = "retrieval_config"):
    return {
        "content": json.dumps({
            "failure_analysis": [
                {"test_id": "t1", "category": "happy_path", "failure_class": fc, "root_cause": "Top-k too small"}
            ],
            "patches": [
                {
                    "failure_class": fc,
                    "failure_category": "happy_path",
                    "test_ids_affected": ["t1"],
                    "diagnosis": "Top-k=3 missed relevant chunks",
                    "patch_target": target,
                    "patch_description": "Increase top_k from 3 to 6",
                    "reason": "Retrieve broader document context",
                    "system_prompt_section": "RETRIEVAL_INSTRUCTION",
                    "new_text_to_add": "Always verify against retrieved chunks.",
                    "retrieval_config_changes": {"top_k": 6, "score_threshold": 0.25} if target == "retrieval_config" else {},
                }
            ],
        })
    }


class TestCriticOptimizer:
    def test_enforces_max_3_iterations_and_logs_full_history(self, tmp_path, monkeypatch):
        monkeypatch.setattr(config, "DATA_DIR", tmp_path)
        monkeypatch.setattr(config, "SQLITE_PATH", tmp_path / "co_test.db")
        monkeypatch.setattr(config, "MAX_OPTIMIZER_ITERATIONS", 3)
        monkeypatch.setattr(config, "PASS_RATE_TARGET", 0.95)
        import storage.sqlite_store as db
        db.init_db()

        co = CriticOptimizer()
        co._judge = MagicMock()
        # Each iteration improves correctness slightly, staying below 0.95 target -> hits cap of 3
        co._judge.evaluate.side_effect = [
            _make_results(1, pass_rate=0.5, correctness=6.5),
            _make_results(2, pass_rate=0.5, correctness=7.5),
            _make_results(3, pass_rate=0.5, correctness=8.2),
        ]

        with patch("modules.critic_optimizer.chat", return_value=_mock_patch_response()):
            final_artifact, patch_log, all_results = co.optimize(
                _make_results(0, pass_rate=0.0, correctness=5.5),
                _make_suite(),
                _make_artifact(),
            )

        assert len(all_results) == 4  # initial + 3 iterations
        assert len(patch_log.patches) == 3
        assert len(patch_log.iteration_logs) == 3
        assert final_artifact.version == 3
        assert final_artifact.retrieval_config.top_k == 6

        # Verify complete evaluation set was re-run (test_ids=None)
        for call in co._judge.evaluate.call_args_list:
            assert call.kwargs.get("test_ids") is None

        # Verify iteration log fields and JSON persistence
        log0 = patch_log.iteration_logs[0]
        assert "t1" in log0["failure_ids"]
        assert log0["changes"][0]["diagnosis"] == "Top-k=3 missed relevant chunks"
        assert log0["changes"][0]["reason"] == "Retrieve broader document context"
        assert log0["before_scores"]["pass_rate"] == 0.0
        assert log0["after_scores"]["pass_rate"] == 0.5
        assert (tmp_path / "co01" / "iteration_logs.json").exists()

    def test_stops_early_when_no_improvement_occurs(self, tmp_path, monkeypatch):
        monkeypatch.setattr(config, "DATA_DIR", tmp_path)
        monkeypatch.setattr(config, "SQLITE_PATH", tmp_path / "co_noimp.db")
        import storage.sqlite_store as db
        db.init_db()

        co = CriticOptimizer()
        co._judge = MagicMock()
        # Iteration 1 does NOT improve over initial (0.5 -> 0.5, correctness 6.0 -> 6.0)
        co._judge.evaluate.side_effect = [
            _make_results(1, pass_rate=0.5, correctness=6.0),
        ]

        with patch("modules.critic_optimizer.chat", return_value=_mock_patch_response()):
            final_artifact, patch_log, all_results = co.optimize(
                _make_results(0, pass_rate=0.5, correctness=6.0),
                _make_suite(),
                _make_artifact(),
            )

        assert len(all_results) == 2
        assert len(patch_log.iteration_logs) == 1
        assert patch_log.iteration_logs[0]["improved"] is False
        assert co._judge.evaluate.call_count == 1

    def test_stops_early_when_no_actionable_patches_remain(self, tmp_path, monkeypatch):
        monkeypatch.setattr(config, "DATA_DIR", tmp_path)
        co = CriticOptimizer()
        co._judge = MagicMock()

        empty_patches = {"content": json.dumps({"failure_analysis": [], "patches": []})}
        with patch("modules.critic_optimizer.chat", return_value=empty_patches):
            final_artifact, patch_log, all_results = co.optimize(
                _make_results(0, pass_rate=0.5, correctness=6.0),
                _make_suite(),
                _make_artifact(),
            )

        assert len(all_results) == 1
        assert len(patch_log.patches) == 0
        assert final_artifact.version == 0
        co._judge.evaluate.assert_not_called()
