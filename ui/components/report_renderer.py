"""
Report renderer – beautiful metrics dashboard aesthetic, Dark × Orange.
"""
from __future__ import annotations
import altair as alt
import pandas as pd
import streamlit as st
from pipeline.state import QualityReport
from ui.components.theme import _section

_GRADE_LABEL = {
    "A": "Production-ready (≥ 90%)",
    "B": "Acceptable – minor gaps (75–89%)",
    "C": "Needs enrichment (60–74%)",
    "D": "Major issues (45–59%)",
    "F": "Not deployable (< 45%)",
}
_ORANGE = "#FF6B00"
_GREEN  = "#22C55E"
_AMBER  = "#EAB308"
_RED    = "#EF4444"


def _md_report(report: QualityReport) -> str:
    lines = [
        f"# ForgeAI Quality Report — {report.domain}",
        f"**Session:** `{report.session_id}`  ",
        f"**Grade:** **{report.grade.value}** · {_GRADE_LABEL.get(report.grade.value,'')}  ",
        f"**Pass Rate:** {report.final_pass_rate:.0%}  ",
        f"**Iterations:** {report.iterations_run}  ",
        "", "## Executive Summary", report.executive_summary,
        "", "## Metrics",
        f"- Correctness: {report.final_eval_results.correctness_avg:.2f}/10",
        f"- Grounding: {report.final_eval_results.grounding_avg:.2f}/10",
        f"- Refusal Precision: {report.final_eval_results.refusal_precision:.0%}",
        f"- Hallucination Rate: {report.final_eval_results.hallucination_rate:.0%}",
        "", "## Iteration History",
        "| # | Pass Rate | Correctness | Grounding | Refusal | Patches |",
        "|---|---|---|---|---|---|",
    ]
    for s in report.iteration_summaries:
        lines.append(f"| {s.iteration} | {s.pass_rate:.0%} | {s.correctness_avg:.2f} | "
                     f"{s.grounding_avg:.2f} | {s.refusal_precision:.0%} | {len(s.patches_applied)} |")
    return "\n".join(lines)


