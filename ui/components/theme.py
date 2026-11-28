"""
ForgeAI – Dark × Orange design system.
Dramatic, immersive, agency-grade aesthetic.
"""
from __future__ import annotations
import json
from pathlib import Path
from typing import Any, Dict, List, Optional
import streamlit as st
import storage.sqlite_store as db
from pipeline.state import AgentArtifact, QualityReport

_ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"
_LOGO_PATH = _ASSETS_DIR / "forgeai_logo.png"
_ICON_PATH = _ASSETS_DIR / "forgeai_icon.png"


_CSS = """
<style>
/* ═══════════════════════════════════════════════════════════════
   ROOT TOKENS (non-blocking system font stack — 0ms render)
═══════════════════════════════════════════════════════════════ */
:root {
  --bg:        #070707;
  --surface:   #111111;
  --surface2:  #181818;
  --border:    #222222;
  --border-hi: #333333;
  --orange:    #FF6B00;
  --orange-hi: #FF8C38;
  --orange-lo: rgba(255,107,0,0.12);
  --orange-glow: rgba(255,107,0,0.25);
  --white:     #F5F5F5;
  --muted:     #888888;
  --muted2:    #555555;
  --success:   #22C55E;
  --warning:   #EAB308;
  --danger:    #EF4444;
  --radius:    12px;
  --radius-sm: 8px;
}

/* ═══════════════════════════════════════════════════════════════
   GLOBAL BASE
═══════════════════════════════════════════════════════════════ */
html, body, .stApp {
  font-family: 'Inter', 'Segoe UI', system-ui, -apple-system, BlinkMacSystemFont, sans-serif;
  background-color: var(--bg) !important;
  color: var(--white) !important;
}

/* Preserve Streamlit Material icon fonts everywhere */
[data-testid="stIconMaterial"],
[data-testid="stExpanderToggleIcon"],
span[translate="no"],
.material-symbols-rounded,
.material-icons {
  font-family: 'Material Symbols Rounded', 'Material Symbols Outlined', 'Material Icons' !important;
  font-feature-settings: 'liga' !important;
  -webkit-font-smoothing: antialiased;
}

/* Top Streamlit header — transparent & unobtrusive so it never clips hero cards */
header[data-testid="stHeader"] {
  background: transparent !important;
  height: 2.75rem !important;
  pointer-events: none !important;
}
header[data-testid="stHeader"] button,
header[data-testid="stHeader"] [data-testid="stToolbar"] {
  pointer-events: auto !important;
}
[data-testid="stAppDeployButton"],
.stAppDeployButton,
[data-testid="stDecoration"] {
  display: none !important;
}

/* Main content area */
.block-container {
  padding: 2.75rem 2.5rem 4.5rem !important;
  max-width: 1300px !important;
  background: var(--bg) !important;
}

/* Scrollbar */
::-webkit-scrollbar { width: 6px; height: 6px; }
::-webkit-scrollbar-track { background: var(--surface); }
::-webkit-scrollbar-thumb { background: var(--border-hi); border-radius: 99px; }
::-webkit-scrollbar-thumb:hover { background: var(--orange); }

/* ═══════════════════════════════════════════════════════════════
   TYPOGRAPHY
═══════════════════════════════════════════════════════════════ */
h1, h2, h3, h4 {
  color: var(--white) !important;
  letter-spacing: -0.03em !important;
  font-weight: 800 !important;
}
h1 { font-size: 2.4rem !important; line-height: 1.1 !important; }
h2 { font-size: 1.6rem !important; }
h3 { font-size: 1.15rem !important; }
p, li { color: #AAAAAA !important; }
.stCaption, [data-testid="stCaptionContainer"] {
  color: var(--muted) !important;
  font-size: 0.82rem !important;
}
code {
  background: var(--surface2) !important;
  color: var(--orange-hi) !important;
  border-radius: 4px !important;
  border: 1px solid var(--border) !important;
  padding: 1px 6px !important;
}
pre {
  background: var(--surface) !important;
  border: 1px solid var(--border) !important;
  border-radius: var(--radius) !important;
}
pre code { background: transparent !important; color: #CCCCCC !important; border: none !important; }

/* ═══════════════════════════════════════════════════════════════
   SIDEBAR  —  sleek contrast panel
═══════════════════════════════════════════════════════════════ */
[data-testid="stSidebar"] {
  background: linear-gradient(180deg, #000000 0%, #0D0D0D 28%, #0A0A0A 100%) !important;
  border-right: 1px solid #242424 !important;
}
[data-testid="stSidebar"] hr {
  border: none !important;
  height: 1px !important;
  background: #222222 !important;
  margin: 0.75rem 0 !important;
}

/* Top sidebar header & ForgeAI logo alignment */
[data-testid="stSidebarHeader"] {
  background: #000000 !important;
  border-bottom: 1px solid #1E1E1E !important;
  padding: 0.85rem 0.75rem 0.75rem 0.85rem !important;
  margin-bottom: 0.35rem !important;
  height: auto !important;
  min-height: 72px !important;
  display: flex !important;
  align-items: center !important;
  justify-content: space-between !important;
  gap: 0.4rem !important;
}
[data-testid="stSidebarHeader"] a,
[data-testid="stLogoLink"] {
  display: flex !important;
  align-items: center !important;
  flex: 1 1 auto !important;
  min-width: 0 !important;
}
[data-testid="stSidebarHeader"] img,
[data-testid="stLogo"] {
  height: auto !important;
  max-height: 54px !important;
  width: 100% !important;
  max-width: 196px !important;
  object-fit: contain !important;
  object-position: left center !important;
  display: block !important;
  margin: 0 !important;
}

/* Collapse / expand button icon fix & hover */
[data-testid="stSidebarCollapseButton"] button,
[data-testid="stExpandSidebarButton"] button,
[data-testid="collapsedControl"] button {
  color: #888888 !important;
  border-radius: 8px !important;
  flex-shrink: 0 !important;
  transition: color 0.15s, background 0.15s !important;
}
[data-testid="stSidebarCollapseButton"] button:hover,
[data-testid="stExpandSidebarButton"] button:hover,
[data-testid="collapsedControl"] button:hover {
  color: var(--orange) !important;
  background: rgba(255,107,0,0.10) !important;
}

/* ── Streamlit native page navigation ── */
[data-testid="stSidebarNav"] {
  padding: 0.5rem 0.65rem 0.25rem !important;
}
[data-testid="stSidebarNavItems"] li a {
  border-radius: 9px !important;
  padding: 0.58rem 0.85rem !important;
  margin-bottom: 3px !important;
  font-size: 0.86rem !important;
  font-weight: 500 !important;
  color: #9A9A9A !important;
  border-left: 3px solid transparent !important;
  transition: all 0.16s ease !important;
}
[data-testid="stSidebarNavItems"] li a [data-testid="stIconMaterial"] {
  color: #777777 !important;
  font-size: 1.15rem !important;
  transition: color 0.16s ease !important;
}
[data-testid="stSidebarNavItems"] li a:hover {
  background: rgba(255,107,0,0.08) !important;
  color: #FFFFFF !important;
  border-left-color: rgba(255,107,0,0.55) !important;
  transform: translateX(2px);
}
[data-testid="stSidebarNavItems"] li a:hover [data-testid="stIconMaterial"] {
  color: var(--orange-hi) !important;
}
[data-testid="stSidebarNavItems"] li a[aria-current="page"] {
  background: linear-gradient(90deg, rgba(255,107,0,0.16) 0%, rgba(255,107,0,0.04) 100%) !important;
  color: #FFFFFF !important;
  font-weight: 700 !important;
  border-left-color: var(--orange) !important;
  box-shadow: inset 0 0 0 1px rgba(255,107,0,0.18) !important;
}
[data-testid="stSidebarNavItems"] li a[aria-current="page"] [data-testid="stIconMaterial"] {
  color: var(--orange) !important;
}
[data-testid="stSidebarNavSeparator"] {
  border-color: #222222 !important;
  margin: 0.5rem 1rem !important;
}

/* ── Brand block ── */
.forge-brand {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  padding: 0.65rem 0.75rem;
  background: #171717;
  border: 1px solid #262626;
  border-radius: 10px;
  margin-bottom: 0.65rem;
}
.forge-brand-icon {
  width: 34px;
  height: 34px;
  background: linear-gradient(135deg, #FF6B00, #FF8C38);
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 1.05rem;
  box-shadow: 0 0 14px rgba(255,107,0,0.32);
  flex-shrink: 0;
}
.forge-brand-name {
  font-size: 1rem;
  font-weight: 800;
  letter-spacing: -0.02em;
  color: #FFFFFF !important;
  line-height: 1.15;
}
.forge-brand-sub {
  font-size: 0.7rem;
  color: #808080 !important;
  margin-top: 1px;
}

/* ── Compact workspace summary pill ── */
.sb-stats-card {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0.5rem;
  margin-bottom: 0.5rem;
}
.sb-stat-box {
  background: #151515;
  border: 1px solid #242424;
  border-radius: 8px;
  padding: 0.55rem 0.7rem;
  transition: border-color 0.15s ease;
}
.sb-stat-box:hover {
  border-color: rgba(255,107,0,0.4);
}
.sb-stat-label {
  font-size: 0.66rem;
  color: #777777 !important;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.06em;
}
.sb-stat-value {
  font-size: 1.05rem;
  color: #F5F5F5 !important;
  font-weight: 800;
  margin-top: 2px;
}
.sb-stat-value.orange {
  color: var(--orange) !important;
}

/* ── Sidebar section header & active session card ── */
.sb-section-hdr {
  display: flex;
  align-items: center;
  gap: 0.45rem;
  font-size: 0.68rem;
  font-weight: 800;
  letter-spacing: 0.10em;
  text-transform: uppercase;
  color: #888888 !important;
  margin: 0.9rem 0 0.5rem;
  padding-top: 0.75rem;
  border-top: 1px solid #1E1E1E;
}
.sb-section-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--orange);
  box-shadow: 0 0 8px rgba(255, 107, 0, 0.75);
  flex-shrink: 0;
}
.sb-active-card {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
  padding: 0.5rem 0.7rem;
  margin: -0.25rem 0 0.65rem;
  background: linear-gradient(135deg, rgba(255, 107, 0, 0.08) 0%, #121212 100%);
  border: 1px solid rgba(255, 107, 0, 0.22);
  border-radius: 9px;
  font-size: 0.74rem;
}
.sb-active-left {
  display: flex;
  align-items: center;
  gap: 0.4rem;
  min-width: 0;
}
.sb-active-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--success);
  box-shadow: 0 0 8px rgba(34, 197, 94, 0.6);
  flex-shrink: 0;
}
.sb-active-dot.pending {
  background: var(--warning);
  box-shadow: 0 0 8px rgba(234, 179, 8, 0.5);
}
.sb-active-id {
  color: #D4D4D4 !important;
  font-weight: 600;
  font-family: 'JetBrains Mono', 'Fira Code', monospace;
  font-size: 0.72rem;
}
.sb-active-status {
  color: #777777 !important;
  font-size: 0.7rem;
  text-transform: capitalize;
}
.sb-active-right {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  flex-shrink: 0;
}
.sb-mini-grade {
  padding: 0.1rem 0.45rem;
  border-radius: 999px;
  font-size: 0.68rem;
  font-weight: 800;
  background: rgba(255, 107, 0, 0.14);
  border: 1px solid rgba(255, 107, 0, 0.32);
  color: var(--orange-hi) !important;
}
.sb-mini-rate {
  font-size: 0.7rem;
  font-weight: 700;
  color: #E5E5E5 !important;
}

/* ── Sidebar selectbox (session picker) ── */
[data-testid="stSidebar"] .stSelectbox div[data-baseweb="select"] {
  background: #141414 !important;
  border: 1px solid #282828 !important;
  border-radius: 9px !important;
  color: #F0F0F0 !important;
  font-size: 0.82rem !important;
  transition: border-color 0.18s ease, box-shadow 0.18s ease !important;
}
[data-testid="stSidebar"] .stSelectbox div[data-baseweb="select"]:hover {
  border-color: rgba(255, 107, 0, 0.45) !important;
}
[data-testid="stSidebar"] .stSelectbox div[data-baseweb="select"]:focus-within {
  border-color: var(--orange) !important;
  box-shadow: 0 0 0 2px rgba(255,107,0,0.16) !important;
}
[data-testid="stSidebar"] .stSelectbox label {
  font-size: 0.66rem !important;
  font-weight: 700 !important;
  letter-spacing: 0.08em !important;
  text-transform: uppercase !important;
  color: #777777 !important;
}

/* ── Sidebar buttons ── */
[data-testid="stSidebar"] .stButton > button {
  background: #171717 !important;
  border: 1px solid #2A2A2A !important;
  color: #D4D4D4 !important;
  border-radius: 9px !important;
  font-size: 0.82rem !important;
  font-weight: 600 !important;
  transition: all 0.15s ease !important;
}
[data-testid="stSidebar"] .stButton > button:hover {
  border-color: var(--orange) !important;
  color: var(--orange) !important;
  background: rgba(255,107,0,0.08) !important;
}

/* ── Sidebar expander ── */
[data-testid="stSidebar"] .stExpander,
[data-testid="stSidebar"] [data-testid="stExpander"] {
  background: #121212 !important;
  border: 1px solid #242424 !important;
  border-radius: 9px !important;
  transition: border-color 0.18s ease, background 0.18s ease !important;
}
[data-testid="stSidebar"] .stExpander:hover,
[data-testid="stSidebar"] [data-testid="stExpander"]:hover {
  border-color: rgba(255, 107, 0, 0.42) !important;
}
[data-testid="stSidebar"] .stExpander summary,
[data-testid="stSidebar"] [data-testid="stExpander"] summary {
  font-size: 0.8rem !important;
  font-weight: 600 !important;
  color: #CCCCCC !important;
  padding: 0.55rem 0.75rem !important;
}
[data-testid="stSidebar"] .stExpander summary [data-testid="stIconMaterial"],
[data-testid="stSidebar"] [data-testid="stExpander"] summary [data-testid="stIconMaterial"] {
  color: var(--orange) !important;
  font-size: 1.05rem !important;
}
[data-testid="stSidebar"] .stExpander summary:hover,
[data-testid="stSidebar"] [data-testid="stExpander"] summary:hover {
  color: #FFFFFF !important;
}

/* ═══════════════════════════════════════════════════════════════
   KEYFRAMES & MOTION SYSTEM
═══════════════════════════════════════════════════════════════ */
@keyframes forgeFadeUp {
  0%   { opacity: 0; transform: translateY(14px); }
  100% { opacity: 1; transform: translateY(0); }
}
@keyframes forgeFadeIn {
  0%   { opacity: 0; }
  100% { opacity: 1; }
}
@keyframes forgeGlowBreathe {
  0%, 100% { opacity: 0.78; transform: translate(0, 0) scale(1); }
  50%      { opacity: 1;    transform: translate(-10px, 6px) scale(1.06); }
}
@keyframes forgeDotPulse {
  0%, 100% { box-shadow: 0 0 0 0 rgba(34, 197, 94, 0.55); }
  70%      { box-shadow: 0 0 0 6px rgba(34, 197, 94, 0); }
}
@keyframes forgeStepPulse {
  0%, 100% { box-shadow: 0 -2px 12px rgba(255, 107, 0, 0.35); }
  50%      { box-shadow: 0 -2px 20px rgba(255, 107, 0, 0.70); }
}
@keyframes forgeTabUnderline {
  0%   { transform: scaleX(0.35); opacity: 0.4; }
  100% { transform: scaleX(1);    opacity: 1; }
}

@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after {
    animation-duration: 0.01ms !important;
    animation-iteration-count: 1 !important;
    transition-duration: 0.01ms !important;
  }
}

/* ═══════════════════════════════════════════════════════════════
   BUTTONS
═══════════════════════════════════════════════════════════════ */
/* Primary */
.stButton > button[kind="primary"],
div[data-testid="stFormSubmitButton"] > button[kind="primary"] {
  position: relative !important;
  overflow: hidden !important;
  background: linear-gradient(135deg, #FF6B00 0%, #FF8124 100%) !important;
  border: none !important;
  color: #FFFFFF !important;
  font-weight: 700 !important;
  font-size: 0.875rem !important;
  border-radius: var(--radius-sm) !important;
  padding: 0.65rem 1.4rem !important;
  box-shadow: 0 4px 24px rgba(255,107,0,0.35) !important;
  transition: transform 0.22s cubic-bezier(0.22, 1, 0.36, 1), box-shadow 0.22s ease, background 0.22s ease !important;
  letter-spacing: 0.01em !important;
}
.stButton > button[kind="primary"]::after,
div[data-testid="stFormSubmitButton"] > button[kind="primary"]::after {
  content: '';
  position: absolute;
  top: 0; left: -120%;
  width: 70%; height: 100%;
  background: linear-gradient(110deg, transparent 0%, rgba(255,255,255,0.28) 50%, transparent 100%);
  transform: skewX(-18deg);
  transition: left 0.55s cubic-bezier(0.22, 1, 0.36, 1);
  pointer-events: none;
}
.stButton > button[kind="primary"]:hover::after,
div[data-testid="stFormSubmitButton"] > button[kind="primary"]:hover::after {
  left: 145%;
}
.stButton > button[kind="primary"] *,
div[data-testid="stFormSubmitButton"] > button[kind="primary"] * {
  color: #FFFFFF !important;
}
.stButton > button[kind="primary"]:hover,
div[data-testid="stFormSubmitButton"] > button[kind="primary"]:hover {
  background: linear-gradient(135deg, #FF7A1A 0%, #FF9442 100%) !important;
  box-shadow: 0 8px 34px rgba(255,107,0,0.55) !important;
  transform: translateY(-2px) !important;
}
.stButton > button[kind="primary"]:active,
div[data-testid="stFormSubmitButton"] > button[kind="primary"]:active {
  transform: translateY(0) scale(0.98) !important;
}
/* Secondary */
.stButton > button[kind="secondary"],
div[data-testid="stFormSubmitButton"] > button[kind="secondary"],
.stButton > button:not([kind]) {
  background: var(--surface2) !important;
  border: 1px solid var(--border-hi) !important;
  color: var(--white) !important;
  font-weight: 600 !important;
  font-size: 0.875rem !important;
  border-radius: var(--radius-sm) !important;
  padding: 0.6rem 1.4rem !important;
  transition: all 0.22s cubic-bezier(0.22, 1, 0.36, 1) !important;
}
.stButton > button[kind="secondary"] *,
.stButton > button:not([kind]) * {
  color: var(--white) !important;
}
.stButton > button[kind="secondary"]:hover,
.stButton > button:not([kind]):hover {
  border-color: var(--orange) !important;
  color: var(--orange) !important;
  background: var(--orange-lo) !important;
  box-shadow: 0 0 22px rgba(255,107,0,0.18) !important;
  transform: translateY(-1px) !important;
}
.stButton > button[kind="secondary"]:active,
.stButton > button:not([kind]):active {
  transform: scale(0.98) !important;
}
.stButton > button[kind="secondary"]:hover *,
.stButton > button:not([kind]):hover * {
  color: var(--orange) !important;
}

/* ═══════════════════════════════════════════════════════════════
   INPUTS
═══════════════════════════════════════════════════════════════ */
.stTextInput input,
.stTextArea textarea {
  background: var(--surface) !important;
  border: 1px solid var(--border-hi) !important;
  border-radius: var(--radius-sm) !important;
  color: var(--white) !important;
  font-size: 0.9rem !important;
  transition: border-color 0.2s, box-shadow 0.2s !important;
}
.stTextInput input:focus,
.stTextArea textarea:focus {
  border-color: var(--orange) !important;
  box-shadow: 0 0 0 3px rgba(255,107,0,0.15), 0 0 20px rgba(255,107,0,0.1) !important;
  outline: none !important;
}
.stTextInput input::placeholder,
.stTextArea textarea::placeholder { color: var(--muted2) !important; }
.stTextInput label, .stTextArea label,
.stSelectbox label, .stMultiSelect label,
.stFileUploader label {
  color: #999 !important;
  font-size: 0.82rem !important;
  font-weight: 600 !important;
  text-transform: uppercase !important;
  letter-spacing: 0.06em !important;
  margin-bottom: 6px !important;
}
.stSelectbox div[data-baseweb="select"],
.stMultiSelect div[data-baseweb="select"] {
  background: var(--surface) !important;
  border: 1px solid var(--border-hi) !important;
  border-radius: var(--radius-sm) !important;
  color: var(--white) !important;
}
.stSelectbox div[data-baseweb="select"]:focus-within {
  border-color: var(--orange) !important;
  box-shadow: 0 0 0 3px rgba(255,107,0,0.15) !important;
}
/* Dropdown options */
ul[data-baseweb="menu"],
[role="listbox"] {
  background: var(--surface2) !important;
  border: 1px solid var(--border-hi) !important;
  border-radius: var(--radius-sm) !important;
}
[role="option"]:hover { background: var(--orange-lo) !important; }
[aria-selected="true"] { background: var(--orange-lo) !important; color: var(--orange) !important; }

/* Chat input */
[data-testid="stChatInput"] textarea {
  background: var(--surface) !important;
  border: 1px solid var(--border-hi) !important;
  border-radius: 10px !important;
  color: var(--white) !important;
}
[data-testid="stChatInput"] textarea:focus {
  border-color: var(--orange) !important;
  box-shadow: 0 0 0 3px rgba(255,107,0,0.15) !important;
}

/* ═══════════════════════════════════════════════════════════════
   CONTAINERS / CARDS
═══════════════════════════════════════════════════════════════ */
[data-testid="stVerticalBlockBorderWrapper"] {
  background: var(--surface) !important;
  border: 1px solid var(--border-hi) !important;
  border-radius: var(--radius) !important;
  transition: transform 0.24s cubic-bezier(0.22, 1, 0.36, 1), border-color 0.24s ease, box-shadow 0.24s ease !important;
  animation: forgeFadeUp 0.42s cubic-bezier(0.22, 1, 0.36, 1) both;
}
[data-testid="stVerticalBlockBorderWrapper"]:hover {
  border-color: rgba(255, 107, 0, 0.42) !important;
  box-shadow: 0 8px 32px rgba(0, 0, 0, 0.45), 0 0 28px rgba(255, 107, 0, 0.10) !important;
  transform: translateY(-2px);
}

/* forge-card */
.forge-card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 1.5rem;
  position: relative;
  overflow: hidden;
  transition: border-color 0.25s ease, box-shadow 0.25s ease, transform 0.25s cubic-bezier(0.22, 1, 0.36, 1);
  animation: forgeFadeUp 0.48s cubic-bezier(0.22, 1, 0.36, 1) both;
}
[data-testid="stColumn"]:nth-child(1) .forge-card { animation-delay: 0.02s; }
[data-testid="stColumn"]:nth-child(2) .forge-card { animation-delay: 0.05s; }
[data-testid="stColumn"]:nth-child(3) .forge-card { animation-delay: 0.08s; }
[data-testid="stColumn"]:nth-child(4) .forge-card { animation-delay: 0.11s; }
.forge-card::before {
  content: '';
  position: absolute;
  top: 0; left: 0; right: 0;
  height: 2px;
  background: linear-gradient(90deg, var(--orange), var(--orange-hi), transparent);
  transform: scaleX(0);
  transform-origin: left;
  transition: transform 0.32s cubic-bezier(0.22, 1, 0.36, 1);
}
.forge-card::after {
  content: '';
  position: absolute;
  inset: 0;
  background: radial-gradient(ellipse at top left, rgba(255,107,0,0.09) 0%, transparent 65%);
  pointer-events: none;
  opacity: 0;
  transition: opacity 0.25s ease;
}
.forge-card:hover {
  border-color: rgba(255,107,0,0.52);
  box-shadow: 0 10px 36px rgba(0,0,0,0.45), 0 0 36px rgba(255,107,0,0.12), inset 0 0 36px rgba(255,107,0,0.03);
  transform: translateY(-4px);
}
.forge-card:hover::before { transform: scaleX(1); }
.forge-card:hover::after { opacity: 1; }

.forge-card-step {
  display: inline-flex; align-items: center; justify-content: center;
  width: 28px; height: 28px;
  border-radius: 50%;
  background: var(--orange);
  color: #fff;
  font-size: 0.72rem;
  font-weight: 800;
  margin-bottom: 0.9rem;
  box-shadow: 0 0 14px var(--orange-glow);
  transition: transform 0.24s cubic-bezier(0.22, 1, 0.36, 1), box-shadow 0.24s ease;
}
.forge-card:hover .forge-card-step {
  transform: scale(1.1);
  box-shadow: 0 0 22px rgba(255, 107, 0, 0.65);
}
.forge-card-title {
  font-size: 0.95rem;
  font-weight: 700;
  color: var(--white);
  margin-bottom: 0.5rem;
  transition: color 0.2s ease;
}
.forge-card:hover .forge-card-title {
  color: #FFFFFF;
}
.forge-card-sub {
  font-size: 0.83rem;
  color: var(--muted);
  line-height: 1.6;
}
.forge-card-icon {
  font-size: 1.8rem;
  margin-bottom: 0.65rem;
  display: block;
}

/* ═══════════════════════════════════════════════════════════════
   HERO SECTION  —  deep obsidian-to-ember flagship banner
═══════════════════════════════════════════════════════════════ */
@keyframes forgeHeroDarkGlow {
  0%, 100% {
    box-shadow:
      0 0 18px rgba(255, 92, 0, 0.10),
      0 22px 58px rgba(0, 0, 0, 0.82),
      inset 0 1px 0 rgba(255, 128, 48, 0.12);
    border-color: rgba(255, 107, 0, 0.18);
  }
  50% {
    box-shadow:
      0 0 38px rgba(255, 92, 0, 0.22),
      0 24px 64px rgba(0, 0, 0, 0.88),
      inset 0 1px 0 rgba(255, 148, 68, 0.24);
    border-color: rgba(255, 107, 0, 0.34);
  }
}
@keyframes forgeHeroShimmer {
  0%   { background-position: -150% center; opacity: 0.55; }
  50%  { opacity: 0.95; }
  100% { background-position: 250% center; opacity: 0.55; }
}
@keyframes forgeHeroEmberDrift {
  0%, 100% {
    opacity: 0.65;
    transform: translate(0, 0) scale(1);
  }
  50% {
    opacity: 1;
    transform: translate(-18px, 10px) scale(1.10);
  }
}
@keyframes forgeEyebrowPulse {
  0%, 100% { box-shadow: 0 0 6px rgba(255, 107, 0, 0.7); opacity: 0.85; }
  50%      { box-shadow: 0 0 14px rgba(255, 130, 38, 1);  opacity: 1; }
}
@keyframes forgeHeroAccentFlow {
  0%   { background-position: 0% 50%; }
  50%  { background-position: 100% 50%; }
  100% { background-position: 0% 50%; }
}
@keyframes forgeOrbitCW {
  from { transform: rotate(0deg); }
  to   { transform: rotate(360deg); }
}
@keyframes forgeOrbitCCW {
  from { transform: rotate(360deg); }
  to   { transform: rotate(0deg); }
}
@keyframes forgeOrbCorePulse {
  0%, 100% { opacity: 0.45; transform: scale(0.94); }
  50%      { opacity: 0.92; transform: scale(1.06); }
}

.forge-hero,
.st-key-hero_banner {
  position: relative;
  padding: 2.5rem 2.4rem 2.25rem !important;
  margin-bottom: 2.25rem !important;
  border-radius: 16px !important;
  border: 1px solid rgba(255, 107, 0, 0.20) !important;
  background-color: #050505 !important;
  background-image:
    radial-gradient(ellipse 52% 115% at 92% 16%, rgba(205, 70, 0, 0.24) 0%, rgba(145, 44, 0, 0.12) 40%, rgba(70, 18, 0, 0.04) 66%, transparent 88%),
    radial-gradient(ellipse 42% 85% at 68% 100%, rgba(170, 48, 0, 0.12) 0%, transparent 72%),
    linear-gradient(120deg, rgba(4,4,4,0.96) 0%, rgba(6,5,5,0.84) 48%, rgba(16,8,4,0.35) 100%),
    linear-gradient(rgba(255, 107, 0, 0.045) 1px, transparent 1px),
    linear-gradient(90deg, rgba(255, 107, 0, 0.045) 1px, transparent 1px) !important;
  background-size: 100% 100%, 100% 100%, 100% 100%, 34px 34px, 34px 34px !important;
  box-shadow:
    0 0 22px rgba(255, 92, 0, 0.14),
    0 22px 60px rgba(0, 0, 0, 0.86),
    inset 0 1px 0 rgba(255, 128, 48, 0.14) !important;
  overflow: hidden;
  animation: forgeFadeUp 0.45s cubic-bezier(0.22, 1, 0.36, 1) both, forgeHeroDarkGlow 5.5s ease-in-out infinite;
}
.forge-hero::before,
.st-key-hero_banner::before {
  content: '';
  position: absolute;
  top: 0; left: 0; right: 0;
  height: 1.5px;
  background: linear-gradient(90deg, rgba(255,107,0,0.03) 0%, rgba(175,58,0,0.42) 32%, rgba(255,124,32,0.88) 50%, rgba(175,58,0,0.42) 68%, rgba(255,107,0,0.03) 100%);
  background-size: 220% auto;
  animation: forgeHeroShimmer 3.8s ease-in-out infinite;
  pointer-events: none;
  z-index: 2;
}
.forge-hero::after,
.st-key-hero_banner::after {
  content: '';
  position: absolute;
  top: -40%;
  right: -6%;
  width: 540px;
  height: 540px;
  background: radial-gradient(circle, rgba(220, 78, 0, 0.20) 0%, rgba(160, 46, 0, 0.08) 42%, transparent 72%);
  pointer-events: none;
  animation: forgeHeroEmberDrift 10s ease-in-out infinite;
  z-index: 0;
}
.st-key-hero_banner > *,
.forge-hero > * {
  position: relative;
  z-index: 1;
}
.st-key-hero_banner > div,
.st-key-hero_banner [data-testid="stHorizontalBlock"],
.st-key-hero_banner [data-testid="stColumn"],
.st-key-hero_banner [data-testid="stVerticalBlock"],
.st-key-hero_banner .forge-hero {
  background: transparent !important;
  border: none !important;
  box-shadow: none !important;
}
.st-key-hero_banner .forge-hero {
  border-radius: 0 !important;
  padding: 0 !important;
  margin-bottom: 0 !important;
  overflow: visible !important;
  animation: none !important;
}
.st-key-hero_banner .forge-hero::before,
.st-key-hero_banner .forge-hero::after {
  display: none !important;
}
.st-key-hero_banner .stButton > button[kind="primary"] {
  box-shadow: 0 8px 28px rgba(0, 0, 0, 0.55), 0 0 24px rgba(255, 107, 0, 0.45) !important;
  border: 1px solid rgba(255, 180, 120, 0.35) !important;
}
.forge-hero-eyebrow {
  display: inline-flex; align-items: center; gap: 0.4rem;
  font-size: 0.72rem;
  font-weight: 700;
  color: var(--orange) !important;
  text-transform: uppercase;
  letter-spacing: 0.12em;
  margin-bottom: 0.9rem;
  background: rgba(255, 107, 0, 0.10);
  border: 1px solid rgba(255, 107, 0, 0.26);
  padding: 0.3rem 0.78rem;
  border-radius: 999px;
  animation: forgeFadeUp 0.4s cubic-bezier(0.22, 1, 0.36, 1) both 0.04s;
}
.forge-hero-eyebrow .forge-eyebrow-dot {
  animation: forgeEyebrowPulse 2.6s ease-in-out infinite;
}
.forge-hero-title {
  font-size: clamp(2.2rem, 4.6vw, 3.5rem);
  font-weight: 900;
  letter-spacing: -0.04em;
  color: var(--white) !important;
  line-height: 1.04;
  margin-bottom: 0.9rem;
  animation: forgeFadeUp 0.45s cubic-bezier(0.22, 1, 0.36, 1) both 0.10s;
}
.forge-hero-title .accent {
  background: linear-gradient(95deg, #EA580C 0%, #FF6B00 32%, #FFA252 52%, #FF6B00 72%, #EA580C 100%);
  background-size: 220% auto;
  -webkit-background-clip: text;
  background-clip: text;
  -webkit-text-fill-color: transparent;
  color: var(--orange) !important;
  filter: drop-shadow(0 0 24px rgba(255, 107, 0, 0.26));
  animation: forgeHeroAccentFlow 6.5s ease-in-out infinite;
}
.hero-orbital-wrap {
  display: flex;
  justify-content: center;
  align-items: center;
  margin: 0 auto 1.15rem;
  pointer-events: none;
  position: relative;
}
.hero-orbital-svg {
  width: 112px;
  height: 112px;
  overflow: visible;
  filter: drop-shadow(0 0 18px rgba(255, 107, 0, 0.18));
}
.hero-orbit-cw {
  transform-origin: 60px 60px;
  animation: forgeOrbitCW 24s linear infinite;
}
.hero-orbit-ccw {
  transform-origin: 60px 60px;
  animation: forgeOrbitCCW 16s linear infinite;
}
.hero-orbit-core {
  transform-origin: 60px 60px;
  animation: forgeOrbCorePulse 4s ease-in-out infinite;
}
.forge-hero-sub {
  font-size: 0.98rem;
  color: #A8A8A8 !important;
  max-width: 560px;
  line-height: 1.6;
  animation: forgeFadeUp 0.48s cubic-bezier(0.22, 1, 0.36, 1) both 0.16s;
}

/* ═══════════════════════════════════════════════════════════════
   SECTION HEADERS
═══════════════════════════════════════════════════════════════ */
.forge-section {
  display: flex; align-items: center; gap: 0.75rem;
  margin-bottom: 1.25rem;
  margin-top: 2.5rem;
}
.forge-section-line {
  flex: 0 0 24px; height: 2px;
  background: var(--orange);
  border-radius: 2px;
  box-shadow: 0 0 8px var(--orange-glow);
}
.forge-section-title {
  font-size: 0.72rem !important;
  font-weight: 800 !important;
  color: var(--orange) !important;
  text-transform: uppercase !important;
  letter-spacing: 0.12em !important;
  margin: 0 !important;
}

/* ═══════════════════════════════════════════════════════════════
   METRICS
═══════════════════════════════════════════════════════════════ */
[data-testid="stMetric"] {
  background: var(--surface) !important;
  border: 1px solid var(--border) !important;
  border-radius: var(--radius) !important;
  padding: 1.25rem 1.4rem !important;
  position: relative;
  overflow: hidden;
  transition: transform 0.24s cubic-bezier(0.22, 1, 0.36, 1), border-color 0.24s ease, box-shadow 0.24s ease !important;
  animation: forgeFadeUp 0.45s cubic-bezier(0.22, 1, 0.36, 1) both;
}
[data-testid="stColumn"]:nth-child(1) [data-testid="stMetric"] { animation-delay: 0.01s; }
[data-testid="stColumn"]:nth-child(2) [data-testid="stMetric"] { animation-delay: 0.04s; }
[data-testid="stColumn"]:nth-child(3) [data-testid="stMetric"] { animation-delay: 0.07s; }
[data-testid="stColumn"]:nth-child(4) [data-testid="stMetric"] { animation-delay: 0.10s; }
[data-testid="stColumn"]:nth-child(5) [data-testid="stMetric"] { animation-delay: 0.13s; }
[data-testid="stMetric"]::before {
  content: '';
  position: absolute;
  top: 0; left: 0; right: 0;
  height: 2px;
  background: linear-gradient(90deg, var(--orange), var(--orange-hi));
  border-radius: var(--radius) var(--radius) 0 0;
  transition: height 0.2s ease, box-shadow 0.2s ease;
}
[data-testid="stMetric"]:hover {
  border-color: rgba(255,107,0,0.45) !important;
  box-shadow: 0 8px 28px rgba(0,0,0,0.4), 0 0 28px rgba(255,107,0,0.12) !important;
  transform: translateY(-3px);
}
[data-testid="stMetric"]:hover::before {
  box-shadow: 0 0 14px rgba(255, 107, 0, 0.7);
}
[data-testid="stMetricLabel"] {
  font-size: 0.72rem !important;
  font-weight: 700 !important;
  color: var(--muted) !important;
  text-transform: uppercase !important;
  letter-spacing: 0.08em !important;
}
[data-testid="stMetricValue"] {
  font-size: 2rem !important;
  font-weight: 900 !important;
  color: var(--white) !important;
  letter-spacing: -0.03em !important;
}
[data-testid="stMetricDelta"] { font-size: 0.78rem !important; }

/* ═══════════════════════════════════════════════════════════════
   BADGES
═══════════════════════════════════════════════════════════════ */
.forge-badge {
  display: inline-flex; align-items: center; gap: 4px;
  padding: 0.22rem 0.65rem;
  border-radius: 999px;
  font-size: 0.72rem;
  font-weight: 700;
  letter-spacing: 0.04em;
}
.badge-A { background: rgba(34,197,94,0.15); color: #4ADE80; border: 1px solid rgba(34,197,94,0.3); }
.badge-B { background: rgba(59,130,246,0.15); color: #60A5FA; border: 1px solid rgba(59,130,246,0.3); }
.badge-C { background: rgba(234,179,8,0.15);  color: #FDE047; border: 1px solid rgba(234,179,8,0.3); }
.badge-D { background: rgba(249,115,22,0.15); color: #FB923C; border: 1px solid rgba(249,115,22,0.3); }
.badge-F { background: rgba(239,68,68,0.15);  color: #F87171; border: 1px solid rgba(239,68,68,0.3); }
.badge-neutral { background: rgba(136,136,136,0.15); color: #888; border: 1px solid rgba(136,136,136,0.3); }

/* ═══════════════════════════════════════════════════════════════
   STEPPER
═══════════════════════════════════════════════════════════════ */
.step-pill {
  padding: 0.65rem 0.5rem;
  font-size: 0.78rem;
  font-weight: 600;
  text-align: center;
  border-top: 2px solid var(--border-hi);
  color: var(--muted);
  background: transparent;
  transition: all 0.2s;
  letter-spacing: 0.01em;
}
.step-active {
  border-top-color: var(--orange);
  color: var(--orange);
  text-shadow: 0 0 20px rgba(255,107,0,0.5);
  animation: forgeStepPulse 2.4s ease-in-out infinite;
}
.step-done {
  border-top-color: var(--success);
  color: var(--success);
}
.step-pending { opacity: 0.4; }

/* ═══════════════════════════════════════════════════════════════
   PROGRESS BAR
═══════════════════════════════════════════════════════════════ */
.stProgress > div > div > div {
  background: var(--surface2) !important;
  border-radius: 999px !important;
}
.stProgress > div > div > div > div {
  background: linear-gradient(90deg, var(--orange), var(--orange-hi)) !important;
  border-radius: 999px !important;
  box-shadow: 0 0 10px var(--orange-glow) !important;
}

/* ═══════════════════════════════════════════════════════════════
   TABS
═══════════════════════════════════════════════════════════════ */
.stTabs [data-baseweb="tab-list"] {
  background: transparent !important;
  border-bottom: 1px solid var(--border) !important;
  gap: 0 !important;
}
.stTabs [data-baseweb="tab"] {
  background: transparent !important;
  border: none !important;
  border-bottom: 2px solid transparent !important;
  margin-bottom: -1px !important;
  padding: 0.75rem 1.1rem !important;
  font-size: 0.84rem !important;
  font-weight: 600 !important;
  color: var(--muted) !important;
  transition: all 0.15s !important;
}
.stTabs [aria-selected="true"] {
  color: var(--orange) !important;
  border-bottom-color: var(--orange) !important;
  text-shadow: 0 0 20px rgba(255,107,0,0.4) !important;
  animation: forgeTabUnderline 0.25s cubic-bezier(0.22, 1, 0.36, 1);
}
.stTabs [data-baseweb="tab"]:hover { color: var(--white) !important; }
.stTabs [data-baseweb="tab-highlight"] { display: none !important; }

/* ═══════════════════════════════════════════════════════════════
   ALERTS
═══════════════════════════════════════════════════════════════ */
.stAlert {
  border-radius: var(--radius-sm) !important;
  font-size: 0.875rem !important;
}
[data-testid="stAlert"] {
  background: rgba(255,107,0,0.08) !important;
  border: 1px solid rgba(255,107,0,0.25) !important;
  border-left: 3px solid var(--orange) !important;
  color: #FFA26B !important;
  border-radius: var(--radius-sm) !important;
}
div[data-testid="stAlert"] p { color: #FFA26B !important; }

/* Success alert */
.element-container:has(.stSuccess) > div {
  background: rgba(34,197,94,0.08) !important;
  border-color: rgba(34,197,94,0.3) !important;
}

/* ═══════════════════════════════════════════════════════════════
   CHAT
═══════════════════════════════════════════════════════════════ */
[data-testid="stChatMessage"] {
  background: var(--surface) !important;
  border: 1px solid var(--border) !important;
  border-radius: var(--radius) !important;
  margin-bottom: 0.65rem !important;
  padding: 1rem 1.2rem !important;
  animation: forgeFadeUp 0.3s cubic-bezier(0.22, 1, 0.36, 1) both;
  transition: border-color 0.2s ease !important;
}
[data-testid="stChatMessage"]:hover {
  border-color: var(--border-hi) !important;
}
[data-testid="stChatMessage"][data-role="user"] {
  background: rgba(255,107,0,0.07) !important;
  border-color: rgba(255,107,0,0.25) !important;
}

/* ═══════════════════════════════════════════════════════════════
   DATAFRAMES
═══════════════════════════════════════════════════════════════ */
[data-testid="stDataFrame"] {
  border-radius: var(--radius) !important;
  border: 1px solid var(--border) !important;
  overflow: hidden !important;
  background: var(--surface) !important;
}

/* ═══════════════════════════════════════════════════════════════
   EXPANDERS
═══════════════════════════════════════════════════════════════ */
.stExpander {
  background: var(--surface) !important;
  border: 1px solid var(--border) !important;
  border-radius: var(--radius-sm) !important;
}
.stExpander summary {
  color: var(--white) !important;
  font-weight: 600 !important;
  font-size: 0.875rem !important;
}
.stExpander summary:hover { color: var(--orange) !important; }

/* ═══════════════════════════════════════════════════════════════
   FILE UPLOADER
═══════════════════════════════════════════════════════════════ */
[data-testid="stFileUploaderDropzone"] {
  background: var(--surface) !important;
  border: 2px dashed var(--border-hi) !important;
  border-radius: var(--radius) !important;
  transition: all 0.2s !important;
}
[data-testid="stFileUploaderDropzone"]:hover {
  border-color: var(--orange) !important;
  background: rgba(255,107,0,0.04) !important;
  box-shadow: 0 0 24px rgba(255,107,0,0.08) !important;
}

/* ═══════════════════════════════════════════════════════════════
   DOWNLOAD BUTTONS
═══════════════════════════════════════════════════════════════ */
[data-testid="stDownloadButton"] > button {
  background: var(--surface2) !important;
  border: 1px solid var(--border-hi) !important;
  color: var(--white) !important;
  font-weight: 600 !important;
  border-radius: var(--radius-sm) !important;
  font-size: 0.84rem !important;
  transition: all 0.2s !important;
}
[data-testid="stDownloadButton"] > button:hover {
  border-color: var(--orange) !important;
  color: var(--orange) !important;
  background: var(--orange-lo) !important;
}

/* ═══════════════════════════════════════════════════════════════
   DIVIDERS
═══════════════════════════════════════════════════════════════ */
hr {
  border: none !important;
  height: 1px !important;
  background: linear-gradient(90deg, transparent, var(--border-hi), transparent) !important;
  margin: 2rem 0 !important;
}

/* ═══════════════════════════════════════════════════════════════
   PROGRESS LOG ENTRIES
═══════════════════════════════════════════════════════════════ */
.log-entry {
  display: flex; align-items: flex-start; gap: 0.65rem;
  padding: 0.55rem 0.85rem;
  border-radius: var(--radius-sm);
  font-size: 0.83rem;
  margin-bottom: 0.4rem;
  font-family: 'JetBrains Mono', 'Fira Code', monospace;
  background: var(--surface);
  border-left: 3px solid var(--border-hi);
  color: #CCCCCC;
  letter-spacing: 0.01em;
  animation: forgeFadeUp 0.28s cubic-bezier(0.22, 1, 0.36, 1) both;
}
.log-entry.success { background: rgba(34,197,94,0.07);  border-left-color: var(--success); color: #4ADE80; }
.log-entry.warning { background: rgba(234,179,8,0.07);  border-left-color: var(--warning); color: #FDE047; }
.log-entry.error   { background: rgba(239,68,68,0.08);  border-left-color: var(--danger);  color: #F87171; }
.log-entry.info    { background: rgba(255,107,0,0.07);  border-left-color: var(--orange);  color: #FFA26B; }

/* ═══════════════════════════════════════════════════════════════
   EMPTY STATE
═══════════════════════════════════════════════════════════════ */
.forge-empty {
  display: flex; flex-direction: column;
  align-items: center; justify-content: center;
  padding: 4rem 2rem;
  border: 1px dashed var(--border-hi);
  border-radius: var(--radius);
  text-align: center;
  background: var(--surface);
  position: relative;
  overflow: hidden;
}
.forge-empty::before {
  content: '';
  position: absolute;
  width: 300px; height: 300px;
  background: radial-gradient(circle, rgba(255,107,0,0.06) 0%, transparent 70%);
  top: 50%; left: 50%; transform: translate(-50%, -50%);
  pointer-events: none;
}
.forge-empty-icon {
  width: 56px;
  height: 56px;
  border-radius: 14px;
  background: rgba(255, 107, 0, 0.10);
  border: 1px solid rgba(255, 107, 0, 0.25);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: var(--orange);
  margin-bottom: 1.1rem;
  box-shadow: 0 0 24px rgba(255, 107, 0, 0.12);
}
.forge-eyebrow-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--orange);
  box-shadow: 0 0 8px rgba(255, 107, 0, 0.85);
  display: inline-block;
}
.forge-empty-title {
  font-size: 1.1rem; font-weight: 800;
  color: var(--white) !important;
  margin-bottom: 0.5rem;
}
.forge-empty-sub {
  font-size: 0.875rem; color: var(--muted) !important;
  max-width: 320px; line-height: 1.6;
}

/* ═══════════════════════════════════════════════════════════════
   AGENT ROW (registry)
═══════════════════════════════════════════════════════════════ */
.agent-status-dot {
  width: 8px; height: 8px;
  border-radius: 50%;
  background: var(--success);
  box-shadow: 0 0 8px rgba(34,197,94,0.6);
  display: inline-block; margin-right: 6px;
  animation: forgeDotPulse 2.2s infinite;
}
.agent-status-dot.pending {
  background: var(--warning);
  box-shadow: 0 0 8px rgba(234,179,8,0.5);
}

/* ═══════════════════════════════════════════════════════════════
   SPINNER
═══════════════════════════════════════════════════════════════ */
[data-testid="stSpinner"] > div {
  border-top-color: var(--orange) !important;
  border-right-color: rgba(255,107,0,0.2) !important;
  border-bottom-color: rgba(255,107,0,0.2) !important;
  border-left-color: rgba(255,107,0,0.2) !important;
}

/* ═══════════════════════════════════════════════════════════════
   GLOW UTILITY CLASSES
═══════════════════════════════════════════════════════════════ */
.glow-orange {
  box-shadow: 0 0 30px rgba(255,107,0,0.25), 0 0 60px rgba(255,107,0,0.10);
}
.text-orange { color: var(--orange) !important; }

/* ═══════════════════════════════════════════════════════════════
   STAT ROW (custom)
═══════════════════════════════════════════════════════════════ */
.stat-row {
  display: flex; align-items: center; justify-content: space-between;
  gap: 0.75rem;
  padding: 0.62rem 0;
  border-bottom: 1px solid var(--border);
}
.stat-row:last-child { border-bottom: none; }
.stat-label { font-size: 0.78rem; color: var(--muted); font-weight: 500; flex-shrink: 0; }
.stat-value {
  font-size: 0.84rem; font-weight: 600; color: var(--white);
  max-width: 165px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
  text-align: right;
}

/* ═══════════════════════════════════════════════════════════════
   LIVE CHAT STUDIO
═══════════════════════════════════════════════════════════════ */
.live-banner {
  position: relative;
  overflow: hidden;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1.5rem;
  padding: 1.35rem 1.75rem;
  margin-bottom: 1.35rem;
  border-radius: 14px;
  border: 1px solid rgba(255, 107, 0, 0.32);
  background:
    radial-gradient(ellipse 52% 130% at 96% 10%, rgba(255, 128, 28, 0.36) 0%, rgba(255, 107, 0, 0.14) 42%, transparent 78%),
    linear-gradient(115deg, #0A0A0A 0%, #100D0B 60%, #180D06 100%);
  box-shadow: 0 0 24px rgba(255, 107, 0, 0.20), 0 12px 36px rgba(0, 0, 0, 0.42), inset 0 1px 0 rgba(255, 168, 92, 0.18);
  animation: forgeFadeUp 0.24s cubic-bezier(0.22, 1, 0.36, 1) both, forgeOrangeGlow 3.2s ease-in-out infinite;
}
.live-banner::before {
  content: '';
  position: absolute;
  top: 0; left: 0; right: 0;
  height: 2px;
  background: linear-gradient(90deg, transparent, #FF6B00, #FF9442, transparent);
  background-size: 200% auto;
  animation: forgeShimmer 2.6s linear infinite;
  pointer-events: none;
  z-index: 2;
}
.live-banner > * { position: relative; z-index: 1; }
.live-banner-left { min-width: 0; }
.live-banner-badges {
  display: inline-flex;
  align-items: center;
  gap: 0.5rem;
  margin-bottom: 0.55rem;
}
.live-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  padding: 0.2rem 0.65rem;
  border-radius: 999px;
  font-size: 0.68rem;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  background: rgba(34, 197, 94, 0.12);
  border: 1px solid rgba(34, 197, 94, 0.30);
  color: #4ADE80 !important;
}
.live-pill-dot {
  width: 6px; height: 6px;
  border-radius: 50%;
  background: #22C55E;
  animation: forgeDotPulse 2s infinite;
}
.version-pill {
  display: inline-flex;
  align-items: center;
  padding: 0.2rem 0.55rem;
  border-radius: 999px;
  font-size: 0.68rem;
  font-weight: 700;
  background: rgba(255, 107, 0, 0.14);
  border: 1px solid rgba(255, 107, 0, 0.32);
  color: var(--orange-hi) !important;
}
.live-banner-title {
  font-size: 1.55rem;
  font-weight: 800;
  letter-spacing: -0.03em;
  color: #FFFFFF !important;
  line-height: 1.15;
  margin-bottom: 0.25rem;
}
.live-banner-title .accent { color: var(--orange) !important; }
.live-banner-sub {
  font-size: 0.82rem;
  color: #9A9A9A !important;
}
.live-banner-right {
  display: flex;
  align-items: center;
  gap: 0.85rem;
  flex-shrink: 0;
}
.live-grade-box {
  text-align: right;
  padding: 0.55rem 0.9rem;
  border-radius: 10px;
  background: rgba(0, 0, 0, 0.45);
  border: 1px solid rgba(255, 107, 0, 0.26);
}
.live-grade-val {
  font-size: 1.15rem;
  font-weight: 800;
  color: #FFFFFF !important;
  line-height: 1.1;
}
.live-grade-val span { color: var(--orange) !important; }
.live-grade-sub {
  font-size: 0.68rem;
  color: #888888 !important;
  margin-top: 2px;
}

.st-key-chat_stage {
  background: #0D0D0D !important;
  border: 1px solid #222222 !important;
  border-radius: 14px !important;
  padding: 0.85rem 1rem 0.65rem !important;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.03), 0 10px 30px rgba(0, 0, 0, 0.35) !important;
  margin-bottom: 0.75rem !important;
}
.st-key-chat_stage:hover {
  border-color: #2B2B2B !important;
  transform: none !important;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.03), 0 10px 30px rgba(0, 0, 0, 0.35) !important;
}

.chat-welcome {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  padding: 3rem 1.5rem 1.75rem;
}
.chat-welcome-icon {
  width: 52px; height: 52px;
  border-radius: 14px;
  background: linear-gradient(135deg, rgba(255, 107, 0, 0.22), rgba(255, 107, 0, 0.06));
  border: 1px solid rgba(255, 107, 0, 0.35);
  display: flex; align-items: center; justify-content: center;
  color: var(--orange);
  margin-bottom: 1rem;
  box-shadow: 0 0 28px rgba(255, 107, 0, 0.16);
}
.chat-welcome-title {
  font-size: 1.15rem;
  font-weight: 800;
  color: #F5F5F5 !important;
  letter-spacing: -0.02em;
  margin-bottom: 0.35rem;
}
.chat-welcome-sub {
  font-size: 0.85rem;
  color: #888888 !important;
  max-width: 420px;
  line-height: 1.55;
  margin-bottom: 0.5rem;
}

.chat-meta-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.4rem;
  margin-top: 0.55rem;
}
.chat-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
  padding: 0.16rem 0.55rem;
  border-radius: 999px;
  font-size: 0.7rem;
  font-weight: 600;
  background: #171717;
  border: 1px solid #282828;
  color: #9A9A9A !important;
}
.chat-pill.source {
  background: rgba(255, 107, 0, 0.09);
  border-color: rgba(255, 107, 0, 0.25);
  color: #FFA26B !important;
}
.chat-pill.tool {
  background: rgba(34, 197, 94, 0.08);
  border-color: rgba(34, 197, 94, 0.25);
  color: #4ADE80 !important;
}

.chunk-card {
  background: #141414;
  border: 1px solid #242424;
  border-radius: 8px;
  padding: 0.65rem 0.8rem;
  margin-bottom: 0.5rem;
}
.chunk-card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 0.5rem;
  margin-bottom: 0.35rem;
  font-size: 0.78rem;
  font-weight: 600;
  color: #E5E5E5 !important;
}
.chunk-score {
  font-size: 0.7rem;
  font-weight: 700;
  color: var(--orange-hi) !important;
  background: rgba(255, 107, 0, 0.12);
  border: 1px solid rgba(255, 107, 0, 0.25);
  padding: 1px 7px;
  border-radius: 999px;
}
.chunk-snippet {
  font-size: 0.78rem;
  color: #9A9A9A !important;
  line-height: 1.5;
  white-space: pre-wrap;
}

.inspector-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-bottom: 0.65rem;
  margin-bottom: 0.65rem;
  border-bottom: 1px solid #222222;
}
.inspector-title {
  font-size: 0.92rem;
  font-weight: 800;
  color: #F5F5F5 !important;
  letter-spacing: -0.01em;
}
.inspector-section {
  font-size: 0.65rem;
  font-weight: 800;
  color: var(--orange) !important;
  text-transform: uppercase;
  letter-spacing: 0.1em;
  margin: 0.85rem 0 0.35rem;
}
.inspector-score-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 0.45rem;
  margin-bottom: 0.65rem;
}
.inspector-score-box {
  background: #151515;
  border: 1px solid #242424;
  border-radius: 8px;
  padding: 0.45rem 0.5rem;
  text-align: center;
}
.inspector-score-lbl {
  font-size: 0.62rem;
  color: #777777 !important;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  font-weight: 600;
}
.inspector-score-val {
  font-size: 0.9rem;
  font-weight: 800;
  color: #F5F5F5 !important;
  margin-top: 2px;
}
.inspector-score-val.orange { color: var(--orange) !important; }

.tool-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 0.35rem;
  padding: 0.35rem 0 0.65rem;
}
.tool-chip {
  display: inline-flex;
  align-items: center;
  padding: 0.2rem 0.55rem;
  border-radius: 6px;
  font-size: 0.73rem;
  font-weight: 600;
  background: rgba(255, 107, 0, 0.10);
  border: 1px solid rgba(255, 107, 0, 0.28);
  color: #FF9442 !important;
}
.tool-chip.none {
  background: #171717;
  border-color: #262626;
  color: #777777 !important;
}

/* ═══════════════════════════════════════════════════════════════
   GRADE BIG DISPLAY
═══════════════════════════════════════════════════════════════ */
.grade-display {
  font-size: 5rem; font-weight: 900;
  color: var(--orange); line-height: 1;
  text-shadow: 0 0 60px rgba(255,107,0,0.5);
  letter-spacing: -0.05em;
}

/* ═══════════════════════════════════════════════════════════════
   WIZARD BANNER  —  Build Agent page compact header
═══════════════════════════════════════════════════════════════ */
@keyframes forgeShimmer {
  0%   { background-position: -200% center; }
  100% { background-position: 200% center; }
}
@keyframes forgeSuccessGlow {
  0%, 100% { box-shadow: 0 0 24px rgba(34,197,94,0.25), 0 12px 36px rgba(0,0,0,0.42); }
  50%       { box-shadow: 0 0 48px rgba(34,197,94,0.45), 0 12px 36px rgba(0,0,0,0.42); }
}
@keyframes forgeOrangeGlow {
  0%, 100% { box-shadow: 0 0 24px rgba(255,107,0,0.22), 0 14px 40px rgba(0,0,0,0.48), inset 0 1px 0 rgba(255,168,92,0.20); }
  50%       { box-shadow: 0 0 46px rgba(255,107,0,0.42), 0 14px 40px rgba(0,0,0,0.48), inset 0 1px 0 rgba(255,184,116,0.34); }
}
@keyframes forgePop {
  0%   { transform: scale(0.88); opacity: 0; }
  60%  { transform: scale(1.04); }
  100% { transform: scale(1);    opacity: 1; }
}
@keyframes forgeStepCirclePop {
  0%   { transform: scale(0.5); opacity: 0; }
  70%  { transform: scale(1.12); }
  100% { transform: scale(1);   opacity: 1; }
}

.wizard-banner {
  position: relative;
  overflow: hidden;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1.5rem;
  padding: 1.2rem 1.65rem;
  margin-bottom: 1.65rem;
  border-radius: 14px;
  border: 1px solid rgba(255, 107, 0, 0.32);
  background:
    radial-gradient(ellipse 48% 120% at 95% 8%, rgba(255, 128, 28, 0.32) 0%, rgba(255, 107, 0, 0.12) 42%, transparent 78%),
    linear-gradient(115deg, #090909 0%, #0F0C0A 60%, #160D06 100%);
  box-shadow: 0 0 24px rgba(255, 107, 0, 0.20), 0 10px 32px rgba(0, 0, 0, 0.42), inset 0 1px 0 rgba(255, 168, 92, 0.16);
  animation: forgeFadeUp 0.28s cubic-bezier(0.22, 1, 0.36, 1) both, forgeOrangeGlow 3.2s ease-in-out infinite;
  flex-wrap: wrap;
}
.wizard-banner::before {
  content: '';
  position: absolute;
  top: 0; left: 0; right: 0;
  height: 2px;
  background: linear-gradient(90deg, transparent, #FF6B00, #FF9442, transparent);
  background-size: 200% auto;
  animation: forgeShimmer 2.6s linear infinite;
  pointer-events: none;
  z-index: 2;
}
.wizard-banner > * { position: relative; z-index: 1; }
.wizard-banner-left { min-width: 0; flex: 1; }
.wizard-banner-badges {
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
  margin-bottom: 0.45rem;
}
.wizard-banner-title {
  font-size: 1.45rem;
  font-weight: 800;
  letter-spacing: -0.03em;
  color: #FFFFFF !important;
  line-height: 1.15;
  margin-bottom: 0.2rem;
}
.wizard-banner-title .accent { color: var(--orange) !important; }
.wizard-banner-sub {
  font-size: 0.8rem;
  color: #888888 !important;
}
.wizard-banner-right {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  flex-shrink: 0;
}
.wizard-step-counter {
  text-align: center;
  padding: 0.5rem 0.9rem;
  border-radius: 10px;
  background: rgba(0, 0, 0, 0.42);
  border: 1px solid rgba(255, 107, 0, 0.24);
}
.wizard-step-num {
  font-size: 1.5rem;
  font-weight: 900;
  color: var(--orange) !important;
  line-height: 1.1;
  letter-spacing: -0.04em;
}
.wizard-step-lbl {
  font-size: 0.65rem;
  color: #777777 !important;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  margin-top: 1px;
}

/* ── Animated studio step tracker ── */
.step-tracker-shell {
  position: relative;
  background: linear-gradient(180deg, #121212 0%, #0B0B0B 100%);
  border: 1px solid #232323;
  border-radius: 14px;
  padding: 0.7rem 0.75rem 0.85rem;
  margin-bottom: 1.75rem;
  box-shadow: 0 12px 32px rgba(0, 0, 0, 0.45), inset 0 1px 0 rgba(255, 255, 255, 0.04);
  overflow: hidden;
  animation: forgeFadeUp 0.32s cubic-bezier(0.22, 1, 0.36, 1) both;
}
.step-tracker {
  display: flex;
  align-items: center;
  gap: 0.35rem;
}
.step-node {
  flex: 1 1 0;
  min-width: 0;
  display: flex;
  align-items: center;
  gap: 0.68rem;
  padding: 0.58rem 0.75rem;
  border-radius: 10px;
  border: 1px solid #1E1E1E;
  background: rgba(255, 255, 255, 0.015);
  transition: transform 0.22s cubic-bezier(0.22, 1, 0.36, 1), border-color 0.22s ease, background 0.22s ease, box-shadow 0.22s ease;
  animation: forgeFadeUp 0.38s cubic-bezier(0.22, 1, 0.36, 1) both;
}
.step-node:nth-child(1) { animation-delay: 0.02s; }
.step-node:nth-child(3) { animation-delay: 0.06s; }
.step-node:nth-child(5) { animation-delay: 0.10s; }
.step-node:nth-child(7) { animation-delay: 0.14s; }
.step-node.active {
  background: linear-gradient(135deg, rgba(255, 107, 0, 0.14) 0%, rgba(255, 107, 0, 0.03) 100%);
  border-color: rgba(255, 107, 0, 0.44);
  box-shadow: 0 4px 20px rgba(255, 107, 0, 0.14), inset 0 1px 0 rgba(255, 150, 72, 0.18);
}
.step-node.done {
  background: linear-gradient(135deg, rgba(34, 197, 94, 0.08) 0%, rgba(34, 197, 94, 0.02) 100%);
  border-color: rgba(34, 197, 94, 0.26);
}
.step-node.pending {
  opacity: 0.72;
}
.step-node-icon {
  width: 36px;
  height: 36px;
  border-radius: 9px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  transition: all 0.25s cubic-bezier(0.22, 1, 0.36, 1);
}
.step-node.pending .step-node-icon {
  background: #161616;
  border: 1px solid #262626;
  color: #5A5A5A;
}
.step-node.active .step-node-icon {
  background: linear-gradient(135deg, #FF6B00 0%, #FF8C38 100%);
  border: 1px solid rgba(255, 180, 120, 0.45);
  color: #FFFFFF;
  box-shadow: 0 0 18px rgba(255, 107, 0, 0.48);
  animation: forgeStepPulse 2.4s ease-in-out infinite;
}
.step-node.done .step-node-icon {
  background: rgba(34, 197, 94, 0.14);
  border: 1px solid rgba(34, 197, 94, 0.38);
  color: #4ADE80;
  box-shadow: 0 0 14px rgba(34, 197, 94, 0.18);
  animation: forgePop 0.36s cubic-bezier(0.22, 1, 0.36, 1) both;
}
.step-node-meta {
  min-width: 0;
  flex: 1;
}
.step-node-eyebrow {
  display: flex;
  align-items: center;
  gap: 0.32rem;
  font-size: 0.6rem;
  font-weight: 800;
  text-transform: uppercase;
  letter-spacing: 0.09em;
  line-height: 1.1;
  margin-bottom: 2px;
}
.step-node.pending .step-node-eyebrow { color: #585858 !important; }
.step-node.active  .step-node-eyebrow { color: var(--orange-hi) !important; }
.step-node.done    .step-node-eyebrow { color: #4ADE80 !important; }
.step-node-live-dot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: var(--orange);
  box-shadow: 0 0 8px rgba(255, 107, 0, 0.85);
  display: inline-block;
}
.step-node-title {
  font-size: 0.83rem;
  font-weight: 700;
  line-height: 1.2;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.step-node.pending .step-node-title { color: #7C7C7C !important; }
.step-node.active  .step-node-title { color: #FFFFFF !important; }
.step-node.done    .step-node-title { color: #EAEAEA !important; }
.step-node-sub {
  font-size: 0.69rem;
  line-height: 1.25;
  margin-top: 1px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.step-node.pending .step-node-sub { color: #4D4D4D !important; }
.step-node.active  .step-node-sub { color: #A6A6A6 !important; }
.step-node.done    .step-node-sub { color: #787878 !important; }

.step-connector {
  flex: 0 0 22px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #363636;
  position: relative;
}
.step-connector::before {
  content: '';
  position: absolute;
  left: 0; right: 0;
  top: 50%;
  height: 1px;
  background: #242424;
  z-index: 0;
}
.step-connector svg {
  position: relative;
  z-index: 1;
  background: #0E0E0E;
  border-radius: 999px;
  padding: 1px;
}
.step-connector.done { color: #4ADE80; }
.step-connector.done::before {
  background: linear-gradient(90deg, rgba(34, 197, 94, 0.55), rgba(34, 197, 94, 0.25));
}
.step-connector.active { color: var(--orange); }
.step-connector.active::before {
  background: linear-gradient(90deg, rgba(34, 197, 94, 0.45), rgba(255, 107, 0, 0.6));
}

.step-tracker-rail {
  position: absolute;
  left: 0; right: 0; bottom: 0;
  height: 2px;
  background: #1A1A1A;
}
.step-tracker-rail-fill {
  height: 100%;
  background: linear-gradient(90deg, #FF6B00 0%, #FF9442 100%);
  box-shadow: 0 0 10px rgba(255, 107, 0, 0.55);
  transition: width 0.45s cubic-bezier(0.22, 1, 0.36, 1);
}
.step-tracker-rail-fill.all-done {
  background: linear-gradient(90deg, #22C55E 0%, #4ADE80 100%);
  box-shadow: 0 0 10px rgba(34, 197, 94, 0.45);
}

@media (max-width: 860px) {
  .step-tracker {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 0.5rem;
  }
  .step-connector { display: none; }
}

/* Build Success banner */
.build-success-banner {
  position: relative;
  overflow: hidden;
  display: flex;
  align-items: center;
  gap: 1.5rem;
  padding: 1.5rem 1.75rem;
  margin-bottom: 1.5rem;
  border-radius: 14px;
  border: 1px solid rgba(34, 197, 94, 0.32);
  background:
    radial-gradient(ellipse 55% 120% at 95% 10%, rgba(34,197,94,0.22) 0%, rgba(34,197,94,0.06) 50%, transparent 80%),
    linear-gradient(115deg, #090909 0%, #0A0F0A 60%, #0C150C 100%);
  animation: forgeFadeUp 0.35s cubic-bezier(0.22, 1, 0.36, 1) both, forgeSuccessGlow 3s ease-in-out infinite;
}
.build-success-banner::before {
  content: '';
  position: absolute;
  top: 0; left: 0; right: 0;
  height: 2px;
  background: linear-gradient(90deg, transparent, #22C55E, #4ADE80, transparent);
  background-size: 200% auto;
  animation: forgeShimmer 2.5s linear infinite;
}
.build-success-icon {
  width: 56px; height: 56px;
  border-radius: 14px;
  background: rgba(34, 197, 94, 0.12);
  border: 1px solid rgba(34, 197, 94, 0.3);
  display: flex; align-items: center; justify-content: center;
  font-size: 1.75rem;
  flex-shrink: 0;
  box-shadow: 0 0 32px rgba(34,197,94,0.22);
}
.build-success-body { flex: 1; min-width: 0; }
.build-success-title {
  font-size: 1.3rem; font-weight: 800;
  color: #F5F5F5 !important;
  letter-spacing: -0.025em;
  margin-bottom: 0.3rem;
}
.build-success-title .accent-green { color: #22C55E !important; }
.build-success-meta {
  display: flex; align-items: center; gap: 0.5rem;
  flex-wrap: wrap;
}
.success-pill {
  display: inline-flex; align-items: center; gap: 0.3rem;
  padding: 0.18rem 0.6rem;
  border-radius: 999px;
  font-size: 0.7rem; font-weight: 700;
  background: rgba(34,197,94,0.1);
  border: 1px solid rgba(34,197,94,0.28);
  color: #4ADE80 !important;
}
.build-success-grade {
  text-align: center;
  flex-shrink: 0;
  padding: 0.65rem 1rem;
  border-radius: 12px;
  background: rgba(0,0,0,0.42);
  border: 1px solid rgba(34,197,94,0.22);
}
.build-success-grade-val {
  font-size: 2.5rem; font-weight: 900;
  letter-spacing: -0.04em;
  line-height: 1;
  color: var(--orange) !important;
  text-shadow: 0 0 32px rgba(255,107,0,0.5);
}
.build-success-grade-lbl {
  font-size: 0.65rem;
  color: #777 !important;
  text-transform: uppercase;
  letter-spacing: 0.08em;
}

/* Interview question card */
.interview-q-card {
  background: linear-gradient(135deg, #101010, #0D0D0D);
  border: 1px solid rgba(255,107,0,0.22);
  border-left: 3px solid var(--orange);
  border-radius: 10px;
  padding: 1.1rem 1.3rem;
  margin-bottom: 1.1rem;
  font-size: 0.95rem;
  color: #E5E5E5 !important;
  line-height: 1.6;
  animation: forgeFadeUp 0.28s cubic-bezier(0.22,1,0.36,1) both;
}

/* Requirements spec cards */
.spec-info-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0.65rem;
  margin-bottom: 1rem;
}
.spec-info-item {
  background: #111111;
  border: 1px solid #242424;
  border-radius: 8px;
  padding: 0.65rem 0.85rem;
}
.spec-info-label {
  font-size: 0.65rem;
  font-weight: 700;
  color: var(--orange) !important;
  text-transform: uppercase;
  letter-spacing: 0.09em;
  margin-bottom: 3px;
}
.spec-info-value {
  font-size: 0.85rem;
  color: #E5E5E5 !important;
  font-weight: 500;
}

/* Must-answer / Must-refuse item cards */
.req-card {
  display: flex;
  align-items: flex-start;
  gap: 0.65rem;
  background: #111111;
  border: 1px solid #242424;
  border-radius: 8px;
  padding: 0.65rem 0.85rem;
  margin-bottom: 0.4rem;
  animation: forgeFadeUp 0.28s cubic-bezier(0.22,1,0.36,1) both;
  transition: border-color 0.2s;
}
.req-card:hover { border-color: rgba(255,107,0,0.3); }
.req-card.must-answer { border-left: 3px solid rgba(34,197,94,0.6); }
.req-card.must-refuse  { border-left: 3px solid rgba(239,68,68,0.5); }
.req-card-dot {
  width: 7px; height: 7px;
  border-radius: 50%;
  flex-shrink: 0;
  margin-top: 5px;
}
.req-card-dot.green { background: #22C55E; box-shadow: 0 0 8px rgba(34,197,94,0.5); }
.req-card-dot.red   { background: #EF4444; box-shadow: 0 0 8px rgba(239,68,68,0.4); }
.req-card-topic {
  font-size: 0.84rem;
  font-weight: 700;
  color: #E5E5E5 !important;
  margin-bottom: 2px;
}
.req-card-rationale {
  font-size: 0.78rem;
  color: #777777 !important;
  line-height: 1.4;
}

/* ═══════════════════════════════════════════════════════════════
   QUALITY REPORT  —  dashboard aesthetic
═══════════════════════════════════════════════════════════════ */
.report-banner {
  position: relative;
  overflow: hidden;
  display: flex;
  align-items: center;
  gap: 1.75rem;
  padding: 1.5rem 1.75rem;
  margin-bottom: 1.75rem;
  border-radius: 16px;
  border: 1px solid rgba(255, 107, 0, 0.34);
  background:
    radial-gradient(ellipse 50% 130% at 96% 8%, rgba(255, 128, 28, 0.38) 0%, rgba(255, 107, 0, 0.16) 44%, transparent 80%),
    linear-gradient(115deg, #090909 0%, #100D0A 60%, #180E06 100%);
  box-shadow: 0 0 24px rgba(255, 107, 0, 0.22), 0 14px 44px rgba(0, 0, 0, 0.48), inset 0 1px 0 rgba(255, 168, 92, 0.18);
  animation: forgeFadeUp 0.28s cubic-bezier(0.22, 1, 0.36, 1) both, forgeOrangeGlow 3.2s ease-in-out infinite;
  flex-wrap: wrap;
}
.report-banner::before {
  content: '';
  position: absolute;
  top: 0; left: 0; right: 0;
  height: 2px;
  background: linear-gradient(90deg, transparent, #FF6B00, #FF9442, transparent);
  background-size: 200% auto;
  animation: forgeShimmer 2.6s linear infinite;
  pointer-events: none;
  z-index: 2;
}
.report-banner > * { position: relative; z-index: 1; }
.report-banner-grade {
  flex-shrink: 0;
  width: 88px; height: 88px;
  border-radius: 18px;
  background: rgba(0,0,0,0.5);
  border: 2px solid rgba(255,107,0,0.38);
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 0 48px rgba(255,107,0,0.22), inset 0 0 24px rgba(255,107,0,0.06);
}
.report-banner-grade-letter {
  font-size: 3.4rem; font-weight: 900;
  color: var(--orange) !important;
  line-height: 1;
  letter-spacing: -0.05em;
  text-shadow: 0 0 48px rgba(255,107,0,0.65);
  animation: forgePop 0.45s cubic-bezier(0.22,1,0.36,1) both 0.1s;
}
.report-banner-body { flex: 1; min-width: 200px; }
.report-banner-label {
  display: inline-flex; align-items: center; gap: 0.4rem;
  font-size: 0.68rem; font-weight: 700;
  color: var(--orange) !important;
  text-transform: uppercase; letter-spacing: 0.11em;
  background: rgba(255,107,0,0.12);
  border: 1px solid rgba(255,107,0,0.28);
  padding: 0.22rem 0.65rem;
  border-radius: 999px;
  margin-bottom: 0.5rem;
}
.report-banner-domain {
  font-size: 1.5rem; font-weight: 800;
  letter-spacing: -0.03em;
  color: #FFFFFF !important; line-height: 1.1;
  margin-bottom: 0.3rem;
}
.report-banner-meta {
  font-size: 0.8rem; color: #888 !important;
}
.report-banner-stats {
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
  align-items: flex-end;
}
.report-pass-bar-wrap {
  display: flex; flex-direction: column; align-items: flex-end; gap: 4px;
}
.report-pass-bar-label {
  font-size: 0.65rem; font-weight: 700;
  color: #777 !important;
  text-transform: uppercase; letter-spacing: 0.08em;
}
.report-pass-bar {
  width: 160px; height: 6px;
  background: #222222;
  border-radius: 999px;
  overflow: hidden;
}
.report-pass-bar-fill {
  height: 100%;
  border-radius: 999px;
  background: linear-gradient(90deg, var(--orange), var(--orange-hi));
  box-shadow: 0 0 10px var(--orange-glow);
  transition: width 0.8s cubic-bezier(0.22,1,0.36,1);
}
.report-pass-val {
  font-size: 1.75rem; font-weight: 900;
  color: #FFFFFF !important;
  letter-spacing: -0.03em; line-height: 1;
}
.report-pass-val span { color: var(--orange) !important; }

/* KPI row */
.kpi-row {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(155px, 1fr));
  gap: 0.75rem;
  margin-bottom: 1.75rem;
}
.kpi-card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 1.1rem 1.2rem;
  position: relative; overflow: hidden;
  transition: transform 0.24s cubic-bezier(0.22,1,0.36,1), border-color 0.24s, box-shadow 0.24s;
  animation: forgeFadeUp 0.42s cubic-bezier(0.22,1,0.36,1) both;
}
.kpi-card:nth-child(1) { animation-delay: 0.02s; }
.kpi-card:nth-child(2) { animation-delay: 0.05s; }
.kpi-card:nth-child(3) { animation-delay: 0.08s; }
.kpi-card:nth-child(4) { animation-delay: 0.11s; }
.kpi-card:nth-child(5) { animation-delay: 0.14s; }
.kpi-card::before {
  content: '';
  position: absolute; top: 0; left: 0; right: 0;
  height: 2px;
  background: linear-gradient(90deg, var(--orange), var(--orange-hi));
  border-radius: var(--radius) var(--radius) 0 0;
}
.kpi-card:hover {
  border-color: rgba(255,107,0,0.42);
  box-shadow: 0 8px 28px rgba(0,0,0,0.4), 0 0 28px rgba(255,107,0,0.1);
  transform: translateY(-3px);
}
.kpi-label {
  font-size: 0.68rem; font-weight: 700;
  color: var(--muted) !important;
  text-transform: uppercase; letter-spacing: 0.08em;
  margin-bottom: 0.4rem;
}
.kpi-value {
  font-size: 1.9rem; font-weight: 900;
  color: var(--white) !important;
  letter-spacing: -0.03em; line-height: 1;
  margin-bottom: 0.25rem;
}
.kpi-delta {
  font-size: 0.72rem; color: var(--success) !important; font-weight: 600;
}
.kpi-delta.neutral { color: var(--muted) !important; }

/* Fail card — failure gallery */
.fail-card {
  background: #100E0E;
  border: 1px solid rgba(239,68,68,0.2);
  border-left: 3px solid rgba(239,68,68,0.6);
  border-radius: 10px;
  padding: 1rem 1.2rem;
  margin-bottom: 0.65rem;
  transition: border-color 0.2s, box-shadow 0.2s;
  animation: forgeFadeUp 0.3s cubic-bezier(0.22,1,0.36,1) both;
  cursor: pointer;
}
.fail-card:hover {
  border-color: rgba(239,68,68,0.45);
  box-shadow: 0 4px 20px rgba(239,68,68,0.1);
}
.fail-card-head {
  display: flex; align-items: center; justify-content: space-between; gap: 0.75rem;
  margin-bottom: 0.5rem;
}
.fail-card-cat {
  display: inline-flex; align-items: center; gap: 0.3rem;
  padding: 0.15rem 0.5rem;
  border-radius: 6px;
  font-size: 0.68rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.06em;
  background: rgba(239,68,68,0.1); border: 1px solid rgba(239,68,68,0.25);
  color: #F87171 !important;
}
.fail-card-scores {
  display: flex; gap: 0.4rem;
}
.fail-score-pill {
  font-size: 0.7rem; font-weight: 700;
  padding: 0.14rem 0.5rem;
  border-radius: 999px;
  background: rgba(255,107,0,0.1); border: 1px solid rgba(255,107,0,0.22);
  color: #FFA26B !important;
}
.fail-card-q {
  font-size: 0.88rem; color: #CCCCCC !important;
  line-height: 1.5; margin-bottom: 0.5rem;
}
.fail-card-failures {
  display: flex; flex-wrap: wrap; gap: 0.3rem;
}
.failure-tag {
  font-size: 0.68rem; font-weight: 600;
  padding: 0.12rem 0.5rem;
  border-radius: 999px;
  background: rgba(239,68,68,0.08); border: 1px solid rgba(239,68,68,0.2);
  color: #F87171 !important;
}

/* Download cards */
.dl-card {
  background: var(--surface);
  border: 1px solid var(--border-hi);
  border-radius: 12px 12px 10px 10px;
  padding: 1.3rem 1.15rem 1.1rem;
  text-align: center;
  margin-bottom: 0.5rem;
  transition: border-color 0.22s, box-shadow 0.22s, transform 0.22s cubic-bezier(0.22,1,0.36,1);
  animation: forgeFadeUp 0.42s cubic-bezier(0.22,1,0.36,1) both;
}
.dl-card:nth-child(1) { animation-delay: 0.04s; }
.dl-card:nth-child(2) { animation-delay: 0.08s; }
.dl-card:nth-child(3) { animation-delay: 0.12s; }
.dl-card:hover {
  border-color: rgba(255,107,0,0.45);
  box-shadow: 0 8px 28px rgba(0,0,0,0.4), 0 0 28px rgba(255,107,0,0.1);
  transform: translateY(-3px);
}
.dl-card-icon {
  width: 48px; height: 48px;
  border-radius: 12px;
  background: rgba(255,107,0,0.1);
  border: 1px solid rgba(255,107,0,0.22);
  display: flex; align-items: center; justify-content: center;
  color: var(--orange);
  margin: 0 auto 0.75rem;
  font-size: 1.3rem;
  box-shadow: 0 0 20px rgba(255,107,0,0.12);
  transition: box-shadow 0.22s;
}
.dl-card:hover .dl-card-icon { box-shadow: 0 0 32px rgba(255,107,0,0.28); }
.dl-card-title {
  font-size: 0.88rem; font-weight: 700;
  color: #F5F5F5 !important; margin-bottom: 0.25rem;
}
.dl-card-sub {
  font-size: 0.75rem; color: #666 !important; line-height: 1.4;
}

/* Covered / uncovered criteria items */
.criteria-item {
  display: flex; align-items: flex-start; gap: 0.65rem;
  padding: 0.65rem 0.85rem;
  background: #111111;
  border: 1px solid #242424;
  border-radius: 8px;
  margin-bottom: 0.4rem;
  transition: border-color 0.2s;
}
.criteria-item:hover { border-color: rgba(255,107,0,0.25); }
.criteria-item.covered   { border-left: 3px solid rgba(34,197,94,0.55); }
.criteria-item.uncovered { border-left: 3px solid rgba(239,68,68,0.45); }
.criteria-dot {
  width: 7px; height: 7px; border-radius: 50%;
  flex-shrink: 0; margin-top: 5px;
}
.criteria-dot.green { background: #22C55E; box-shadow: 0 0 8px rgba(34,197,94,0.5); }
.criteria-dot.red   { background: #EF4444; box-shadow: 0 0 8px rgba(239,68,68,0.4); }
.criteria-topic {
  font-size: 0.84rem; font-weight: 700;
  color: #E5E5E5 !important; margin-bottom: 1px;
}
.criteria-sim {
  font-size: 0.72rem; color: #666 !important;
}

/* Patch entry */
.patch-entry {
  background: #0E0E0E;
  border: 1px solid #242424;
  border-left: 3px solid rgba(255,107,0,0.5);
  border-radius: 8px;
  padding: 0.85rem 1rem;
  margin-bottom: 0.5rem;
  animation: forgeFadeUp 0.28s cubic-bezier(0.22,1,0.36,1) both;
  transition: border-color 0.2s;
}
.patch-entry:hover { border-color: rgba(255,107,0,0.4); }
.patch-entry-head {
  display: flex; align-items: center; gap: 0.5rem;
  flex-wrap: wrap; margin-bottom: 0.4rem;
}
.patch-iter-pill {
  font-size: 0.68rem; font-weight: 700;
  padding: 0.12rem 0.5rem;
  border-radius: 999px;
  background: rgba(255,107,0,0.1);
  border: 1px solid rgba(255,107,0,0.25);
  color: var(--orange-hi) !important;
}
.patch-class-pill {
  font-size: 0.68rem; font-weight: 600;
  padding: 0.12rem 0.5rem;
  border-radius: 6px;
  background: #191919; border: 1px solid #2E2E2E;
  color: #AAAAAA !important;
  font-family: 'JetBrains Mono', 'Fira Code', monospace;
}
.patch-rate-arrow {
  font-size: 0.72rem; color: var(--success) !important; font-weight: 600;
  margin-left: auto;
}
.patch-desc {
  font-size: 0.82rem; color: #AAAAAA !important; line-height: 1.5;
}
</style>
"""


