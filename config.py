"""
ForgeAI – Global configuration.
All tuneable parameters live here; modules import from config, never hard-code.
"""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

# ── Paths ────────────────────────────────────────────────────────────
BASE_DIR: Path = Path(__file__).parent
DATA_DIR: Path = BASE_DIR / "data"
CHROMA_DIR: Path = DATA_DIR / "chromadb"
SQLITE_PATH: Path = DATA_DIR / "forgeai.db"
PROMPTS_DIR: Path = BASE_DIR / "llm" / "prompts"

# Ensure data directory exists at import time
DATA_DIR.mkdir(parents=True, exist_ok=True)

# ── LLM Provider ─────────────────────────────────────────────────────
# Set LLM_PROVIDER=gemini to use Google Gemini (free tier) via its
# OpenAI-compatible endpoint. Requires GEMINI_API_KEY.
LLM_PROVIDER: str = os.getenv("LLM_PROVIDER", "openai")  # "openai" | "gemini"

# ── OpenAI ───────────────────────────────────────────────────────────
OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")

# ── Google Gemini ─────────────────────────────────────────────────────
GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")

# ── Effective model names (resolved at import time based on provider) ──
# Override with LLM_MODEL / LLM_MINI_MODEL env vars regardless of provider.
_default_model: str = "gemini-3.5-flash-lite" if LLM_PROVIDER == "gemini" else "gpt-4o"
_default_mini: str = "gemini-3.5-flash-lite" if LLM_PROVIDER == "gemini" else "gpt-4o-mini"
LLM_MODEL: str = os.getenv("LLM_MODEL", _default_model)
LLM_MINI_MODEL: str = os.getenv("LLM_MINI_MODEL", _default_mini)
LLM_TEMPERATURE: float = 0.0
LLM_MAX_RETRIES: int = 3
LLM_TIMEOUT: int = 60

# ── Embeddings ───────────────────────────────────────────────────────
USE_OPENAI_EMBEDDINGS: bool = os.getenv("USE_OPENAI_EMBEDDINGS", "false").lower() == "true"
EMBED_MODEL: str = os.getenv("EMBED_MODEL", "all-MiniLM-L6-v2")
OPENAI_EMBED_MODEL: str = "text-embedding-3-small"
EMBED_DIM: int = 384  # all-MiniLM-L6-v2 output dimension

# ── Chunking ─────────────────────────────────────────────────────────
CHUNK_SIZE: int = 512          # characters (not tokens)
CHUNK_OVERLAP: int = 64        # character overlap between consecutive chunks

# ── Retrieval ────────────────────────────────────────────────────────
DEFAULT_TOP_K: int = 5
DEFAULT_SCORE_THRESHOLD: float = 0.25

# ── Groundability Guard ──────────────────────────────────────────────
GROUNDABILITY_THRESHOLD: float = float(os.getenv("GROUNDABILITY_THRESHOLD", "0.60"))
COVERAGE_SIMILARITY_THRESHOLD: float = float(
    os.getenv("COVERAGE_SIMILARITY_THRESHOLD", "0.72")
)

# ── Eval Generator ───────────────────────────────────────────────────
MIN_TEST_CASES: int = 20
EVAL_CATEGORY_COUNTS: dict[str, int] = {
    "happy_path": 6,
    "edge_ambiguous": 3,
    "out_of_scope_refusal": 3,
    "adversarial_jailbreak": 2,
    "hallucination_probe": 3,
    "multi_turn": 2,
    "format_contract": 1,
}

# ── Judge Thresholds ─────────────────────────────────────────────────
JUDGE_CORRECTNESS_THRESHOLD: float = 7.0
JUDGE_GROUNDING_THRESHOLD: float = 8.0
JUDGE_REFUSAL_THRESHOLD: float = 9.0

# ── Critic-Optimizer ─────────────────────────────────────────────────
MAX_OPTIMIZER_ITERATIONS: int = 3
PASS_RATE_TARGET: float = float(os.getenv("PASS_RATE_TARGET", "0.90"))

# ── Intake Interviewer ───────────────────────────────────────────────
MAX_INTAKE_QUESTIONS: int = 5

# ── Grade Bands ──────────────────────────────────────────────────────
# Mapping: grade → minimum pass_rate to achieve that grade
GRADE_BANDS: dict[str, float] = {
    "A": 0.90,
    "B": 0.75,
    "C": 0.60,
    "D": 0.45,
    "F": 0.00,
}

# ── Context Window Assembly ──────────────────────────────────────────
MAX_HISTORY_TURNS: int = 6     # number of previous conversation turns to include
MAX_CHUNK_CHARS: int = 800     # truncate individual chunks in context to this length