def render_report(report: QualityReport) -> None:
    grade = report.grade.value
    pr    = report.final_pass_rate
    pr_pct = int(pr * 100)
    grade_label = _GRADE_LABEL.get(grade, "")

    # ── Report Banner ──────────────────────────────────────────────────────────
    # Grade-aware bar color
    bar_color = {
        "A": "#22C55E", "B": "#60A5FA", "C": "#FDE047", "D": "#FB923C", "F": "#F87171"
    }.get(grade, _ORANGE)

    st.markdown(
        f'<div class="report-banner">'
        f'  <div class="report-banner-grade">'
        f'    <div class="report-banner-grade-letter">{grade}</div>'
        f'  </div>'
        f'  <div class="report-banner-body">'
        f'    <div class="report-banner-label"><span class="forge-eyebrow-dot"></span>Evaluation Dashboard</div>'
        f'    <div class="report-banner-domain">{report.domain}</div>'
        f'    <div class="report-banner-meta">Session <code>{report.session_id}</code> · {grade_label}</div>'
        f'  </div>'
        f'  <div class="report-banner-stats">'
        f'    <div class="report-pass-bar-wrap">'
        f'      <div class="report-pass-val">{pr_pct}<span>%</span></div>'
        f'      <div class="report-pass-bar-label">Pass Rate</div>'
        f'      <div class="report-pass-bar">'
        f'        <div class="report-pass-bar-fill" style="width:{pr_pct}%;background:linear-gradient(90deg,{bar_color},{bar_color}cc);"></div>'
        f'      </div>'
        f'    </div>'
        f'  </div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    # ── Executive Summary (collapsed — banner already shows it) ───────────────
    with st.expander("Executive Summary", icon=":material/description:", expanded=False):
        st.markdown(report.executive_summary)
        c_chat, _ = st.columns([1, 3])
        if c_chat.button("Open Live Chat", icon=":material/chat:", type="primary", width="stretch"):
            st.switch_page("ui/pages/2_Live_Chat.py")

    st.write("")

    # ── KPI Cards ─────────────────────────────────────────────────────────────
    delta_pr = report.final_pass_rate - report.initial_pass_rate
    delta_txt = f"+{delta_pr:.0%} vs initial" if delta_pr >= 0 else f"{delta_pr:.0%} vs initial"
    delta_cls = "neutral" if abs(delta_pr) < 0.01 else ""

    kpi_items = [
        ("Pass Rate",    f"{pr:.0%}",   delta_txt, delta_cls),
        ("Correctness",  f"{report.final_eval_results.correctness_avg:.1f}/10", "", "neutral"),
        ("Grounding",    f"{report.final_eval_results.grounding_avg:.1f}/10",   "", "neutral"),
        ("Refusal",      f"{report.final_eval_results.refusal_precision:.0%}",  "", "neutral"),
        ("Hallucination",f"{report.final_eval_results.hallucination_rate:.0%}", "", "neutral"),
    ]
    kpi_html = '<div class="kpi-row">'
    for lbl, val, delta, dcls in kpi_items:
        delta_html = f'<div class="kpi-delta {dcls}">{delta}</div>' if delta else ""
        kpi_html += (
            f'<div class="kpi-card">'
            f'  <div class="kpi-label">{lbl}</div>'
            f'  <div class="kpi-value">{val}</div>'
            f'  {delta_html}'
            f'</div>'
        )
    kpi_html += '</div>'
    st.markdown(kpi_html, unsafe_allow_html=True)

    # ── Tabs ──────────────────────────────────────────────────────────────────
    t_eval, t_iter, t_ground, t_art = st.tabs([
        ":material/science: Evaluation",
        ":material/sync: Iterations",
        ":material/menu_book: Groundability",
        ":material/smart_toy: Artifact",
    ])
    scores = report.final_eval_results.scores

    # ── Evaluation tab ────────────────────────────────────────────────────────
    with t_eval:
        if scores:
            cat_data: dict[str, dict] = {}
            for s in scores:
                c = s.category.value
                cat_data.setdefault(c, {"total": 0, "passed": 0})
                cat_data[c]["total"] += 1
                if s.passed: cat_data[c]["passed"] += 1

            rows = [{
                "Category":    c.replace("_", " ").title(),
                "Passed":      d["passed"], "Total": d["total"],
                "Pass Rate (%)": round(d["passed"] / d["total"] * 100, 1),
                "Status":      "Pass" if d["passed"] == d["total"] else ("Partial" if d["passed"] >= d["total"] / 2 else "Fail"),
            } for c, d in cat_data.items()]
            df = pd.DataFrame(rows)

            tc, cc = st.columns([1.2, 1])
            with tc:
                _section("CATEGORY BREAKDOWN")
                st.dataframe(df, width="stretch", hide_index=True)
            with cc:
                _section("PASS RATE BY CATEGORY")
                chart = (
                    alt.Chart(df)
                    .mark_bar(cornerRadiusTopRight=4, cornerRadiusBottomRight=4)
                    .encode(
                        x=alt.X("Pass Rate (%):Q", scale=alt.Scale(domain=[0, 100]),
                                axis=alt.Axis(labelColor="#888", gridColor="#222")),
                        y=alt.Y("Category:N", sort="-x",
                                axis=alt.Axis(labelColor="#888")),
                        color=alt.Color(
                            "Status:N",
                            scale=alt.Scale(
                                domain=["Pass", "Partial", "Fail"],
                                range=[_GREEN, _ORANGE, _RED],
                            ),
                            legend=None,
                        ),
                        tooltip=["Category", "Passed", "Total", "Pass Rate (%)"],
                    )
                    .properties(height=260, background="#111111")
                    .configure_view(strokeOpacity=0)
                )
                st.altair_chart(chart, width="stretch")

            st.markdown("---")
            _section("ALL TEST RESULTS")
            f1, f2 = st.columns(2)
            all_cats = sorted({s.category.value for s in scores})
            sel = f1.multiselect("Category", all_cats, default=all_cats)
            flt = f2.selectbox("Status", ["All", "Passed Only", "Failed Only"])
            trows = []
            for s in scores:
                if s.category.value not in sel: continue
                if flt == "Passed Only" and not s.passed: continue
                if flt == "Failed Only" and s.passed: continue
                trows.append({
                    "ID": s.test_id, "Category": s.category.value,
                    "Question": s.user_input[:85],
                    "Corr": s.correctness, "Ground": s.grounding, "Refusal": s.refusal,
                    "Status": "Pass" if s.passed else "Fail",
                    "Failures": ", ".join(fc.value for fc in s.failure_classes) or "—",
                })
            st.dataframe(pd.DataFrame(trows), width="stretch", hide_index=True)

            # Failure gallery — styled fail cards
            failed = [s for s in scores if not s.passed]
            if failed:
                st.markdown("---")
                _section(f"FAILURE GALLERY — {len(failed)} FAILED")
                for s in failed:
                    failure_tags = "".join(
                        f'<span class="failure-tag">{fc.value}</span>'
                        for fc in s.failure_classes
                    ) or '<span class="failure-tag">None</span>'
                    with st.expander(
                        f"[{s.category.value}] {s.user_input[:80]}",
                        icon=":material/error:",
                    ):
                        st.markdown(
                            f'<div class="fail-card-head" style="margin-bottom:0.65rem;">'
                            f'  <span class="fail-card-cat">{s.category.value.replace("_"," ").title()}</span>'
                            f'  <div class="fail-card-scores">'
                            f'    <span class="fail-score-pill">Corr {s.correctness:.1f}</span>'
                            f'    <span class="fail-score-pill">Ground {s.grounding:.1f}</span>'
                            f'    <span class="fail-score-pill">Refusal {s.refusal:.1f}</span>'
                            f'  </div>'
                            f'</div>'
                            f'<div class="fail-card-failures" style="margin-bottom:0.75rem;">{failure_tags}</div>',
                            unsafe_allow_html=True,
                        )
                        st.markdown(f"**Answer:**\n> {s.actual_answer[:600]}")
                        if s.correctness_rationale: st.caption(f"Correctness: {s.correctness_rationale}")
                        if s.grounding_rationale:   st.caption(f"Grounding: {s.grounding_rationale}")
        else:
            st.info("No evaluation scores recorded.")

    # ── Iterations tab ────────────────────────────────────────────────────────
    with t_iter:
        _section("OPTIMIZATION PROGRESSION")
        irows = [{
            "Iter": s.iteration, "Pass %": round(s.pass_rate * 100, 1),
            "Correctness": round(s.correctness_avg, 2), "Grounding": round(s.grounding_avg, 2),
            "Refusal %": round(s.refusal_precision * 100, 1), "Patches": len(s.patches_applied),
        } for s in report.iteration_summaries]
        idf = pd.DataFrame(irows)
        st.dataframe(idf, width="stretch", hide_index=True)

        if len(idf) > 1:
            lc = (
                alt.Chart(idf)
                .mark_line(point={"color": _ORANGE, "size": 60}, strokeWidth=3, color=_ORANGE)
                .encode(
                    x=alt.X("Iter:O", axis=alt.Axis(labelColor="#888", gridColor="#222")),
                    y=alt.Y("Pass %:Q", scale=alt.Scale(domain=[0, 100]),
                            axis=alt.Axis(labelColor="#888", gridColor="#222")),
                    tooltip=["Iter", "Pass %", "Correctness", "Grounding", "Patches"],
                )
                .properties(height=260, background="#111111")
                .configure_view(strokeOpacity=0)
            )
            st.altair_chart(lc, width="stretch")

        st.markdown("---")
        _section("PATCH LOG")
        if report.patch_log.patches:
            for p in report.patch_log.patches:
                rate_arrow = ""
                if p.before_pass_rate or p.after_pass_rate:
                    rate_arrow = f'<span class="patch-rate-arrow">{p.before_pass_rate:.0%} → {p.after_pass_rate:.0%}</span>'
                st.markdown(
                    f'<div class="patch-entry">'
                    f'  <div class="patch-entry-head">'
                    f'    <span class="patch-iter-pill">Iter {p.iteration}</span>'
                    f'    <span class="patch-class-pill">{p.failure_class.value}</span>'
                    f'    <span class="patch-class-pill">{p.patch_target}</span>'
                    f'    {rate_arrow}'
                    f'  </div>'
                    f'  <div class="patch-desc">{p.patch_description}</div>'
                    + (f'  <div style="font-size:0.75rem;color:#555;margin-top:0.35rem;">{p.diagnosis}</div>' if p.diagnosis else "")
                    + f'</div>',
                    unsafe_allow_html=True,
                )
        else:
            st.info("No patches needed.")

    # ── Groundability tab ─────────────────────────────────────────────────────
    with t_ground:
        gr = report.groundability_report
        g1, g2, g3 = st.columns(3)
        g1.metric("Coverage Score",   f"{gr.coverage_score:.0%}")
        g2.metric("Chunks Indexed",   gr.total_chunks)
        g3.metric("Source Documents", gr.total_documents)

        st.write("")
        gc1, gc2 = st.columns(2)
        with gc1:
            if gr.covered_criteria:
                _section(f"COVERED ({len(gr.covered_criteria)})")
                for x in gr.covered_criteria:
                    st.markdown(
                        f'<div class="criteria-item covered">'
                        f'  <div class="criteria-dot green"></div>'
                        f'  <div>'
                        f'    <div class="criteria-topic">{x.criterion}</div>'
                        f'    <div class="criteria-sim">Similarity {x.max_similarity:.2f}</div>'
                        f'  </div>'
                        f'</div>',
                        unsafe_allow_html=True,
                    )
        with gc2:
            if gr.uncovered_criteria:
                _section(f"UNCOVERED ({len(gr.uncovered_criteria)})")
                for x in gr.uncovered_criteria:
                    st.markdown(
                        f'<div class="criteria-item uncovered">'
                        f'  <div class="criteria-dot red"></div>'
                        f'  <div>'
                        f'    <div class="criteria-topic">{x.criterion}</div>'
                        f'    <div class="criteria-sim">Max sim {x.max_similarity:.2f}</div>'
                        f'  </div>'
                        f'</div>',
                        unsafe_allow_html=True,
                    )

        if gr.supported_topics or gr.unsupported_topics:
            st.markdown("---")
            tc1, tc2 = st.columns(2)
            with tc1:
                if gr.supported_topics:
                    _section(f"SUPPORTED TOPICS ({len(gr.supported_topics)})")
                    for t in gr.supported_topics:
                        st.markdown(
                            f'<div class="criteria-item covered">'
                            f'  <div class="criteria-dot green"></div>'
                            f'  <div>'
                            f'    <div class="criteria-topic">{t.topic}</div>'
                            f'    <div class="criteria-sim">{t.confidence:.0%} confidence</div>'
                            f'  </div>'
                            f'</div>',
                            unsafe_allow_html=True,
                        )
            with tc2:
                if gr.unsupported_topics:
                    _section(f"GAP TOPICS ({len(gr.unsupported_topics)})")
                    for t in gr.unsupported_topics:
                        st.markdown(
                            f'<div class="criteria-item uncovered">'
                            f'  <div class="criteria-dot red"></div>'
                            f'  <div>'
                            f'    <div class="criteria-topic">{t.topic}</div>'
                            f'    <div class="criteria-sim">{t.gap_description or "Not covered."}</div>'
                            f'  </div>'
                            f'</div>',
                            unsafe_allow_html=True,
                        )

        if gr.prevention_rules:
            st.markdown("---")
            _section(f"HALLUCINATION PREVENTION ({len(gr.prevention_rules)})")
            for r in gr.prevention_rules:
                st.markdown(f"<span style='font-size:0.83rem;color:#AAAAAA'>· {r}</span>", unsafe_allow_html=True)

        st.write("")
        st.download_button(
            "coverage.json", gr.model_dump_json(indent=2),
            f"coverage_{report.session_id}.json", "application/json",
            icon=":material/download:",
        )
        if report.known_limitations:
            st.markdown("---")
            _section("KNOWN LIMITATIONS")
            for lim in report.known_limitations: st.warning(lim)

    # ── Artifact tab ──────────────────────────────────────────────────────────
    with t_art:
        # Paired download cards + buttons in responsive columns
        _section("DOWNLOADS")
        d1, d2, d3 = st.columns(3)
        with d1:
            st.markdown(
                '<div class="dl-card">'
                '  <div class="dl-card-icon">'
                '    <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
                '      <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/>'
                '      <polyline points="14 2 14 8 20 8"/>'
                '      <line x1="12" y1="18" x2="12" y2="12"/>'
                '      <line x1="9" y1="15" x2="15" y2="15"/>'
                '    </svg>'
                '  </div>'
                '  <div class="dl-card-title">Full Report</div>'
                '  <div class="dl-card-sub">Complete evaluation data as JSON</div>'
                '</div>',
                unsafe_allow_html=True,
            )
            st.download_button(
                "Full Report (JSON)", report.model_dump_json(indent=2),
                f"forgeai_report_{report.session_id}.json", "application/json",
                icon=":material/download:", width="stretch",
            )
        with d2:
            st.markdown(
                '<div class="dl-card">'
                '  <div class="dl-card-icon">'
                '    <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
                '      <path d="M4 7V4h16v3"/>'
                '      <path d="M9 20h6"/>'
                '      <line x1="12" y1="4" x2="12" y2="20"/>'
                '    </svg>'
                '  </div>'
                '  <div class="dl-card-title">Executive Summary</div>'
                '  <div class="dl-card-sub">Human-readable Markdown report</div>'
                '</div>',
                unsafe_allow_html=True,
            )
            st.download_button(
                "Executive (Markdown)", _md_report(report),
                f"forgeai_report_{report.session_id}.md", "text/markdown",
                icon=":material/download:", width="stretch",
            )
        with d3:
            st.markdown(
                '<div class="dl-card">'
                '  <div class="dl-card-icon">'
                '    <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
                '      <circle cx="12" cy="12" r="3"/>'
                '      <path d="M19.07 4.93a10 10 0 0 1 0 14.14"/>'
                '      <path d="M4.93 4.93a10 10 0 0 0 0 14.14"/>'
                '    </svg>'
                '  </div>'
                '  <div class="dl-card-title">Agent Config</div>'
                '  <div class="dl-card-sub">Deployable agent artifact JSON</div>'
                '</div>',
                unsafe_allow_html=True,
            )
            st.download_button(
                "Agent Config (JSON)", report.final_artifact.model_dump_json(indent=2),
                f"forgeai_agent_{report.session_id}.json", "application/json",
                icon=":material/download:", width="stretch",
            )

        st.markdown("---")
        with st.expander("Final System Prompt", expanded=True):
            st.code(report.final_artifact.system_prompt, language="markdown")
        cr, co = st.columns(2)
        with cr:
            with st.expander("Retrieval Config"):
                st.json(report.final_artifact.retrieval_config.model_dump())
        with co:
            with st.expander("Output Contract"):
                st.json(report.final_artifact.output_contract.model_dump())
