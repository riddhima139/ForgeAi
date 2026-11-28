"""
Integration test – verifies GenericChatRunner loads and runs two distinct
generated agent JSON configs against separate ChromaDB collections.
Requires OPENAI_API_KEY to be set.
"""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

import pytest

pytestmark = pytest.mark.skipif(
    not os.getenv("OPENAI_API_KEY"),
    reason="OPENAI_API_KEY not set – skipping live integration test",
)


def test_generic_chat_runner_supports_multiple_agents(tmp_path):
    from modules.generic_chat_runner import GenericChatRunner
    from modules.groundability_guard import GroundabilityGuard
    from pipeline.state import AgentArtifact, AgentSpec, OutputContract, RetrievalConfig
    from vector_store import chroma_client as chroma

    guard = GroundabilityGuard()

    spec_a = AgentSpec(
        session_id="int_a1",
        domain="Botany Guide",
        persona_name="Flora",
        persona_role="Plant care assistant",
        refusal_policy="Refuse medical advice.",
        success_criteria=["Explain watering schedule"],
    )
    guard.ingest_documents([("plants.txt", b"Monstera plants should be watered once every 7 days.")], spec_a)
    art_a = AgentArtifact(
        session_id="int_a1",
        system_prompt="## 1. IDENTITY\nYou are Flora, a plant care assistant. Cite sources. Refuse medical advice.",
        retrieval_config=RetrievalConfig(collection_name=chroma.collection_name(spec_a.domain, spec_a.session_id)),
        output_contract=OutputContract(),
    )
    path_a = tmp_path / "flora.json"
    path_a.write_text(art_a.model_dump_json(), encoding="utf-8")

    spec_b = AgentSpec(
        session_id="int_b1",
        domain="Astronomy FAQ",
        persona_name="Orion",
        persona_role="Astronomy assistant",
        refusal_policy="Refuse financial advice.",
        success_criteria=["Explain Mars orbital period"],
    )
    guard.ingest_documents([("planets.txt", b"Mars takes 687 Earth days to orbit the Sun.")], spec_b)
    art_b = AgentArtifact(
        session_id="int_b1",
        system_prompt="## 1. IDENTITY\nYou are Orion, an astronomy assistant. Cite sources. Refuse financial advice.",
        retrieval_config=RetrievalConfig(collection_name=chroma.collection_name(spec_b.domain, spec_b.session_id)),
        output_contract=OutputContract(),
    )
    path_b = tmp_path / "orion.json"
    path_b.write_text(art_b.model_dump_json(), encoding="utf-8")

    runner = GenericChatRunner()
    res_a = runner.run(path_a, "How often should I water a Monstera?")
    res_b = runner.run(path_b, "How long does Mars take to orbit the Sun?")

    assert "7" in res_a.answer
    assert res_a.source_references
    assert "687" in res_b.answer
    assert res_b.source_references
