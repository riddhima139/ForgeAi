"""
Generic Chat Runner – stateless, domain-agnostic inference engine.
Loads any valid generated agent JSON (AgentArtifact), connects to its
ChromaDB knowledge base, system prompt, retrieval config, and selected tools,
executes queries, returns document source references, and refuses unsupported questions.
"""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

import config
from llm.client import chat
from modules.agent_generator import AgentGenerator
from pipeline.state import AgentArtifact, ChatResponse, ConversationTurn
from tools import REGISTRY as TOOL_REGISTRY, execute_tool
from vector_store import chroma_client as chroma

logger = logging.getLogger(__name__)

_MAX_TOOL_ROUNDS = 3


class GenericChatRunner:
    """
    Usage:
        runner = GenericChatRunner()
        artifact = runner.load_agent("data/abc123/agent_config.json")
        response = runner.run(artifact, "What is the policy?", history=[])
    """

    @staticmethod
    def load_agent(source: Union[str, Path, Dict[str, Any], AgentArtifact]) -> AgentArtifact:
        """
        Load and validate any generated agent configuration from:
          - an AgentArtifact instance
          - a dict
          - a JSON string
          - a file path (str or Path) pointing to agent_config.json
        """
        if isinstance(source, AgentArtifact):
            artifact = source
        elif isinstance(source, dict):
            artifact = AgentArtifact.model_validate(source)
        elif isinstance(source, Path):
            raw = source.read_text(encoding="utf-8")
            artifact = AgentArtifact.model_validate_json(raw)
        elif isinstance(source, str):
            stripped = source.strip()
            if stripped.startswith("{"):
                artifact = AgentArtifact.model_validate_json(stripped)
            else:
                path = Path(stripped)
                if not path.exists():
                    raise FileNotFoundError(f"Agent config file not found: {path}")
                artifact = AgentArtifact.model_validate_json(path.read_text(encoding="utf-8"))
        else:
            raise TypeError(f"Unsupported agent source type: {type(source)}")

        AgentGenerator.validate_config(artifact)
        return artifact

    def run(
        self,
        artifact: Union[AgentArtifact, str, Path, Dict[str, Any]],
        user_message: str,
        history: Optional[List[ConversationTurn]] = None,
        override_top_k: Optional[int] = None,
    ) -> ChatResponse:
        loaded_artifact = self.load_agent(artifact)
        t0 = time.monotonic()

        # 1. Retrieve relevant chunks from the agent's ChromaDB collection
        rc = loaded_artifact.retrieval_config
        top_k = override_top_k or rc.top_k
        retrieved = chroma.query(
            col_name=rc.collection_name,
            query_text=user_message,
            top_k=top_k,
            score_threshold=rc.score_threshold,
        )

        # Build human-readable source references
        source_references = self._format_source_references(retrieved)

        # 2. Assemble context
        context_block = self._format_context(retrieved, loaded_artifact)

        # 3. Build messages list
        messages = self._build_messages(
            artifact=loaded_artifact,
            context_block=context_block,
            user_message=user_message,
            history=history or [],
        )

        # 4. Prepare tool schemas ONLY for enabled tools in this agent's manifest
        enabled_tools = [t for t in loaded_artifact.tool_manifest if t.enabled]
        openai_tools = None
        if enabled_tools:
            openai_tools = [
                TOOL_REGISTRY[t.name].openai_schema()
                for t in enabled_tools
                if t.name in TOOL_REGISTRY
            ] or None

        # 5. Chat completion (with tool loop)
        total_usage: Dict[str, int] = {}
        tool_calls_made: List[str] = []
        final_answer = ""

        for round_idx in range(_MAX_TOOL_ROUNDS + 1):
            result = chat(
                messages,
                temperature=config.LLM_TEMPERATURE,
                max_tokens=loaded_artifact.output_contract.max_tokens,
                tools=openai_tools if round_idx < _MAX_TOOL_ROUNDS else None,
            )
            for k, v in result["usage"].items():
                total_usage[k] = total_usage.get(k, 0) + v

            if result["tool_calls"]:
                if result.get("raw_message"):
                    messages.append(result["raw_message"])
                else:
                    messages.append({
                        "role": "assistant",
                        "content": result["content"] or "",
                        "tool_calls": [
                            {
                                "id": tc["id"],
                                "type": "function",
                                "function": {
                                    "name": tc["name"],
                                    "arguments": json.dumps(tc.get("arguments", {}) or {}),
                                },
                            }
                            for tc in result["tool_calls"]
                        ],
                    })
                for tc in result["tool_calls"]:
                    tool_calls_made.append(tc["name"])
                    args = dict(tc.get("arguments", {}) or {})
                    if tc["name"] == "csv_lookup" and "session_id" not in args:
                        args["session_id"] = loaded_artifact.session_id
                    tool_result = execute_tool(tc["name"], args)
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tc["id"],
                        "name": tc["name"],
                        "content": tool_result,
                    })
            else:
                final_answer = result["content"]
                break

        latency_ms = (time.monotonic() - t0) * 1000

        logger.debug(
            "GenericChatRunner: session=%s, chunks=%d, tools=%s, latency=%.0fms",
            loaded_artifact.session_id,
            len(retrieved),
            tool_calls_made,
            latency_ms,
        )

        return ChatResponse(
            answer=final_answer,
            retrieved_chunks=retrieved,
            source_references=source_references,
            token_usage=total_usage,
            latency_ms=round(latency_ms, 1),
            tool_calls_made=tool_calls_made,
        )

    # ── Helpers ────────────────────────────────────────────────────────────────

    @staticmethod
    def _format_source_references(retrieved: List[Dict[str, Any]]) -> List[str]:
        refs: List[str] = []
        seen: set[str] = set()
        for chunk in retrieved:
            meta = chunk.get("metadata", {})
            source = meta.get("source_file", "unknown")
            page = meta.get("page_number", "?")
            score = chunk.get("score", 0.0)
            label = f"{source} (p.{page}, relevance={score:.2f})"
            if label not in seen:
                seen.add(label)
                refs.append(label)
        return refs

    def _format_context(
        self, retrieved: List[Dict[str, Any]], artifact: AgentArtifact
    ) -> str:
        if not retrieved:
            return (
                "No relevant document chunks were found for this query. "
                "If this question is outside your knowledge base or unsupported by your documents, "
                "refuse politely per your REFUSAL POLICY and do NOT fabricate facts."
            )

        lines = ["=== RETRIEVED CONTEXT ==="]
        for i, chunk in enumerate(retrieved, 1):
            meta = chunk.get("metadata", {})
            source = meta.get("source_file", "unknown")
            page = meta.get("page_number", "?")
            score = chunk.get("score", 0)
            text = chunk["text"][: config.MAX_CHUNK_CHARS]
            lines.append(
                f"\n[Chunk {i} | Source: {source}, p.{page} | Relevance: {score:.2f}]\n{text}"
            )
        lines.append("\n=== END CONTEXT ===")
        return "\n".join(lines)

    def _build_messages(
        self,
        artifact: AgentArtifact,
        context_block: str,
        user_message: str,
        history: List[ConversationTurn],
    ) -> List[Dict[str, str]]:
        messages: List[Dict[str, str]] = [
            {"role": "system", "content": artifact.system_prompt},
            {
                "role": "system",
                "content": f"OUTPUT FORMAT CONTRACT: {artifact.output_contract.format.value}, "
                f"max_tokens={artifact.output_contract.max_tokens}, "
                f"citation_style={artifact.output_contract.citation_style.value}",
            },
        ]

        if context_block:
            messages.append({"role": "system", "content": context_block})

        for turn in history[-config.MAX_HISTORY_TURNS:]:
            messages.append({"role": turn.role, "content": turn.content})

        messages.append({"role": "user", "content": user_message})
        return messages
