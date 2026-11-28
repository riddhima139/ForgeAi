"""
Live Chat – Dark × Orange Studio Workspace.
"""
from __future__ import annotations

import html
import os
import sys
from typing import List

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

import streamlit as st

from ui.components.chat_widget import render_chat
from ui.components.theme import render_session_selector

render_session_selector("chat")

with st.sidebar:
    with st.expander("Import Agent JSON", icon=":material/upload_file:"):
        st.caption("Load a saved `forgeai_agent_*.json` config directly.")
        up = st.file_uploader("agent_config.json", type=["json"], key="upload_agent_json")
        if up:
            try:
                from modules.generic_chat_runner import GenericChatRunner
                loaded = GenericChatRunner.load_agent(up.read().decode("utf-8"))
                st.session_state["artifact"] = loaded
                st.session_state["spec"] = None
                st.session_state["report"] = None
                st.success(f"Loaded `{loaded.session_id}` v{loaded.version}")
            except Exception as e:
                st.error(f"{e}")

artifact = st.session_state.get("artifact")
spec = st.session_state.get("spec")
report = st.session_state.get("report")

if artifact is None:
    st.markdown(
        '<div class="forge-hero">'
        '  <div class="forge-hero-eyebrow"><span class="forge-eyebrow-dot"></span> Live Chat</div>'
        '  <div class="forge-hero-title">Talk to Your <span class="accent">Agent</span></div>'
        '  <div class="forge-hero-sub">'
        '    Your agent uses its grounding documents and tools to answer accurately.'
        '  </div>'
        '</div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        '<div class="forge-empty">'
        '  <div class="forge-empty-icon">'
        '    <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '      <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>'
        '    </svg>'
        '  </div>'
        '  <div class="forge-empty-title">No agent loaded</div>'
        '  <div class="forge-empty-sub">'
        '    Build a new agent or select an existing forged session from the sidebar.'
        '  </div>'
        '</div>',
        unsafe_allow_html=True,
    )
    st.write("")
    if st.button("Create New Agent", icon=":material/add_circle:", type="primary"):
        st.switch_page("ui/pages/1_Build_Agent.py")
    st.stop()

domain = (spec.domain if spec else None) or (report.domain if report else "Forged Agent")
persona = spec.persona_name if spec else "Agent"
rc = artifact.retrieval_config

# ── Compact Live Agent Studio Banner ──────────────────────────────────────────
grade_html = ""
if report:
    g = report.grade.value
    grade_html = (
        f'<div class="live-banner-right">'
        f'  <span class="forge-badge badge-{g}">Grade {g}</span>'
        f'  <div class="live-grade-box">'
        f'    <div class="live-grade-val"><span>{report.final_pass_rate:.0%}</span></div>'
        f'    <div class="live-grade-sub">Eval Pass Rate</div>'
        f'  </div>'
        f'</div>'
    )

st.markdown(
    f'<div class="live-banner">'
    f'  <div class="live-banner-left">'
    f'    <div class="live-banner-badges">'
    f'      <span class="live-pill"><span class="live-pill-dot"></span> Live Agent</span>'
    f'      <span class="version-pill">v{artifact.version}</span>'
    f'    </div>'
    f'    <div class="live-banner-title">{html.escape(persona)} · <span class="accent">{html.escape(domain)}</span></div>'
    f'    <div class="live-banner-sub">Session <code>{html.escape(artifact.session_id)}</code> · Collection <code>{html.escape(rc.collection_name)}</code></div>'
    f'  </div>'
    f'  {grade_html}'
    f'</div>',
    unsafe_allow_html=True,
)

# ── Build domain-tailored starter prompts ─────────────────────────────────────
starter_prompts: List[str] = []
req = getattr(spec, "requirements", None) if spec else None
if req and getattr(req, "must_answer", None):
    for item in req.must_answer[:2]:
        starter_prompts.append(f"Explain {item.topic.lower()}")
if spec and getattr(spec, "out_of_scope", None):
    starter_prompts.append(f"Can you help with {spec.out_of_scope[0].lower()}?")
if len(starter_prompts) < 3:
    defaults = [
        f"What can you help me with for {domain}?",
        "Summarize the main rules in your documents.",
        "What topics are outside your scope?",
    ]
    for d in defaults:
        if len(starter_prompts) >= 3:
            break
        if d not in starter_prompts:
            starter_prompts.append(d)

# ── Main Workspace: Chat Stage + Agent Inspector ──────────────────────────────
col_chat, col_meta = st.columns([2.65, 1.15], gap="large")

with col_chat:
    render_chat(
        artifact,
        session_key=f"chat_{artifact.session_id}",
        starter_prompts=starter_prompts[:3],
        domain_label=domain,
        persona_label=persona,
    )

with col_meta:
    with st.container(border=True):
        st.markdown(
            '<div class="inspector-header">'
            '  <span class="inspector-title">Agent Inspector</span>'
            '  <span class="version-pill">Active</span>'
            '</div>',
            unsafe_allow_html=True,
        )

        if report:
            st.markdown(
                f'<div class="inspector-score-grid">'
                f'  <div class="inspector-score-box">'
                f'    <div class="inspector-score-lbl">Grade</div>'
                f'    <div class="inspector-score-val orange">{report.grade.value}</div>'
                f'  </div>'
                f'  <div class="inspector-score-box">'
                f'    <div class="inspector-score-lbl">Correct</div>'
                f'    <div class="inspector-score-val">{report.final_eval_results.correctness_avg:.1f}</div>'
                f'  </div>'
                f'  <div class="inspector-score-box">'
                f'    <div class="inspector-score-lbl">Ground</div>'
                f'    <div class="inspector-score-val">{report.final_eval_results.grounding_avg:.1f}</div>'
                f'  </div>'
                f'</div>',
                unsafe_allow_html=True,
            )

        st.markdown('<div class="inspector-section">Retrieval & Contract</div>', unsafe_allow_html=True)
        for label, value in [
            ("Collection", rc.collection_name),
            ("Top-K", rc.top_k),
            ("Threshold", rc.score_threshold),
            ("Format", artifact.output_contract.format.value),
            ("Citations", artifact.output_contract.citation_style.value),
        ]:
            val_str = html.escape(str(value))
            st.markdown(
                f'<div class="stat-row">'
                f'  <span class="stat-label">{label}</span>'
                f'  <span class="stat-value" title="{val_str}"><code>{val_str}</code></span>'
                f'</div>',
                unsafe_allow_html=True,
            )

        st.markdown('<div class="inspector-section">Enabled Tools</div>', unsafe_allow_html=True)
        enabled = [t.name for t in artifact.tool_manifest if t.enabled]
        if enabled:
            chips_html = "".join(f'<span class="tool-chip">{html.escape(t)}</span>' for t in enabled)
        else:
            chips_html = '<span class="tool-chip none">No tools enabled</span>'
        st.markdown(f'<div class="tool-chips">{chips_html}</div>', unsafe_allow_html=True)

        with st.expander("System Prompt", icon=":material/description:"):
            st.code(artifact.system_prompt, language="markdown")

        st.write("")
        if st.button("Clear Chat", icon=":material/delete:", width="stretch"):
            st.session_state[f"chat_{artifact.session_id}"] = []
            st.session_state[f"chat_{artifact.session_id}_meta"] = []
            st.rerun()
        if report and st.button("Quality Report", icon=":material/analytics:", width="stretch"):
            st.switch_page("ui/pages/3_Quality_Report.py")
