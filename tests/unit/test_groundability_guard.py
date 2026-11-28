"""Unit tests for the Groundability Guard module."""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

import json
import pytest
from unittest.mock import patch

import config
from modules.groundability_guard import GroundabilityGuard
from pipeline.state import AgentSpec, GroundabilityReport, ToneEnum


SAMPLE_SPEC = AgentSpec(
    session_id="grd01",
    domain="HR Policy",
    persona_name="Alex",
    persona_role="HR assistant",
    tone=ToneEnum.friendly,
    knowledge_sources=["handbook.txt"],
    tool_allowlist=[],
    refusal_policy="Refuse legal and medical advice.",
    success_criteria=[
        "Explain annual leave entitlement",
        "Explain stock option vesting schedule",
    ],
    out_of_scope=["Legal advice"],
)

MOCK_TOPIC_ANALYSIS = {
    "supported_topics": [
        {
            "topic": "Annual leave entitlement",
            "supported": True,
            "confidence": 0.95,
            "source_files": ["handbook.txt"],
            "representative_chunk": "Employees receive 20 days of annual leave.",
            "gap_description": "",
        }
    ],
    "unsupported_topics": [
        {
            "topic": "Stock option vesting schedule",
            "supported": False,
            "confidence": 0.9,
            "source_files": [],
            "representative_chunk": "",
            "gap_description": "No equity or vesting details exist in the uploaded documents.",
        }
    ],
    "prevention_rules": [
        "Do not answer questions about stock option vesting schedule as no grounding documents cover equity."
    ],
}


class TestGroundabilityGuard:
    def test_ingest_skips_empty_and_stores_valid_chunks(self):
        guard = GroundabilityGuard()
        files = [
            ("empty.txt", b""),
            ("handbook.txt", b"Employees receive 20 days of annual leave per year."),
            ("data.csv", b"benefit,value\nannual_leave,20 days\n"),
        ]
        with patch("modules.groundability_guard.chroma.add_chunks") as mock_add:
            count = guard.ingest_documents(files, SAMPLE_SPEC)

        assert count >= 2
        mock_add.assert_called_once()

    def test_check_with_zero_chunks_returns_failed_report(self):
        guard = GroundabilityGuard()
        with patch("modules.groundability_guard.chroma.collection_count", return_value=0):
            report = guard.check(SAMPLE_SPEC)

        assert isinstance(report, GroundabilityReport)
        assert report.passed is False
        assert report.coverage_score == 0.0
        assert report.total_chunks == 0
        assert len(report.warnings) >= 1

    def test_check_produces_supported_unsupported_and_prevention_rules(self, tmp_path, monkeypatch):
        monkeypatch.setattr(config, "DATA_DIR", tmp_path)
        guard = GroundabilityGuard()

        def fake_query(col_name, query_text, top_k=5, score_threshold=0.0):
            if "leave" in query_text.lower():
                return [{
                    "id": "c1",
                    "text": "Employees receive 20 days of annual leave.",
                    "score": 0.88,
                    "metadata": {"source_file": "handbook.txt", "chunk_index": 0},
                }]
            return [{
                "id": "c2",
                "text": "Office hours are 9am to 5pm.",
                "score": 0.30,
                "metadata": {"source_file": "handbook.txt", "chunk_index": 1},
            }]

        with patch("modules.groundability_guard.chroma.collection_count", return_value=2), \
             patch("modules.groundability_guard.chroma.query", side_effect=fake_query), \
             patch("modules.groundability_guard.chat", return_value={"content": json.dumps(MOCK_TOPIC_ANALYSIS)}):
            report = guard.check(SAMPLE_SPEC)

        assert report.coverage_score == 0.5
        assert len(report.covered_criteria) == 1
        assert len(report.uncovered_criteria) == 1
        assert len(report.supported_topics) == 1
        assert len(report.unsupported_topics) == 1
        assert len(report.prevention_rules) == 1
        assert "stock option vesting" in report.prevention_rules[0].lower()

        cov_file = tmp_path / SAMPLE_SPEC.session_id / "coverage.json"
        assert cov_file.exists()
        saved = json.loads(cov_file.read_text(encoding="utf-8"))
        assert len(saved["unsupported_topics"]) == 1

    def test_analyse_topics_handles_llm_error_gracefully(self, tmp_path, monkeypatch):
        monkeypatch.setattr(config, "DATA_DIR", tmp_path)
        guard = GroundabilityGuard()

        fake_chunks = [{
            "id": "c1",
            "text": "Annual leave is 20 days.",
            "score": 0.85,
            "metadata": {"source_file": "handbook.txt", "chunk_index": 0},
        }]

        with patch("modules.groundability_guard.chroma.collection_count", return_value=1), \
             patch("modules.groundability_guard.chroma.query", return_value=fake_chunks), \
             patch("modules.groundability_guard.chat", side_effect=RuntimeError("LLM timeout")):
            report = guard.check(SAMPLE_SPEC)

        assert isinstance(report, GroundabilityReport)
        assert report.supported_topics == []
        assert report.unsupported_topics == []
        assert report.prevention_rules == []
