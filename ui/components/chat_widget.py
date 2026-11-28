"""
Streamlit chat widget – live chat interface for the generated agent.
"""
from __future__ import annotations

import html
from pathlib import Path
from typing import Any, Dict, List, Optional

import streamlit as st

from pipeline.state import AgentArtifact, ConversationTurn

_ICON_PATH = Path(__file__).resolve().parent.parent / "assets" / "forgeai_icon.png"


@st.cache_resource(show_spinner=False)
def _get_runner():
    from modules.generic_chat_runner import GenericChatRunner
    return GenericChatRunner()


def _assistant_avatar() -> str:
    return str(_ICON_PATH) if _ICON_PATH.exists() else ":material/smart_toy:"


def _render_turn_meta(meta: Dict[str, Any]) -> None:
    """Render persistent source pills, chunk inspector, and latency/token telemetry."""
    if not meta:
        return

    pills: List[str] = []
    latency = meta.get("latency_ms")
    tokens = meta.get("tokens")
    if latency is not None:
        pills.append(f'<span class="chat-pill">{latency:.0f} ms</span>')
    if tokens is not None:
        pills.append(f'<span class="chat-pill">{tokens} tokens</span>')
    for tool in meta.get("tools", []):
        pills.append(f'<span class="chat-pill tool">tool: {html.escape(str(tool))}</span>')
    for ref in meta.get("sources", []):
        pills.append(f'<span class="chat-pill source">{html.escape(str(ref))}</span>')

    if pills:
        st.markdown(f'<div class="chat-meta-bar">{"".join(pills)}</div>', unsafe_allow_html=True)

    chunks = meta.get("chunks", [])
    if chunks:
        with st.expander(f"{len(chunks)} source chunk(s)", icon=":material/attach_file:"):
            for i, chunk in enumerate(chunks, 1):
                cmeta = chunk.get("metadata", {})
                src = html.escape(str(cmeta.get("source_file", "?")))
                page = html.escape(str(cmeta.get("page_number", "?")))
                score = float(chunk.get("score", 0.0))
                snippet = html.escape(str(chunk.get("text", ""))[:320])
                st.markdown(
                    f'<div class="chunk-card">'
                    f'  <div class="chunk-card-head">'
                    f'    <span>[{i}] {src} · p.{page}</span>'
                    f'    <span class="chunk-score">{score:.2f}</span>'
                    f'  </div>'
                    f'  <div class="chunk-snippet">{snippet}</div>'
                    f'</div>',
                    unsafe_allow_html=True,
                )


def render_chat(
    artifact: AgentArtifact,
    session_key: str = "chat_history",
    starter_prompts: Optional[List[str]] = None,
    domain_label: str = "Forged Agent",
    persona_label: str = "Agent",
) -> None:
    """
    Render an interactive chat workspace for the given artifact.
    Maintains conversation history in st.session_state[session_key] and
    per-turn telemetry/sources in st.session_state[f"{session_key}_meta"].
    """
    meta_key = f"{session_key}_meta"
    pending_key = f"{session_key}_pending"

    if session_key not in st.session_state:
        st.session_state[session_key] = []
    if meta_key not in st.session_state:
        st.session_state[meta_key] = []

    history: List[ConversationTurn] = st.session_state[session_key]
    meta_list: List[Dict[str, Any]] = st.session_state[meta_key]

    prompts = starter_prompts or [
        "What topics can you help me with?",
        "Summarize the key policies in your knowledge base.",
        "What kinds of requests are outside your scope?",
    ]

    assistant_av = _assistant_avatar()
    chosen_starter: Optional[str] = None

    with st.container(key="chat_stage"):
        with st.container(height=470, border=False):
            if not history:
                st.markdown(
                    f'<div class="chat-welcome">'
                    f'  <div class="chat-welcome-icon">'
                    f'    <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round">'
                    f'      <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>'
                    f'    </svg>'
                    f'  </div>'
                    f'  <div class="chat-welcome-title">Ready to chat with {html.escape(persona_label)}</div>'
                    f'  <div class="chat-welcome-sub">'
                    f'    Grounded on <strong>{html.escape(domain_label)}</strong> documents. '
                    f'    Pick a starter prompt below or type your own question.'
                    f'  </div>'
                    f'</div>',
                    unsafe_allow_html=True,
                )
                p_cols = st.columns(len(prompts))
                for idx, (pcol, prompt_text) in enumerate(zip(p_cols, prompts)):
                    if pcol.button(
                        prompt_text,
                        key=f"{session_key}_starter_{idx}",
                        width="stretch",
                    ):
                        chosen_starter = prompt_text
            else:
                assistant_idx = 0
                for turn in history:
                    av = ":material/person:" if turn.role == "user" else assistant_av
                    with st.chat_message(turn.role, avatar=av):
                        st.markdown(turn.content)
                        if turn.role == "assistant":
                            if assistant_idx < len(meta_list):
                                _render_turn_meta(meta_list[assistant_idx])
                            assistant_idx += 1

    typed_input = st.chat_input(f"Ask {persona_label} a question…")
    user_input = typed_input or chosen_starter or st.session_state.pop(pending_key, None)

    if user_input:
        with st.spinner("Retrieving context and reasoning…"):
            response = _get_runner().run(artifact, user_input, history=history)

        history.append(ConversationTurn(role="user", content=user_input))
        history.append(ConversationTurn(role="assistant", content=response.answer))
        meta_list.append({
            "latency_ms": response.latency_ms,
            "tokens": response.token_usage.get("total_tokens", "?"),
            "tools": list(response.tool_calls_made or []),
            "sources": list(response.source_references or []),
            "chunks": list(response.retrieved_chunks or []),
        })
        st.session_state[session_key] = history
        st.session_state[meta_key] = meta_list
        st.rerun()
