"""
Agent Generator – produces a declarative, validated AgentArtifact from
AgentSpec + GroundabilityReport.
Assembles system prompt, knowledge base config, chunking strategy, embedding config,
retrieval config, relevant tool manifest, and output contract.
"""
from __future__ import annotations

import json
import logging
from typing import List

from jinja2 import Environment, FileSystemLoader

import config
from llm.client import chat
from pipeline.state import (
    AgentArtifact,
    AgentSpec,
    ChunkingStrategy,
    CitationStyleEnum,
    EmbeddingConfig,
    FormatEnum,
    GroundabilityReport,
    KnowledgeBaseConfig,
    OutputContract,
    RetrievalConfig,
    ToolDefinition,
)
from tools import REGISTRY as TOOL_REGISTRY, select_relevant_tool_names
from vector_store import chroma_client as chroma

logger = logging.getLogger(__name__)

_jinja = Environment(
    loader=FileSystemLoader(str(config.PROMPTS_DIR)),
    trim_blocks=True,
    lstrip_blocks=True,
)


class AgentGenerator:
    """
    Usage:
        generator = AgentGenerator()
        artifact = generator.generate(spec, groundability_report)
    """

    def generate(
        self,
        spec: AgentSpec,
        groundability: GroundabilityReport,
    ) -> AgentArtifact:
        col_name = chroma.collection_name(spec.domain, spec.session_id)

        # Select ONLY relevant tools for this agent (domain-agnostic)
        domain_context = f"{spec.domain} {spec.persona_role} {' '.join(spec.success_criteria)}"
        relevant_tools = select_relevant_tool_names(
            tool_allowlist=spec.tool_allowlist,
            knowledge_sources=spec.knowledge_sources,
            domain_text=domain_context,
        )

        embedding_provider = "openai" if config.USE_OPENAI_EMBEDDINGS else "sentence_transformers"
        embedding_model = config.OPENAI_EMBED_MODEL if config.USE_OPENAI_EMBEDDINGS else config.EMBED_MODEL

        prompt = _jinja.get_template("agent_generator.j2").render(
            spec=spec,
            groundability=groundability,
            collection_name=col_name,
            relevant_tools=relevant_tools,
            chunk_size=config.CHUNK_SIZE,
            chunk_overlap=config.CHUNK_OVERLAP,
            embedding_provider=embedding_provider,
            embedding_model=embedding_model,
            embedding_dim=config.EMBED_DIM,
        )

        response = chat(
            [{"role": "user", "content": prompt}],
            temperature=0.0,
            max_tokens=3000,
        )
        raw = response["content"].strip()

        # Strip markdown fences
        if raw.startswith("```"):
            parts = raw.split("```")
            raw = parts[1] if len(parts) > 1 else raw
            if raw.startswith("json"):
                raw = raw[4:]

        try:
            data = json.loads(raw.strip())
        except json.JSONDecodeError as e:
            logger.error("AgentGenerator JSON parse error: %s\nRaw: %s", e, raw[:400])
            raise ValueError(f"AgentGenerator failed to parse LLM output: {e}") from e

        if not data.get("system_prompt"):
            raise ValueError("AgentGenerator LLM output missing 'system_prompt'.")

        # Build KnowledgeBaseConfig
        kb_data = data.get("knowledge_base_config", {}) or {}
        kb_config = KnowledgeBaseConfig(
            collection_name=col_name,
            source_files=kb_data.get("source_files", spec.knowledge_sources) or spec.knowledge_sources,
            total_chunks=kb_data.get("total_chunks", groundability.total_chunks),
            total_documents=kb_data.get("total_documents", groundability.total_documents),
        )

        # Build ChunkingStrategy
        cs_data = data.get("chunking_strategy", {}) or {}
        chunk_size = int(cs_data.get("chunk_size", config.CHUNK_SIZE))
        chunk_overlap = min(int(cs_data.get("chunk_overlap", config.CHUNK_OVERLAP)), chunk_size - 1)
        chunking_strategy = ChunkingStrategy(
            splitter_type=cs_data.get("splitter_type", "recursive_character"),
            chunk_size=chunk_size,
            chunk_overlap=max(0, chunk_overlap),
        )

        # Build EmbeddingConfig
        emb_data = data.get("embedding_config", {}) or {}
        embedding_config = EmbeddingConfig(
            provider=emb_data.get("provider", embedding_provider),
            model_name=emb_data.get("model_name", embedding_model),
            dimension=int(emb_data.get("dimension", config.EMBED_DIM)),
        )

        # Build RetrievalConfig
        rc_data = data.get("retrieval_config", {}) or {}
        retrieval_cfg = RetrievalConfig(
            collection_name=col_name,
            top_k=rc_data.get("top_k", config.DEFAULT_TOP_K),
            score_threshold=rc_data.get("score_threshold", config.DEFAULT_SCORE_THRESHOLD),
            rerank=rc_data.get("rerank", False),
        )

        # Build tool manifest strictly from relevant_tools (attach ONLY relevant tools)
        tool_manifest: List[ToolDefinition] = []
        seen_tools: set[str] = set()
        for tool_data in data.get("tool_manifest", []):
            name = tool_data.get("name", "")
            if name in relevant_tools and name in TOOL_REGISTRY and name not in seen_tools:
                seen_tools.add(name)
                tool_manifest.append(
                    ToolDefinition(
                        name=name,
                        description=tool_data.get("description") or TOOL_REGISTRY[name].description,
                        parameters=TOOL_REGISTRY[name].parameters,
                        enabled=bool(tool_data.get("enabled", True)),
                    )
                )

        # Ensure auto-detected relevant tools (e.g. csv_lookup when CSVs uploaded) are attached
        for name in relevant_tools:
            if name in TOOL_REGISTRY and name not in seen_tools:
                seen_tools.add(name)
                tool_manifest.append(
                    ToolDefinition(
                        name=name,
                        description=TOOL_REGISTRY[name].description,
                        parameters=TOOL_REGISTRY[name].parameters,
                        enabled=True,
                    )
                )

        oc_data = data.get("output_contract", {}) or {}
        output_contract = OutputContract(
            format=FormatEnum(oc_data.get("format", "text")),
            max_tokens=oc_data.get("max_tokens", 1024),
            citation_style=CitationStyleEnum(oc_data.get("citation_style", "inline")),
            confidence_disclosure=oc_data.get("confidence_disclosure", False),
        )

        artifact = AgentArtifact(
            session_id=spec.session_id,
            version=0,
            system_prompt=data["system_prompt"],
            knowledge_base_config=kb_config,
            chunking_strategy=chunking_strategy,
            embedding_config=embedding_config,
            retrieval_config=retrieval_cfg,
            tool_manifest=tool_manifest,
            output_contract=output_contract,
        )

        self.validate_config(artifact)
        self._persist_config(artifact)

        logger.info(
            "AgentGenerator: created artifact v%d for session '%s' (%d relevant tools: %s)",
            artifact.version,
            artifact.session_id,
            len(tool_manifest),
            [t.name for t in tool_manifest],
        )
        return artifact

    @staticmethod
    def validate_config(artifact: AgentArtifact) -> None:
        """
        Validate the declarative AgentArtifact configuration.
        Raises ValueError if any constraint is violated.
        """
        errors: List[str] = []

        if not artifact.system_prompt or len(artifact.system_prompt.strip()) < 20:
            errors.append("system_prompt must be a non-empty prompt (>= 20 chars).")

        if not artifact.retrieval_config.collection_name:
            errors.append("retrieval_config.collection_name must not be empty.")

        if artifact.chunking_strategy.chunk_overlap >= artifact.chunking_strategy.chunk_size:
            errors.append("chunking_strategy.chunk_overlap must be smaller than chunk_size.")

        if artifact.embedding_config.dimension <= 0:
            errors.append("embedding_config.dimension must be positive.")

        for tool in artifact.tool_manifest:
            if tool.enabled and tool.name not in TOOL_REGISTRY:
                errors.append(f"Enabled tool '{tool.name}' is not registered in TOOL_REGISTRY.")

        if errors:
            raise ValueError("Invalid agent configuration: " + "; ".join(errors))

    @staticmethod
    def _persist_config(artifact: AgentArtifact) -> None:
        """Persist declarative agent_config.json to data/<session_id>/agent_config.json."""
        try:
            session_dir = config.DATA_DIR / artifact.session_id
            session_dir.mkdir(parents=True, exist_ok=True)
            cfg_path = session_dir / "agent_config.json"
            cfg_path.write_text(artifact.model_dump_json(indent=2), encoding="utf-8")
            logger.info("AgentGenerator: agent_config.json saved → %s", cfg_path)
        except Exception as exc:
            logger.warning("AgentGenerator: could not persist agent_config.json: %s", exc)

    def apply_patch(
        self,
        artifact: AgentArtifact,
        patch: dict,
    ) -> AgentArtifact:
        """
        Apply a Critic-Optimizer patch dict to the artifact and return a new version.
        patch keys: patch_target, system_prompt_section, new_text_to_add, retrieval_config_changes
        """
        new_artifact = artifact.bump_version()

        target = patch.get("patch_target", "system_prompt")
        new_text = patch.get("new_text_to_add", "")
        section = patch.get("system_prompt_section", "")

        if target == "system_prompt" and new_text and section:
            sp = new_artifact.system_prompt
            section_markers = {
                "IDENTITY": ["## 1.", "IDENTITY", "PERSONA"],
                "KNOWLEDGE_BOUNDARIES": ["## 2.", "KNOWLEDGE BOUND", "KNOWLEDGE"],
                "RETRIEVAL_INSTRUCTION": ["## 3.", "RETRIEVAL", "GROUNDING"],
                "TOOL_USAGE": ["## 4.", "TOOL USAGE", "TOOLS"],
                "REFUSAL_POLICY": ["## 5.", "REFUSAL", "REFUSE"],
                "OUTPUT_FORMAT": ["## 6.", "OUTPUT FORMAT", "FORMAT"],
                "SESSION_MEMORY": ["## 7.", "MEMORY", "SESSION"],
            }
            markers = section_markers.get(section, [])
            inserted = False
            for marker in markers:
                idx = sp.upper().find(marker.upper())
                if idx != -1:
                    next_section_idx = len(sp)
                    for _, other_markers in section_markers.items():
                        for om in other_markers:
                            omi = sp.upper().find(om.upper(), idx + len(marker))
                            if omi != -1 and omi < next_section_idx:
                                next_section_idx = omi
                    insert_pos = min(idx + 500, next_section_idx)
                    sp = sp[:insert_pos] + "\n\n" + new_text + "\n" + sp[insert_pos:]
                    inserted = True
                    break

            if not inserted:
                sp = sp + "\n\n---\nADDITIONAL GUIDANCE:\n" + new_text

            new_artifact = new_artifact.model_copy(update={"system_prompt": sp})

        elif target == "retrieval_config":
            rc_changes = patch.get("retrieval_config_changes", {}) or {}
            updates = {}
            if rc_changes.get("top_k") is not None:
                updates["top_k"] = max(1, min(20, int(rc_changes["top_k"])))
            if rc_changes.get("score_threshold") is not None:
                updates["score_threshold"] = max(0.0, min(1.0, float(rc_changes["score_threshold"])))
            if updates:
                new_rc = new_artifact.retrieval_config.model_copy(update=updates)
                new_artifact = new_artifact.model_copy(update={"retrieval_config": new_rc})

        elif target == "output_contract":
            oc_changes = patch.get("output_contract_changes", {}) or {}
            updates = {}
            if oc_changes.get("format") is not None:
                updates["format"] = FormatEnum(oc_changes["format"])
            if oc_changes.get("citation_style") is not None:
                updates["citation_style"] = CitationStyleEnum(oc_changes["citation_style"])
            if oc_changes.get("confidence_disclosure") is not None:
                updates["confidence_disclosure"] = bool(oc_changes["confidence_disclosure"])
            if updates:
                new_oc = new_artifact.output_contract.model_copy(update=updates)
                new_artifact = new_artifact.model_copy(update={"output_contract": new_oc})

        logger.info(
            "AgentGenerator: applied patch '%s' → artifact v%d",
            patch.get("failure_class", "?"),
            new_artifact.version,
        )
        return new_artifact
