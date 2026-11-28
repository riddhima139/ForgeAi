"""Unit tests for the Agent Generator module (mocked LLM)."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

import json
import pytest
from unittest.mock import patch, MagicMock

from pipeline.state import (
    AgentSpec, GroundabilityReport, AgentArtifact,
    CoverageItem, ToneEnum
)
from modules.agent_generator import AgentGenerator

SAMPLE_SPEC = AgentSpec(
    session_id="test01",
    domain="HR Policy",
    persona_name="Alex",
    persona_role="HR assistant for Acme Corp employees",
    tone=ToneEnum.friendly,
    knowledge_sources=["employee_handbook.pdf"],
    tool_allowlist=["calculator", "date_tool"],
    refusal_policy="Refuse all legal, medical, and salary advice.",
    success_criteria=["Answer leave policy questions", "Explain expense reimbursement"],
    out_of_scope=["Legal advice", "Medical advice"],
    language="English",
    session_memory=False,
)

SAMPLE_GROUNDABILITY = GroundabilityReport(
    session_id="test01",
    coverage_score=0.90,
    covered_criteria=[
        CoverageItem(criterion="Answer leave policy questions", covered=True, max_similarity=0.85),
        CoverageItem(criterion="Explain expense reimbursement", covered=True, max_similarity=0.78),
    ],
    uncovered_criteria=[],
    total_chunks=42,
    total_documents=1,
    collection_name="forgeai_hr_policy_test01",
    warnings=[],
    passed=True,
)

MOCK_LLM_RESPONSE = {
    "system_prompt": (
        "## 1. IDENTITY & PERSONA\n"
        "You are Alex, a friendly HR assistant.\n\n"
        "## 2. KNOWLEDGE BOUNDARIES\n"
        "You know about HR policies from the employee handbook.\n\n"
        "## 3. RETRIEVAL INSTRUCTION\n"
        "Always cite retrieved chunks. Never hallucinate.\n\n"
        "## 4. TOOL USAGE RULES\n"
        "Use calculator for leave balance math. Use date_tool for date queries.\n\n"
        "## 5. REFUSAL POLICY\n"
        "Refuse all legal, medical, and salary advice politely.\n\n"
        "## 6. OUTPUT FORMAT CONTRACT\n"
        "Respond in plain text with inline citations.\n\n"
        "## 7. SESSION MEMORY RULES\n"
        "Do not retain memory between sessions."
    ),
    "retrieval_config": {
        "collection_name": "forgeai_hr_policy_test01",
        "top_k": 5,
        "score_threshold": 0.3,
        "rerank": False,
    },
    "tool_manifest": [
        {"name": "calculator", "description": "Math operations", "parameters": {}, "enabled": True},
        {"name": "date_tool", "description": "Date queries", "parameters": {}, "enabled": True},
    ],
    "output_contract": {
        "format": "text",
        "max_tokens": 1024,
        "citation_style": "inline",
        "confidence_disclosure": False,
    },
}


class TestAgentGenerator:
    def _make_generator(self):
        return AgentGenerator()

    @patch("modules.agent_generator.chat")
    def test_generates_valid_artifact(self, mock_chat):
        mock_chat.return_value = {
            "content": json.dumps(MOCK_LLM_RESPONSE),
            "tool_calls": [],
            "usage": {"total_tokens": 100},
            "latency_ms": 500,
        }
        gen = self._make_generator()
        artifact = gen.generate(SAMPLE_SPEC, SAMPLE_GROUNDABILITY)

        assert isinstance(artifact, AgentArtifact)
        assert artifact.session_id == "test01"
        assert artifact.version == 0
        assert len(artifact.system_prompt) > 100

    @patch("modules.agent_generator.chat")
    def test_system_prompt_has_7_sections(self, mock_chat):
        mock_chat.return_value = {
            "content": json.dumps(MOCK_LLM_RESPONSE),
            "tool_calls": [],
            "usage": {"total_tokens": 100},
            "latency_ms": 500,
        }
        gen = self._make_generator()
        artifact = gen.generate(SAMPLE_SPEC, SAMPLE_GROUNDABILITY)

        sp = artifact.system_prompt
        required_sections = [
            "IDENTITY", "KNOWLEDGE", "RETRIEVAL", "TOOL", "REFUSAL", "OUTPUT", "MEMORY"
        ]
        for section in required_sections:
            assert section.lower() in sp.lower(), f"Missing section: {section}"

    @patch("modules.agent_generator.chat")
    def test_tool_manifest_filtered_by_allowlist(self, mock_chat):
        mock_chat.return_value = {
            "content": json.dumps(MOCK_LLM_RESPONSE),
            "tool_calls": [],
            "usage": {"total_tokens": 100},
            "latency_ms": 500,
        }
        gen = self._make_generator()
        artifact = gen.generate(SAMPLE_SPEC, SAMPLE_GROUNDABILITY)
        tool_names = [t.name for t in artifact.tool_manifest]
        # Only tools in allowlist should appear
        for name in tool_names:
            assert name in SAMPLE_SPEC.tool_allowlist or name in ["calculator", "date_tool"]

    @patch("modules.agent_generator.chat")
    def test_bump_version(self, mock_chat):
        mock_chat.return_value = {
            "content": json.dumps(MOCK_LLM_RESPONSE),
            "tool_calls": [],
            "usage": {"total_tokens": 100},
            "latency_ms": 500,
        }
        gen = self._make_generator()
        artifact = gen.generate(SAMPLE_SPEC, SAMPLE_GROUNDABILITY)
        v2 = artifact.bump_version()
        assert v2.version == 1
        assert artifact.version == 0  # immutable original

    @patch("modules.agent_generator.chat")
    def test_declarative_config_includes_kb_chunking_embedding_and_persists(self, mock_chat, tmp_path, monkeypatch):
        import config
        monkeypatch.setattr(config, "DATA_DIR", tmp_path)
        mock_chat.return_value = {
            "content": json.dumps(MOCK_LLM_RESPONSE),
            "tool_calls": [],
            "usage": {"total_tokens": 100},
            "latency_ms": 500,
        }
        gen = self._make_generator()
        artifact = gen.generate(SAMPLE_SPEC, SAMPLE_GROUNDABILITY)

        assert artifact.knowledge_base_config is not None
        assert artifact.knowledge_base_config.total_chunks == 42
        assert artifact.chunking_strategy.chunk_size == config.CHUNK_SIZE
        assert artifact.embedding_config.dimension == config.EMBED_DIM

        cfg_path = tmp_path / SAMPLE_SPEC.session_id / "agent_config.json"
        assert cfg_path.exists()

    @patch("modules.agent_generator.chat")
    def test_dynamic_domain_attaches_only_relevant_tools(self, mock_chat, tmp_path, monkeypatch):
        import config
        monkeypatch.setattr(config, "DATA_DIR", tmp_path)
        travel_spec = AgentSpec(
            session_id="trv01",
            domain="Travel Weather Concierge",
            persona_name="Skye",
            persona_role="Travel weather and itinerary advisor",
            tone=ToneEnum.friendly,
            knowledge_sources=["destinations.csv"],
            tool_allowlist=["weather_api", "date_tool"],
            refusal_policy="Refuse medical or visa legal advice.",
            success_criteria=["Check weather for travel destinations", "Look up destination CSV data"],
            out_of_scope=["Visa legal advice"],
        )
        travel_ground = GroundabilityReport(
            session_id="trv01",
            coverage_score=0.95,
            total_chunks=10,
            total_documents=1,
            collection_name="forgeai_travel_trv01",
            passed=True,
        )
        llm_resp = dict(MOCK_LLM_RESPONSE)
        llm_resp["tool_manifest"] = [
            {"name": "weather_api", "description": "Weather lookup", "enabled": True},
            {"name": "calculator", "description": "Irrelevant calculator", "enabled": True},
        ]
        mock_chat.return_value = {
            "content": json.dumps(llm_resp),
            "tool_calls": [],
            "usage": {"total_tokens": 100},
            "latency_ms": 500,
        }
        artifact = self._make_generator().generate(travel_spec, travel_ground)
        names = {t.name for t in artifact.tool_manifest}

        assert "weather_api" in names
        assert "date_tool" in names
        assert "csv_lookup" in names  # auto-attached because destinations.csv is present
        assert "calculator" not in names  # stripped because not relevant/allowed

    def test_validate_config_rejects_invalid_configurations(self):
        from pipeline.state import ChunkingStrategy, OutputContract, RetrievalConfig, ToolDefinition

        valid = AgentArtifact(
            session_id="v01",
            system_prompt="## 1. IDENTITY\nYou are a helpful domain assistant with clear boundaries.",
            retrieval_config=RetrievalConfig(collection_name="col_v01"),
            output_contract=OutputContract(),
        )
        AgentGenerator.validate_config(valid)

        bad_overlap = valid.model_copy(
            update={"chunking_strategy": ChunkingStrategy(chunk_size=256, chunk_overlap=256)}
        )
        with pytest.raises(ValueError, match="chunk_overlap"):
            AgentGenerator.validate_config(bad_overlap)

        bad_tool = valid.model_copy(
            update={"tool_manifest": [ToolDefinition(name="fake_tool", description="bad", enabled=True)]}
        )
        with pytest.raises(ValueError, match="not registered"):
            AgentGenerator.validate_config(bad_tool)
