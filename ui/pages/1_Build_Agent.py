"""
Create New Agent – polished wizard flow with animated step tracker.
"""
from __future__ import annotations
import os, sys
from typing import TYPE_CHECKING
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

import streamlit as st
import config
from ui.components.progress_tracker import render_progress_log
from ui.components.theme import _section

if TYPE_CHECKING:
    from pipeline.orchestrator import PipelineOrchestrator

# ── State ─────────────────────────────────────────────────────────────────────
_DEFAULTS = {
    "orchestrator": None, "intake_question": None, "intake_done": False,
    "requirements_confirmed": False, "qa_count": 0, "progress_log": [],
    "build_finished": False, "build_report": None, "artifact": None, "spec": None,
}
for k, v in _DEFAULTS.items():
    if k not in st.session_state:
        st.session_state[k] = v

def _reset():
    for k, v in _DEFAULTS.items():
        st.session_state[k] = [] if isinstance(v, list) else v
    st.session_state.pop("prefill_demo", None)

# ── Current step ──────────────────────────────────────────────────────────────
# Back-compat: if a test sets `report` alongside `build_finished` or without `orchestrator`
# only treat as completed when this wizard actually ran or explicitly flagged `build_finished`.
_active_report = st.session_state.build_report or (
    st.session_state.get("report") if st.session_state.build_finished else None
)
if   _active_report is not None:                   cur = 5
elif st.session_state.requirements_confirmed:      cur = 4
elif st.session_state.intake_done:                 cur = 3
elif st.session_state.orchestrator is not None:    cur = 2
else:                                              cur = 1

# ── Wizard Banner ─────────────────────────────────────────────────────────────
_STEPS = [
    (
        "Brief & Docs",
        "Upload & prompt",
        '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/></svg>',
    ),
    (
        "Intake",
        "Clarify scope",
        '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>',
    ),
    (
        "Review",
        "Verify spec",
        '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 11l3 3L22 4"/><path d="M21 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11"/></svg>',
    ),
    (
        "Build",
        "Forge & optimize",
        '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/></svg>',
    ),
]
_CHECK_SVG = (
    '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">'
    '<polyline points="20 6 9 17 4 12"/></svg>'
)
_CHEVRON_SVG = (
    '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
    'stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">'
    '<polyline points="9 18 15 12 9 6"/></svg>'
)

_step_descriptions = {
    1: "Upload your documents and describe your agent",
    2: "Answer a few questions to clarify requirements",
    3: "Review the extracted specification",
    4: "Pipeline is running — sit back and relax",
}

if _active_report is None:
    _domain_pill = ""
    if st.session_state.spec is not None:
        d = st.session_state.spec.domain
        _domain_pill = f'<span class="version-pill" style="margin-left:0.4rem;">{d}</span>'

    _cur_desc = _step_descriptions.get(min(cur, 4), "")
    st.markdown(
        f'<div class="wizard-banner">'
        f'  <div class="wizard-banner-left">'
        f'    <div class="wizard-banner-badges">'
        f'      <span class="live-pill"><span class="live-pill-dot"></span>Agent Builder</span>'
        f'      <span class="version-pill">Pipeline v2</span>'
        f'      {_domain_pill}'
        f'    </div>'
        f'    <div class="wizard-banner-title">Create New <span class="accent">Agent</span></div>'
        f'    <div class="wizard-banner-sub">{_cur_desc}</div>'
        f'  </div>'
        f'  <div class="wizard-banner-right">'
        f'    <div class="wizard-step-counter">'
        f'      <div class="wizard-step-num">{min(cur,4)}<span style="font-size:1rem;color:#555;font-weight:500">/4</span></div>'
        f'      <div class="wizard-step-lbl">Step</div>'
        f'    </div>'
        f'  </div>'
        f'</div>',
        unsafe_allow_html=True,
    )

# ── Animated Studio Step Tracker ──────────────────────────────────────────────
def _step_state(i: int) -> str:
    if _active_report is not None or i < cur:
        return "done"
    if i == cur:
        return "active"
    return "pending"

_rail_pct = 100 if _active_report is not None else {1: 25, 2: 50, 3: 75, 4: 92}.get(cur, 25)
_rail_cls = " all-done" if _active_report is not None else ""

