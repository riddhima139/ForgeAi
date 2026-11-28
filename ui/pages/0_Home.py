"""
Home Dashboard – Dark × Orange design system.
"""
from __future__ import annotations
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

import streamlit as st
from ui.components.theme import get_sessions_summary, load_session_into_state, _section

# ── Hero ──────────────────────────────────────────────────────────────────────
with st.container(key="hero_banner"):
    col_hero, col_cta = st.columns([3.8, 1.2], vertical_alignment="bottom")
    with col_hero:
        st.markdown(
            '<div class="forge-hero">'
            '  <div class="forge-hero-eyebrow"><span class="forge-eyebrow-dot"></span> Meta-Agent Platform · v2</div>'
            '  <div class="forge-hero-title">'
            '    Build Agents<br><span class="accent">That Actually Work.</span>'
            '  </div>'
            '  <div class="forge-hero-sub">'
            '    Drop a brief. Upload your docs. ForgeAI interviews, synthesizes,'
            '    adversarially tests, and self-optimizes your chatbot — end to end.'
            '  </div>'
            '</div>',
            unsafe_allow_html=True,
        )
    with col_cta:
        st.markdown(
            '<div class="hero-orbital-wrap">'
            '  <svg class="hero-orbital-svg" viewBox="0 0 120 120" fill="none">'
            '    <defs>'
            '      <radialGradient id="forgeOrbCore" cx="50%" cy="50%" r="50%">'
            '        <stop offset="0%" stop-color="#FF7A1A" stop-opacity="0.45"/>'
            '        <stop offset="55%" stop-color="#C84B00" stop-opacity="0.14"/>'
            '        <stop offset="100%" stop-color="#000000" stop-opacity="0"/>'
            '      </radialGradient>'
            '    </defs>'
            '    <circle class="hero-orbit-core" cx="60" cy="60" r="30" fill="url(#forgeOrbCore)"/>'
            '    <g class="hero-orbit-cw">'
            '      <circle cx="60" cy="60" r="52" stroke="rgba(255,107,0,0.22)" stroke-width="1" stroke-dasharray="10 8 2 8"/>'
            '      <circle cx="60" cy="8" r="2.6" fill="#FF7A1A"/>'
            '      <circle cx="112" cy="60" r="1.6" fill="rgba(255,140,56,0.55)"/>'
            '    </g>'
            '    <g class="hero-orbit-ccw">'
            '      <circle cx="60" cy="60" r="36" stroke="rgba(255,140,56,0.28)" stroke-width="1" stroke-dasharray="18 10"/>'
            '      <circle cx="24" cy="60" r="2.1" fill="#FFA252"/>'
            '    </g>'
            '    <circle cx="60" cy="60" r="18" stroke="rgba(255,107,0,0.18)" stroke-width="1"/>'
            '    <path d="M60 49 L62.8 57.2 L71 60 L62.8 62.8 L60 71 L57.2 62.8 L49 60 L57.2 57.2 Z" fill="#FF7A1A" fill-opacity="0.82"/>'
            '  </svg>'
            '</div>',
            unsafe_allow_html=True,
        )
        if st.button("New Agent", icon=":material/add_circle:", type="primary", width="stretch"):
            st.switch_page("ui/pages/1_Build_Agent.py")

# ── Metrics ───────────────────────────────────────────────────────────────────
sessions = get_sessions_summary()
completed = [s for s in sessions if s.get("grade") and s.get("pass_rate") is not None]

total_agents    = len(sessions)
completed_count = len(completed)
avg_pass_rate   = (
    f"{(sum(s['pass_rate'] for s in completed) / completed_count):.0%}"
    if completed_count > 0 else "—"
)
latest_grade = completed[0]["grade"] if completed else "—"

m1, m2, m3, m4 = st.columns(4)
m1.metric("Forged Agents",      total_agents)
m2.metric("Completed Evals",    completed_count)
m3.metric("Avg Pass Rate",      avg_pass_rate)
m4.metric("Latest Grade",       latest_grade)

# ── Pipeline Overview ─────────────────────────────────────────────────────────
_section("PIPELINE ARCHITECTURE")

steps = [
    ("1", "Intake & Grounding",
     "Clarifies requirements (≤ 5 questions) and verifies document coverage via ChromaDB embeddings."),
    ("2", "Agent Synthesis",
     "Generates a 7-section system prompt, retrieval config, tool manifest, and output contract."),
    ("3", "Adversarial Eval",
     "Auto-generates 20+ tests across 7 categories — correctness, grounding, refusal, and more."),
    ("4", "Critic-Optimizer",
     "Classifies failures and applies targeted patches (≤ 3 iterations) with honest A–F grading."),
]
cols = st.columns(4)
for col, (n, title, desc) in zip(cols, steps):
    col.markdown(
        f'<div class="forge-card">'
        f'  <div class="forge-card-step">{n}</div>'
        f'  <div class="forge-card-title">{title}</div>'
        f'  <div class="forge-card-sub">{desc}</div>'
        f'</div>',
        unsafe_allow_html=True,
    )

# ── Agent Registry ────────────────────────────────────────────────────────────
_section("FORGED AGENTS REGISTRY")

