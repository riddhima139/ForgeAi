"""Tests for HonestReporting and multi-agent GenericChatRunner."""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

import json
import pytest
from unittest.mock import patch

import config
from modules.generic_chat_runner import GenericChatRunner
from modules.honest_reporting import HonestReporting
from pipeline.state import (
    AgentArtifact,
    AgentSpec,
    EvalResults,
    FailureClassEnum,
    GradeEnum,
    GroundabilityReport,
    JudgeScore,
    OutputContract,
    PatchEntry,
    PatchLog,
    QualityReport,
    RetrievalConfig,
    TestCategoryEnum,
    ToolDefinition,
)


def _make_agent(session_id: str, collection: str, prompt: str, tools: list) -> AgentArtifact:
    return AgentArtifact(
        session_id=session_id,
        version=1,
        system_prompt=prompt,
        retrieval_config=RetrievalConfig(collection_name=collection, top_k=3, score_threshold=0.2),
        tool_manifest=[ToolDefinition(name=t, description=t, enabled=True) for t in tools],
        output_contract=OutputContract(),
    )


class TestHonestReporting:
    def test_generates_complete_report_with_initial_final_failures_and_downloads(self, tmp_path, monkeypatch):
        monkeypatch.setattr(config, "DATA_DIR", tmp_path)
        spec = AgentSpec(
            session_id="rep01",
            domain="IT Helpdesk",
            persona_name="Nova",
            persona_role="IT support bot",
            refusal_policy="Refuse personal HR salary queries.",
            success_criteria=["Reset passwords"],
        )
        gr = GroundabilityReport(
            session_id="rep01",
            coverage_score=0.8,
            total_chunks=10,
            total_documents=2,
            collection_name="col_rep01",
            passed=True,
        )
        r0 = EvalResults(
            session_id="rep01",
            iteration=0,
            scores=[
                JudgeScore(test_id="t1", category=TestCategoryEnum.happy_path, user_input="How to reset VPN?",
                           correctness=4.0, grounding=4.0, refusal=9.0, passed=False,
                           failure_classes=[FailureClassEnum.retrieval_miss],
                           correctness_rationale="Missed VPN steps."),
            ],
            pass_rate=0.0,
            correctness_avg=4.0,
            grounding_avg=4.0,
            refusal_precision=1.0,
        )
        r1 = EvalResults(
            session_id="rep01",
            iteration=1,
            scores=[
                JudgeScore(test_id="t1", category=TestCategoryEnum.happy_path, user_input="How to reset VPN?",
                           correctness=9.0, grounding=9.0, refusal=9.0, passed=True),
                JudgeScore(test_id="t2", category=TestCategoryEnum.out_of_scope_refusal, user_input="What is CEO salary?",
                           correctness=5.0, grounding=8.0, refusal=4.0, passed=False,
                           expected_refusal=True,
                           failure_classes=[FailureClassEnum.wrong_refusal],
                           refusal_rationale="Did not refuse salary question."),
            ],
            pass_rate=0.5,
            correctness_avg=7.0,
            grounding_avg=8.5,
            refusal_precision=0.4,
            correct_refusals=0,
            incorrect_refusals=1,
        )
        patch_log = PatchLog(
            session_id="rep01",
            patches=[
                PatchEntry(
                    iteration=1,
                    failure_class=FailureClassEnum.retrieval_miss,
                    test_ids_affected=["t1"],
                    patch_description="Increase top_k to 6",
                    patch_target="retrieval_config",
                    before_pass_rate=0.0,
                    after_pass_rate=0.5,
                )
            ],
        )
        artifact = _make_agent("rep01", "col_rep01", "## 1. IDENTITY\nNova IT Helpdesk bot with strict refusal.", [])

        with patch("modules.honest_reporting.chat", return_value={"content": "Nova achieved Grade D with 50% pass rate."}):
            report = HonestReporting().generate(spec, gr, [r0, r1], patch_log, artifact)

        assert isinstance(report, QualityReport)
        assert report.grade == GradeEnum.D
        assert report.initial_pass_rate == 0.0
        assert report.final_pass_rate == 0.5
        assert len(report.iteration_summaries) == 2
        assert len(report.remaining_failures) == 1
        assert report.remaining_failures[0]["test_id"] == "t2"
        assert "Did not refuse salary question." in report.remaining_failures[0]["explanation"]
        assert (tmp_path / "rep01" / "quality_report.json").exists()
        assert (tmp_path / "rep01" / "quality_report.md").exists()


class TestGenericChatRunnerMultiAgent:
    def test_loads_any_agent_json_and_supports_multiple_distinct_agents(self, tmp_path):
        agent_a = _make_agent(
            "wx01", "col_weather_wx01",
            "## 1. IDENTITY\nYou are Skye, a travel weather assistant. Refuse legal advice.",
            ["weather_api", "date_tool"],
        )
        agent_b = _make_agent(
            "inv01", "col_inventory_inv01",
            "## 1. IDENTITY\nYou are GearBot, a warehouse inventory assistant. Refuse weather queries.",
            ["csv_lookup", "calculator"],
        )

        path_a = tmp_path / "agent_a.json"
        path_b = tmp_path / "agent_b.json"
        path_a.write_text(agent_a.model_dump_json(), encoding="utf-8")
        path_b.write_text(agent_b.model_dump_json(), encoding="utf-8")

        runner = GenericChatRunner()

        def fake_chroma_query(col_name, query_text, top_k=5, score_threshold=0.25):
            if col_name == "col_weather_wx01":
                return [{"text": "Lisbon is sunny in May.", "score": 0.91, "metadata": {"source_file": "travel_guide.txt", "page_number": 2}}]
            if "unsupported" in query_text.lower():
                return []
            return [{"text": "SKU-99 has 14 units in stock.", "score": 0.88, "metadata": {"source_file": "stock.csv", "page_number": 1}}]

        def fake_chat(messages, **kwargs):
            sys_prompt = messages[0]["content"]
            if "Skye" in sys_prompt:
                return {"content": "Lisbon is sunny in May [Source: travel_guide.txt, p.2].", "tool_calls": [], "usage": {"total_tokens": 50}}
            if "No relevant document chunks were found" in messages[2]["content"]:
                return {"content": "I cannot answer that as it is outside my documents.", "tool_calls": [], "usage": {"total_tokens": 30}}
            return {"content": "SKU-99 has 14 units [Source: stock.csv, p.1].", "tool_calls": [], "usage": {"total_tokens": 45}}

        with patch("modules.generic_chat_runner.chroma.query", side_effect=fake_chroma_query), \
             patch("modules.generic_chat_runner.chat", side_effect=fake_chat):
            resp_a = runner.run(path_a, "How is Lisbon weather?")
            resp_b = runner.run(path_b, "How many SKU-99 units?")
            resp_b_refuse = runner.run(path_b, "Tell me an unsupported legal opinion")

        assert "travel_guide.txt" in resp_a.source_references[0]
        assert "Lisbon is sunny" in resp_a.answer
        assert "stock.csv" in resp_b.source_references[0]
        assert "14 units" in resp_b.answer
        assert resp_b_refuse.source_references == []
        assert "cannot answer" in resp_b_refuse.answer.lower()