def inject_saas_css() -> None:
    st.markdown(_CSS, unsafe_allow_html=True)


@st.cache_data(ttl=2, show_spinner=False)
def get_sessions_summary() -> List[Dict[str, Any]]:
    """Cached single-query overview of sessions for instant sidebar & dashboard loads."""
    rows = db.list_sessions_overview()
    summaries: List[Dict[str, Any]] = []
    for r in rows:
        pass_rate: Optional[float] = None
        if r.get("latest_report_json"):
            try:
                pass_rate = float(json.loads(r["latest_report_json"]).get("final_pass_rate", 0.0))
            except Exception:
                pass_rate = None
        summaries.append({
            "session_id": r["session_id"],
            "domain": r["domain"],
            "status": r["status"],
            "created_at": r["created_at"],
            "grade": r.get("latest_grade"),
            "pass_rate": pass_rate,
            "has_artifact": bool(r.get("has_artifact")),
        })
    return summaries


def render_sidebar_brand() -> None:
    if _LOGO_PATH.exists():
        st.logo(
            str(_LOGO_PATH),
            size="large",
            icon_image=str(_ICON_PATH) if _ICON_PATH.exists() else None,
        )

    with st.sidebar:
        try:
            sessions = get_sessions_summary()
            total = len(sessions)
            done = sum(1 for s in sessions if s.get("status") == "completed")
        except Exception:
            total = done = 0

        st.markdown(
            f'<div class="sb-stats-card">'
            f'  <div class="sb-stat-box">'
            f'    <div class="sb-stat-label">Agents</div>'
            f'    <div class="sb-stat-value orange">{total}</div>'
            f'  </div>'
            f'  <div class="sb-stat-box">'
            f'    <div class="sb-stat-label">Completed</div>'
            f'    <div class="sb-stat-value">{done}</div>'
            f'  </div>'
            f'</div>',
            unsafe_allow_html=True,
        )


