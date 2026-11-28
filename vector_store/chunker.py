"""
Document chunker – converts raw PDF/text bytes into overlapping text chunks
with rich metadata, ready for embedding.
"""
from __future__ import annotations

import io
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

import config


@dataclass
class Chunk:
    chunk_id: str
    text: str
    source_file: str
    page_number: int
    section_heading: str
    char_start: int
    char_end: int
    chunk_index: int
    domain: str
    session_id: str


def _extract_text_from_pdf(raw_bytes: bytes, filename: str) -> List[dict]:
    """Extract per-page text using PyMuPDF, returning list of page dicts."""
    try:
        import pymupdf as fitz  # preferred import (newer pymupdf)
    except ImportError:
        import fitz  # PyMuPDF legacy import

    pages = []
    with fitz.open(stream=raw_bytes, filetype="pdf") as doc:
        for page_num, page in enumerate(doc, start=1):
            text = page.get_text("text")
            heading = ""
            # Attempt to find a bold/large span as a section heading
            for block in page.get_text("dict").get("blocks", []):
                for line in block.get("lines", []):
                    for span in line.get("spans", []):
                        if span.get("flags", 0) & 16 or span.get("size", 0) > 13:
                            heading = span.get("text", "").strip()[:120]
                            break
                    if heading:
                        break
                if heading:
                    break
            pages.append({"page": page_num, "text": text, "heading": heading})
    return pages


def _extract_text_from_txt(raw_bytes: bytes, filename: str) -> List[dict]:
    text = raw_bytes.decode("utf-8", errors="replace")
    return [{"page": 1, "text": text, "heading": ""}]


def _extract_text_from_csv(raw_bytes: bytes, filename: str) -> List[dict]:
    """Parse CSV via Pandas into readable key-value row lines for clean RAG retrieval."""
    import pandas as pd

    df = pd.read_csv(io.BytesIO(raw_bytes))
    if df.empty:
        return []
    lines = []
    for idx, row in df.iterrows():
        parts = [f"{col}: {row[col]}" for col in df.columns if pd.notna(row[col])]
        lines.append(f"Row {idx + 1} | " + " | ".join(parts))
    return [{"page": 1, "text": "\n".join(lines), "heading": f"CSV Table: {filename}"}]


def _split_text(text: str, chunk_size: int, overlap: int) -> List[tuple[int, int]]:
    """
    Return (start, end) char offsets for non-overlapping windows.
    Tries to split on paragraph/sentence boundaries within ±50 chars of target.
    """
    spans = []
    start = 0
    length = len(text)
    while start < length:
        end = min(start + chunk_size, length)
        # Try to snap to a newline or period within tolerance
        if end < length:
            snap_end = min(end + 50, length)
            snap_start = max(start + chunk_size - 50, start + 1)
            snap = text.rfind("\n", snap_start, snap_end)
            if snap == -1:
                snap = text.rfind(". ", snap_start, snap_end)
            if snap != -1:
                end = min(snap + 1, length)
        spans.append((start, end))
        if end >= length:
            break
        start = max(start + 1, end - overlap)
    return spans


def chunk_document(
    raw_bytes: bytes,
    filename: str,
    domain: str,
    session_id: str,
    chunk_size: int = config.CHUNK_SIZE,
    overlap: int = config.CHUNK_OVERLAP,
) -> List[Chunk]:
    """
    Parse a PDF or plain-text document and return a flat list of Chunk objects.
    """
    lower = filename.lower()
    if lower.endswith(".pdf"):
        pages = _extract_text_from_pdf(raw_bytes, filename)
    elif lower.endswith(".csv"):
        pages = _extract_text_from_csv(raw_bytes, filename)
    else:
        pages = _extract_text_from_txt(raw_bytes, filename)

    chunks: List[Chunk] = []
    global_index = 0

    for page_info in pages:
        page_num: int = page_info["page"]
        text: str = page_info["text"].strip()
        heading: str = page_info["heading"]

        if not text:
            continue

        spans = _split_text(text, chunk_size, overlap)
        for char_start, char_end in spans:
            fragment = text[char_start:char_end].strip()
            if not fragment:
                continue
            chunks.append(
                Chunk(
                    chunk_id=uuid.uuid4().hex,
                    text=fragment,
                    source_file=filename,
                    page_number=page_num,
                    section_heading=heading,
                    char_start=char_start,
                    char_end=char_end,
                    chunk_index=global_index,
                    domain=domain,
                    session_id=session_id,
                )
            )
            global_index += 1

    return chunks
