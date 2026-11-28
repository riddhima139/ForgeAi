"""
Quality Report – beautiful metrics dashboard aesthetic.
"""
from __future__ import annotations
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

import streamlit as st
from ui.components.theme import render_session_selector

render_session_selector("report")
report = st.session_state.get("report")

if report is None:
    st.markdown(
        '<div class="report-banner" style="flex-direction:column;align-items:center;text-align:center;padding:3rem 2rem;">'
        '  <div class="forge-empty-icon" style="margin-bottom:1rem;">'
        '    <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
        '      <line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/><line x1="6" y1="20" x2="6" y2="14"/>'
        '    </svg>'
        '  </div>'
        '  <div class="report-banner-domain" style="font-size:1.2rem;">No report loaded</div>'
        '  <div class="wizard-banner-sub" style="margin-top:0.3rem;">Build an agent or select a session from the sidebar.</div>'
        '</div>',
        unsafe_allow_html=True,
    )
    st.write("")
    if st.button("Create New Agent", icon=":material/add_circle:", type="primary"):
        st.switch_page("ui/pages/1_Build_Agent.py")
    st.stop()

from ui.components.report_renderer import render_report
render_report(report)
