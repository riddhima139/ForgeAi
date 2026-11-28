"""
SQLite-backed session and artifact store.
Keeps structured state across pipeline stages and app restarts.
"""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Generator, List, Optional

import config


# ── Schema DDL ────────────────────────────────────────────────────────────────

_DDL = """
CREATE TABLE IF NOT EXISTS sessions (
    session_id   TEXT PRIMARY KEY,
    domain       TEXT NOT NULL,
    status       TEXT NOT NULL DEFAULT 'running',
    created_at   TEXT NOT NULL,
    updated_at   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS agent_artifacts (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id   TEXT NOT NULL,
    version      INTEGER NOT NULL,
    artifact_json TEXT NOT NULL,
    created_at   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS eval_results (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id   TEXT NOT NULL,
    iteration    INTEGER NOT NULL,
    results_json TEXT NOT NULL,
    pass_rate    REAL NOT NULL,
    created_at   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS patch_logs (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id      TEXT NOT NULL,
    iteration       INTEGER NOT NULL,
    failure_class   TEXT NOT NULL,
    patch_description TEXT NOT NULL,
    created_at      TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS quality_reports (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id   TEXT NOT NULL,
    report_json  TEXT NOT NULL,
    grade        TEXT NOT NULL,
    created_at   TEXT NOT NULL
);
"""


@contextmanager
def _conn() -> Generator[sqlite3.Connection, None, None]:
    """Yield a SQLite connection."""
    db_path = config.SQLITE_PATH
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(db_path), check_same_thread=False)
    con.row_factory = sqlite3.Row
    try:
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()


def init_db() -> None:
    """Create all tables if they don't exist and ensure WAL mode is enabled."""
    with _conn() as con:
        con.execute("PRAGMA journal_mode=WAL")
        con.executescript(_DDL)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


# ── Sessions ──────────────────────────────────────────────────────────────────

def upsert_session(session_id: str, domain: str, status: str = "running") -> None:
    now = _now()
    with _conn() as con:
        con.execute(
            """
            INSERT INTO sessions (session_id, domain, status, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(session_id) DO UPDATE SET status=excluded.status, updated_at=excluded.updated_at
            """,
            (session_id, domain, status, now, now),
        )


def get_session(session_id: str) -> Optional[Dict[str, Any]]:
    with _conn() as con:
        row = con.execute(
            "SELECT * FROM sessions WHERE session_id=?", (session_id,)
        ).fetchone()
    return dict(row) if row else None


def list_sessions() -> List[Dict[str, Any]]:
    with _conn() as con:
        rows = con.execute(
            "SELECT * FROM sessions ORDER BY created_at DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def list_sessions_overview() -> List[Dict[str, Any]]:
    """Return all sessions with latest grade, pass_rate, and artifact presence in one query."""
    with _conn() as con:
        rows = con.execute(
            """
            SELECT
                s.session_id,
                s.domain,
                s.status,
                s.created_at,
                s.updated_at,
                qr.grade AS latest_grade,
                qr.report_json AS latest_report_json,
                EXISTS(
                    SELECT 1 FROM agent_artifacts aa WHERE aa.session_id = s.session_id
                ) AS has_artifact
            FROM sessions s
            LEFT JOIN quality_reports qr
              ON qr.id = (
                  SELECT MAX(id) FROM quality_reports q2 WHERE q2.session_id = s.session_id
              )
            ORDER BY s.created_at DESC
            """
        ).fetchall()
    return [dict(r) for r in rows]


# ── Agent Artifacts ───────────────────────────────────────────────────────────

def save_artifact(session_id: str, version: int, artifact_json: str) -> None:
    with _conn() as con:
        con.execute(
            "INSERT INTO agent_artifacts (session_id, version, artifact_json, created_at) VALUES (?,?,?,?)",
            (session_id, version, artifact_json, _now()),
        )


def get_latest_artifact(session_id: str) -> Optional[str]:
    with _conn() as con:
        row = con.execute(
            "SELECT artifact_json FROM agent_artifacts WHERE session_id=? ORDER BY version DESC LIMIT 1",
            (session_id,),
        ).fetchone()
    return row["artifact_json"] if row else None


# ── Eval Results ──────────────────────────────────────────────────────────────

def save_eval_results(session_id: str, iteration: int, results_json: str, pass_rate: float) -> None:
    with _conn() as con:
        con.execute(
            "INSERT INTO eval_results (session_id, iteration, results_json, pass_rate, created_at) VALUES (?,?,?,?,?)",
            (session_id, iteration, results_json, pass_rate, _now()),
        )


def get_eval_history(session_id: str) -> List[Dict[str, Any]]:
    with _conn() as con:
        rows = con.execute(
            "SELECT iteration, pass_rate, created_at FROM eval_results WHERE session_id=? ORDER BY iteration",
            (session_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def get_eval_results(session_id: str, iteration: int) -> Optional[str]:
    with _conn() as con:
        row = con.execute(
            "SELECT results_json FROM eval_results WHERE session_id=? AND iteration=? ORDER BY id DESC LIMIT 1",
            (session_id, iteration),
        ).fetchone()
    return row["results_json"] if row else None


# ── Patch Logs ────────────────────────────────────────────────────────────────

def save_patch(session_id: str, iteration: int, failure_class: str, patch_description: str) -> None:
    with _conn() as con:
        con.execute(
            "INSERT INTO patch_logs (session_id, iteration, failure_class, patch_description, created_at) VALUES (?,?,?,?,?)",
            (session_id, iteration, failure_class, patch_description, _now()),
        )


# ── Quality Reports ───────────────────────────────────────────────────────────

def save_report(session_id: str, report_json: str, grade: str) -> None:
    with _conn() as con:
        con.execute(
            "INSERT INTO quality_reports (session_id, report_json, grade, created_at) VALUES (?,?,?,?)",
            (session_id, report_json, grade, _now()),
        )


def get_report(session_id: str) -> Optional[str]:
    with _conn() as con:
        row = con.execute(
            "SELECT report_json FROM quality_reports WHERE session_id=? ORDER BY id DESC LIMIT 1",
            (session_id,),
        ).fetchone()
    return row["report_json"] if row else None


# Initialise on import
init_db()