_tracker_html = '<div class="step-tracker-shell"><div class="step-tracker">'
for idx, (lbl, sub, svg_icon) in enumerate(_STEPS, 1):
    state = _step_state(idx)
    icon_html = _CHECK_SVG if state == "done" else svg_icon
    if state == "active":
        eyebrow = f'<span class="step-node-live-dot"></span>Step 0{idx}'
    elif state == "done":
        eyebrow = f'0{idx} · Done'
    else:
        eyebrow = f'Step 0{idx}'

    _tracker_html += (
        f'<div class="step-node {state}">'
        f'  <div class="step-node-icon">{icon_html}</div>'
        f'  <div class="step-node-meta">'
        f'    <div class="step-node-eyebrow">{eyebrow}</div>'
        f'    <div class="step-node-title">{lbl}</div>'
        f'    <div class="step-node-sub">{sub}</div>'
        f'  </div>'
        f'</div>'
    )
    if idx < len(_STEPS):
        next_state = _step_state(idx + 1)
        conn_cls = "done" if state == "done" and next_state == "done" else ("active" if next_state == "active" else "")
        _tracker_html += f'<div class="step-connector {conn_cls}">{_CHEVRON_SVG}</div>'

_tracker_html += (
    f'</div>'
    f'<div class="step-tracker-rail">'
    f'  <div class="step-tracker-rail-fill{_rail_cls}" style="width:{_rail_pct}%"></div>'
    f'</div>'
    f'</div>'
)

st.markdown(_tracker_html, unsafe_allow_html=True)

# ── Sidebar controls ──────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown(
        '<div class="sb-section-hdr"><span class="sb-section-dot"></span><span>Build Controls</span></div>',
        unsafe_allow_html=True,
    )
    if st.button("Start Over", icon=":material/refresh:", width="stretch"):
        _reset(); st.rerun()

# ── Step 1 — Brief & Docs ─────────────────────────────────────────────────────
if st.session_state.orchestrator is None and _active_report is None:
    prefill = st.session_state.get("prefill_demo")
    default_brief = prefill["brief"] if prefill else ""

    if prefill:
        st.info(f"Demo loaded: **{prefill['name']}** ({len(prefill['files'])} docs). Edit below or hit **Start Generation**.")

    with st.container(border=True):
        _section("STEP 1 — AGENT BRIEF & KNOWLEDGE DOCUMENTS")

        brief = st.text_area(
            "Agent brief (one paragraph):",
            value=default_brief, height=140,
            placeholder=(
                "Example: Build a chatbot for Acme Corp employees to ask about leave policies, "
                "expense reimbursement, and remote work rules. Must refuse legal or medical advice."
            ),
        )
        st.write("")
        uploaded = st.file_uploader(
            "Upload grounding documents (PDF, CSV, TXT, MD)",
            accept_multiple_files=True, type=["pdf","csv","txt","md"],
        )
        if prefill and not uploaded:
            with st.expander(f"Pre-loaded documents ({len(prefill['files'])})", icon=":material/attach_file:"):
                for fname, raw in prefill["files"]:
                    st.markdown(f"- `{fname}` ({len(raw):,} bytes)")

        st.write("")
        c_btn, _ = st.columns([1.2, 2.8])
        start_btn = c_btn.button(
            "Start Generation", icon=":material/rocket_launch:", type="primary",
            width="stretch", disabled=not brief.strip()
        )

    if start_btn:
        files = [(f.name, f.read()) for f in (uploaded or [])]
        if not files and prefill: files = list(prefill["files"])
        if not files:
            st.warning("Please upload at least one document.")
        else:
            from pipeline.orchestrator import PipelineOrchestrator
            orch = PipelineOrchestrator()
            st.session_state.update(orchestrator=orch, progress_log=[], intake_done=False,
                                    requirements_confirmed=False, qa_count=0,
                                    build_finished=False, build_report=None,
                                    artifact=None, spec=None)
            try:
                with st.spinner("Analysing brief and documents…"):
                    q = orch.start_intake(brief.strip(), files)
                st.session_state.intake_question = q
                if q is None:
                    st.session_state.spec = orch.compile_intake()
                    st.session_state.intake_done = True
                else:
                    st.session_state.qa_count = 1
                st.rerun()
            except Exception as e:
                st.session_state.orchestrator = None
                st.error(f"Intake error: {e}")

