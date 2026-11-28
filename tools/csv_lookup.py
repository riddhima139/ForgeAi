"""CSV Lookup Tool – searches and filters uploaded CSV files for a session."""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

import pandas as pd

import config

logger = logging.getLogger(__name__)


class CsvLookupTool:
    name = "csv_lookup"
    description = (
        "Looks up and filters rows from uploaded CSV files for the active session. "
        "Useful for exact tabular lookups, filtering by column, or checking structured records."
    )
    parameters = {
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "Search term or value to match across rows (case-insensitive).",
            },
            "filename": {
                "type": "string",
                "description": "Optional CSV filename to search (e.g. 'catalog.csv'). Searches all session CSVs if omitted.",
            },
            "column": {
                "type": "string",
                "description": "Optional column name to restrict the search to.",
            },
            "max_rows": {
                "type": "integer",
                "description": "Maximum number of matching rows to return (default 10).",
            },
        },
        "required": ["query"],
    }

    def run(self, arguments: dict) -> str:
        query = str(arguments.get("query", "")).strip()
        if not query:
            return "[csv_lookup error] 'query' parameter is required."

        filename: Optional[str] = arguments.get("filename")
        column: Optional[str] = arguments.get("column")
        session_id: Optional[str] = arguments.get("session_id")
        max_rows = int(arguments.get("max_rows", 10))

        csv_files = self._find_csv_files(session_id, filename)
        if not csv_files:
            return "No CSV files are available for lookup in this session."

        matches_out = []
        q_lower = query.lower()

        for path in csv_files:
            try:
                df = pd.read_csv(path)
            except Exception as exc:
                logger.warning("CsvLookupTool: failed to read '%s': %s", path, exc)
                continue

            if df.empty:
                continue

            if column and column in df.columns:
                mask = df[column].astype(str).str.lower().str.contains(q_lower, na=False, regex=False)
            else:
                mask = df.apply(
                    lambda row: row.astype(str).str.lower().str.contains(q_lower, na=False, regex=False).any(),
                    axis=1,
                )

            matched = df[mask].head(max_rows)
            if not matched.empty:
                matches_out.append(f"File: {path.name} ({len(matched)} match(es)):")
                for idx, row in matched.iterrows():
                    pairs = ", ".join(f"{col}={val}" for col, val in row.items() if pd.notna(val))
                    matches_out.append(f"  Row {idx + 1}: {pairs}")

        if not matches_out:
            return f"No rows matching '{query}' found in uploaded CSV files."
        return "\n".join(matches_out)

    @staticmethod
    def _find_csv_files(session_id: Optional[str], filename: Optional[str]) -> list[Path]:
        search_dirs: list[Path] = []
        if session_id:
            search_dirs.append(config.DATA_DIR / session_id / "csv")
        else:
            # Fallback: scan any session csv dirs
            if config.DATA_DIR.exists():
                for child in config.DATA_DIR.iterdir():
                    csv_dir = child / "csv"
                    if csv_dir.is_dir():
                        search_dirs.append(csv_dir)

        found: list[Path] = []
        for d in search_dirs:
            if not d.exists():
                continue
            for p in sorted(d.glob("*.csv")):
                if filename and p.name.lower() != filename.lower():
                    continue
                found.append(p)
        return found

    def openai_schema(self) -> dict:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }
