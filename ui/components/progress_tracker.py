"""
Progress tracker – Dark × Orange design.
"""
from __future__ import annotations
from typing import List
import streamlit as st


def render_progress_log(messages: List[str]) -> None:
    if not messages:
        return
    parts = []
    for msg in messages:
        if msg.startswith("✅") or msg.startswith("🎉"):
            cls = "success"
        elif msg.startswith("⚠️") or "WARNING" in msg.upper():
            cls = "warning"
        elif msg.startswith("❌"):
            cls = "error"
        else:
            cls = "info"
        safe = msg.replace("&","&amp;").replace("<","&lt;").replace(">","&gt;")
        parts.append(f'<div class="log-entry {cls}">{safe}</div>')
    st.markdown("\n".join(parts), unsafe_allow_html=True)


def make_progress_callback(log_list: List[str], placeholder=None):
    def cb(msg: str) -> None:
        log_list.append(msg)
        if placeholder is not None:
            with placeholder.container():
                render_progress_log(log_list[-15:])
    return cb