# ── Step 2 — Intake Interview ─────────────────────────────────────────────────
orch: PipelineOrchestrator | None = st.session_state.orchestrator
if orch is not None and not st.session_state.intake_done:
    q = st.session_state.intake_question
    if q:
        with st.container(border=True):
            _section("STEP 2 — INTAKE INTERVIEW")
            qa_num = st.session_state.qa_count
            st.progress(
                min(qa_num / config.MAX_INTAKE_QUESTIONS, 1.0),
                text=f"Question {qa_num} of {config.MAX_INTAKE_QUESTIONS}",
            )
            # Styled question card
            st.markdown(
                f'<div class="interview-q-card">{q}</div>',
                unsafe_allow_html=True,
            )
            with st.form("intake_form", clear_on_submit=True):
                answer = st.text_input("Your answer:", placeholder="Type a concise answer…")
                cs, ck = st.columns(2)
                submitted  = cs.form_submit_button("Submit Answer", icon=":material/check_circle:", type="primary", width="stretch")
                skip_rest  = ck.form_submit_button("Finish Intake", icon=":material/arrow_forward:", width="stretch")
            if submitted and answer.strip():
                try:
                    with st.spinner("Processing…"):
                        nq = orch.answer_intake(answer.strip())
                    st.session_state.intake_question = nq
                    if nq is None:
                        st.session_state.spec = orch.compile_intake()
                        st.session_state.intake_done = True
                    else:
                        st.session_state.qa_count += 1
                    st.rerun()
                except Exception as e:
                    st.error(f"{e}")
            elif skip_rest:
                try:
                    with st.spinner("Compiling spec…"):
                        st.session_state.spec = orch.compile_intake()
                        st.session_state.intake_done = True
                    st.rerun()
                except Exception as e:
                    st.error(f"{e}")
    else:
        st.session_state.spec = orch.compile_intake()
        st.session_state.intake_done = True
        st.rerun()

# ── Step 3 — Requirements Review ─────────────────────────────────────────────
if (orch is not None and st.session_state.intake_done
        and not st.session_state.requirements_confirmed
        and _active_report is None):
    spec = st.session_state.spec
    with st.container(border=True):
        _section("STEP 3 — REQUIREMENTS REVIEW")
        st.caption("Verify the extracted specification before the full pipeline runs.")

        # Spec info grid
        st.markdown(
            f'<div class="spec-info-grid">'
            f'  <div class="spec-info-item"><div class="spec-info-label">Domain</div><div class="spec-info-value">{spec.domain}</div></div>'
            f'  <div class="spec-info-item"><div class="spec-info-label">Persona</div><div class="spec-info-value">{spec.persona_name} — {spec.persona_role}</div></div>'
            f'  <div class="spec-info-item"><div class="spec-info-label">Tone · Language</div><div class="spec-info-value">{spec.tone.value} · {spec.language}</div></div>'
            f'  <div class="spec-info-item"><div class="spec-info-label">Session Memory</div><div class="spec-info-value">{spec.session_memory}</div></div>'
            f'  <div class="spec-info-item"><div class="spec-info-label">Knowledge Sources</div><div class="spec-info-value">{", ".join(spec.knowledge_sources) or "None"}</div></div>'
            f'  <div class="spec-info-item"><div class="spec-info-label">Allowed Tools</div><div class="spec-info-value">{", ".join(spec.tool_allowlist) if spec.tool_allowlist else "None"}</div></div>'
            f'</div>',
            unsafe_allow_html=True,
        )

        # Refusal policy + success + out of scope
        r1, r2, r3 = st.columns(3)
        with r1:
            st.caption("**Refusal Policy**")
            st.markdown(f"<span style='color:#CCCCCC;font-size:0.85rem'>{spec.refusal_policy}</span>", unsafe_allow_html=True)
        with r2:
            st.caption("**Success Criteria**")
            for x in spec.success_criteria:
                st.markdown(f"<span style='font-size:0.82rem;color:#AAAAAA'>· {x}</span>", unsafe_allow_html=True)
        with r3:
            st.caption("**Out of Scope**")
            for x in spec.out_of_scope:
                st.markdown(f"<span style='font-size:0.82rem;color:#AAAAAA'>· {x}</span>", unsafe_allow_html=True)

        req = getattr(spec, "requirements", None)
        if req:
            st.markdown("---")
            st.markdown(
                f'<div class="spec-info-item" style="margin-bottom:1rem;">'
                f'  <div class="spec-info-label">Purpose</div>'
                f'  <div class="spec-info-value">{req.purpose} · <span style="color:#888">Audience:</span> {req.primary_audience}</div>'
                f'</div>',
                unsafe_allow_html=True,
            )
            ma, mr = st.columns(2)
            with ma:
                _section(f"MUST ANSWER ({len(req.must_answer)})")
                for t in req.must_answer:
                    st.markdown(
                        f'<div class="req-card must-answer">'
                        f'  <div class="req-card-dot green"></div>'
                        f'  <div>'
                        f'    <div class="req-card-topic">{t.topic}</div>'
                        f'    <div class="req-card-rationale">{t.rationale}</div>'
                        f'  </div>'
                        f'</div>',
                        unsafe_allow_html=True,
                    )
            with mr:
                _section(f"MUST REFUSE ({len(req.must_refuse)})")
                for t in req.must_refuse:
                    st.markdown(
                        f'<div class="req-card must-refuse">'
                        f'  <div class="req-card-dot red"></div>'
                        f'  <div>'
                        f'    <div class="req-card-topic">{t.topic}</div>'
                        f'    <div class="req-card-rationale">{t.rationale}</div>'
                        f'  </div>'
                        f'</div>',
                        unsafe_allow_html=True,
                    )
            st.write("")
            st.download_button(
                "requirements.json", req.model_dump_json(indent=2),
                f"requirements_{spec.session_id}.json", "application/json",
                icon=":material/download:",
            )

        st.write("")
        cg, cb = st.columns([1.5, 1])
        if cg.button("Confirm & Build Agent", icon=":material/check_circle:", type="primary", width="stretch"):
            st.session_state.requirements_confirmed = True; st.rerun()
        if cb.button("Start Over", icon=":material/arrow_back:", width="stretch"):
            _reset(); st.rerun()