def _section(title: str) -> None:
    st.markdown(
        f'<div class="forge-section">'
        f'  <div class="forge-section-line"></div>'
        f'  <div class="forge-section-title">{title}</div>'
        f'</div>',
        unsafe_allow_html=True,
    )


def load_session_into_state(session_id: str) -> bool:
    report_json   = db.get_report(session_id)
    artifact_json = db.get_latest_artifact(session_id)
    loaded = False
    if report_json:
        report = QualityReport.model_validate_json(report_json)
        st.session_state["report"]   = report
        st.session_state["artifact"] = report.final_artifact
        loaded = True
    elif artifact_json:
        st.session_state["artifact"] = AgentArtifact.model_validate_json(artifact_json)
        loaded = True
    return loaded


def render_session_selector(key_prefix: str = "global") -> Optional[str]:
    sessions = get_sessions_summary()
    if not sessions:
        return None
    options = {
        f"{s['domain']} · {s['session_id']}": s["session_id"]
        for s in sessions
    }
    session_by_id = {s["session_id"]: s for s in sessions}
    current_report: Optional[QualityReport] = st.session_state.get("report")
    current_id = current_report.session_id if current_report else None
    labels = list(options.keys())
    default_idx = 0
    if current_id:
        for idx, lbl in enumerate(labels):
            if options[lbl] == current_id:
                default_idx = idx
                break
    with st.sidebar:
        st.markdown(
            '<div class="sb-section-hdr"><span class="sb-section-dot"></span><span>Forged Agents</span></div>',
            unsafe_allow_html=True,
        )
        chosen_label = st.selectbox(
            "Active Agent Session",
            labels,
            index=default_idx,
            key=f"{key_prefix}_session_select",
            label_visibility="collapsed",
        )
        chosen_id = options[chosen_label]
        active = session_by_id.get(chosen_id, {})
        dot_cls = "" if active.get("grade") else " pending"
        grade_badge = f'<span class="sb-mini-grade">Grade {active["grade"]}</span>' if active.get("grade") else ""
        rate_txt = f'<span class="sb-mini-rate">{active["pass_rate"]:.0%}</span>' if active.get("pass_rate") is not None else ""
        st.markdown(
            f'<div class="sb-active-card">'
            f'  <div class="sb-active-left">'
            f'    <span class="sb-active-dot{dot_cls}"></span>'
            f'    <span class="sb-active-id">{chosen_id}</span>'
            f'    <span class="sb-active-status">· {active.get("status", "ready")}</span>'
            f'  </div>'
            f'  <div class="sb-active-right">{grade_badge}{rate_txt}</div>'
            f'</div>',
            unsafe_allow_html=True,
        )
        if chosen_id != current_id:
            if load_session_into_state(chosen_id):
                st.rerun()
        return chosen_id