if not sessions:
    st.markdown(
        '<div class="forge-empty">'
        '  <div class="forge-empty-icon">'
        '    <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '      <rect x="3" y="11" width="18" height="10" rx="2"/><circle cx="12" cy="5" r="2"/><path d="M12 7v4"/><line x1="8" y1="16" x2="8" y2="16"/><line x1="16" y1="16" x2="16" y2="16"/>'
        '    </svg>'
        '  </div>'
        '  <div class="forge-empty-title">No agents forged yet</div>'
        '  <div class="forge-empty-sub">'
        '    Click <strong>New Agent</strong> above or load a demo blueprint below.'
        '  </div>'
        '</div>',
        unsafe_allow_html=True,
    )
else:
    for s in sessions[:10]:
        sid = s["session_id"]
        grade = s.get("grade")
        pass_rate = s.get("pass_rate")
        has_report = grade is not None and pass_rate is not None

        with st.container(border=True):
            rc1, rc2, rc3, rc4 = st.columns([3, 1.5, 1.2, 1.8])
            with rc1:
                dot_cls = "" if has_report else " pending"
                st.markdown(
                    f'<span class="agent-status-dot{dot_cls}"></span>'
                    f'<strong>{s["domain"]}</strong> &nbsp;<code>{sid}</code>',
                    unsafe_allow_html=True,
                )
                st.caption(f"{s['created_at'][:19].replace('T', ' ')} UTC · {s['status']}")
            with rc2:
                if has_report:
                    st.markdown(
                        f'<span class="forge-badge badge-{grade}">Grade {grade}</span>'
                        f'&nbsp;&nbsp;<strong>{pass_rate:.0%}</strong> pass',
                        unsafe_allow_html=True,
                    )
                else:
                    st.markdown('<span class="forge-badge badge-neutral">In Progress</span>', unsafe_allow_html=True)
            with rc3:
                if st.button("Report", icon=":material/analytics:", key=f"rep_{sid}", width="stretch", disabled=not has_report):
                    if load_session_into_state(sid):
                        st.switch_page("ui/pages/3_Quality_Report.py")
            with rc4:
                has_art = bool(s.get("has_artifact"))
                if st.button("Live Chat", icon=":material/chat:", key=f"chat_{sid}", width="stretch", disabled=not has_art):
                    if load_session_into_state(sid):
                        st.switch_page("ui/pages/2_Live_Chat.py")

# ── Demo Blueprints ───────────────────────────────────────────────────────────
st.markdown('<hr>', unsafe_allow_html=True)
_section("DEMO BLUEPRINTS")
st.caption("Load a complete domain brief and document bundle directly into the builder.")

d1, d2 = st.columns(2)
with d1:
    with st.container(border=True):
        st.markdown("#### :material/work: HR Policy Bot")
        st.markdown(
            "Acme Corp employee assistant for leave policies, expense reimbursement, "
            "remote work rules, and disciplinary procedures. Refuses legal, medical, and salary advice."
        )
        if st.button("Load HR Blueprint", icon=":material/arrow_forward:", key="hr_demo", use_container_width=True):
            import importlib.util as _ilu
            demo_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "demos", "hr"))
            _spec = _ilu.spec_from_file_location("_hr", os.path.join(demo_dir, "run_demo.py"))
            _mod  = _ilu.module_from_spec(_spec); _spec.loader.exec_module(_mod)
            with open(os.path.join(demo_dir, "brief.txt"), encoding="utf-8") as f:
                brief = f.read().strip()
            st.session_state["prefill_demo"] = {
                "name": "HR Policy Bot", "brief": brief,
                "files": [
                    ("employee_handbook.txt",      _mod.EMPLOYEE_HANDBOOK),
                    ("leave_policy_addendum.txt",  _mod.LEAVE_POLICY_ADDENDUM),
                    ("code_of_conduct.txt",        _mod.CODE_OF_CONDUCT),
                ],
            }
            st.switch_page("ui/pages/1_Build_Agent.py")

with d2:
    with st.container(border=True):
        st.markdown("#### :material/anchor: Ship Spares Procurement Bot")
        st.markdown(
            "Maritime procurement assistant for spare parts catalogs, approved vendor lists, "
            "procurement SOPs, and lead times. Refuses purchase approvals and external pricing disclosure."
        )
        if st.button("Load Ship Spares Blueprint", icon=":material/arrow_forward:", key="ship_demo", use_container_width=True):
            import importlib.util as _ilu
            demo_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "demos", "ship_spares"))
            _spec = _ilu.spec_from_file_location("_ship", os.path.join(demo_dir, "run_demo.py"))
            _mod  = _ilu.module_from_spec(_spec); _spec.loader.exec_module(_mod)
            with open(os.path.join(demo_dir, "brief.txt"), encoding="utf-8") as f:
                brief = f.read().strip()
            st.session_state["prefill_demo"] = {
                "name": "Ship Spares Procurement Bot", "brief": brief,
                "files": [
                    ("spare_parts_catalog.csv",   _mod.SPARE_PARTS_CATALOG),
                    ("approved_vendor_list.pdf",  _mod.VENDOR_LIST),
                    ("procurement_sop.pdf",        _mod.PROCUREMENT_SOP),
                ],
            }
            st.switch_page("ui/pages/1_Build_Agent.py")