# ── Step 4 — Generation Progress ─────────────────────────────────────────────
if (orch is not None and st.session_state.requirements_confirmed
        and _active_report is None):
    with st.container(border=True):
        _section("STEP 4 — GENERATION PROGRESS")
        p_bar  = st.progress(0.05, text="Starting pipeline…")
        s_box  = st.empty()
        log: list[str] = st.session_state.progress_log

        def _prog(msg: str) -> None:
            log.append(msg); lo = msg.lower()
            if   "ingesting"  in lo or "chunking"  in lo: p_bar.progress(0.15, text="Phase 1/6 · Ingesting documents…")
            elif "groundability" in lo or "coverage" in lo: p_bar.progress(0.28, text="Phase 1/6 · Checking coverage…")
            elif "generating agent" in lo:                 p_bar.progress(0.42, text="Phase 2/6 · Synthesizing agent…")
            elif "evaluation test" in lo:                  p_bar.progress(0.55, text="Phase 3/6 · Generating 20+ tests…")
            elif "initial evaluation" in lo:               p_bar.progress(0.70, text="Phase 4/6 · Scoring tests…")
            elif "critic-optimizer" in lo or "iteration" in lo: p_bar.progress(0.85, text="Phase 5/6 · Optimizing…")
            elif "quality report" in lo or "done" in lo:   p_bar.progress(1.0,  text="Phase 6/6 · Complete!")
            with s_box.container(): render_progress_log(log[-12:])

        try:
            report = orch.run_pipeline(progress_cb=_prog)
            st.session_state.build_report = report
            st.session_state.build_finished = True
            st.session_state.report = report
            st.session_state.artifact = orch.artifact
            st.session_state.spec = orch.spec
        except Exception as e:
            st.error(f"Pipeline failed: {e}"); st.stop()
        st.rerun()

# ── Completed State ───────────────────────────────────────────────────────────
if _active_report is not None:
    report = _active_report
    g = report.grade.value
    pr = report.final_pass_rate
    iters = report.iterations_run

    # Success banner
    st.markdown(
        f'<div class="build-success-banner">'
        f'  <div class="build-success-icon">'
        f'    <svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="#22C55E" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">'
        f'      <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/>'
        f'      <polyline points="22 4 12 14.01 9 11.01"/>'
        f'    </svg>'
        f'  </div>'
        f'  <div class="build-success-body">'
        f'    <div class="build-success-title">Agent Forged for <span class="accent-green">{report.domain}</span></div>'
        f'    <div class="build-success-meta">'
        f'      <span class="success-pill">Pass Rate {pr:.0%}</span>'
        f'      <span class="success-pill">{iters} Iteration{"s" if iters!=1 else ""}</span>'
        f'      <span class="success-pill">Pipeline Complete</span>'
        f'    </div>'
        f'  </div>'
        f'  <div class="build-success-grade">'
        f'    <div class="build-success-grade-val">{g}</div>'
        f'    <div class="build-success-grade-lbl">Grade</div>'
        f'  </div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    if st.session_state.progress_log:
        with st.expander("Generation Log", icon=":material/menu_book:"):
            render_progress_log(st.session_state.progress_log)

    b1, b2, b3 = st.columns(3)
    if b1.button("Quality Report", icon=":material/analytics:", type="primary", width="stretch"):
        st.switch_page("ui/pages/3_Quality_Report.py")
    if b2.button("Live Chat", icon=":material/chat:", width="stretch"):
        st.switch_page("ui/pages/2_Live_Chat.py")
    if b3.button("Build Another", icon=":material/add_circle:", width="stretch"):
        _reset(); st.rerun()
