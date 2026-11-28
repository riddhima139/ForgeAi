"""
ForgeAI – Streamlit entry point and multipage router.
Run with:  streamlit run app.py
"""
import os
import sys

# Ensure the forgeai package root is in sys.path regardless of CWD
sys.path.insert(0, os.path.dirname(__file__))

import streamlit as st
from ui.components.theme import inject_saas_css, render_sidebar_brand

_ICON_PATH = os.path.join(os.path.dirname(__file__), "ui", "assets", "forgeai_icon.png")

st.set_page_config(
    page_title="ForgeAI – The Agent That Builds Agents",
    page_icon=_ICON_PATH if os.path.exists(_ICON_PATH) else "🔨",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_saas_css()
render_sidebar_brand()

home_page = st.Page("ui/pages/0_Home.py", title="Home Dashboard", icon=":material/dashboard:", default=True)
build_page = st.Page("ui/pages/1_Build_Agent.py", title="Create New Agent", icon=":material/add_circle:")
chat_page = st.Page("ui/pages/2_Live_Chat.py", title="Live Chat", icon=":material/chat:")
report_page = st.Page("ui/pages/3_Quality_Report.py", title="Quality Report", icon=":material/analytics:")

pg = st.navigation([home_page, build_page, chat_page, report_page])
pg.run()
