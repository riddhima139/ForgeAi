"""
Groundability Guard – validates uploaded documents can support the agent spec.

Steps:
  1. ingest_documents() – chunk → embed → store in ChromaDB
  2. analyse_topics()   – LLM analyses chunk sample to identify supported /
                          unsupported topics and produce prevention rules
  3. check()           – per-criterion similarity check → GroundabilityReport

The GroundabilityReport includes:
  - Per-criterion coverage items (covered / uncovered)
  - LLM-identified TopicCoverage items (supported / unsupported)
  - prevention_rules: concrete sentences to inject into the agent's system prompt
    to prevent hallucination on gap topics
  - A coverage.json file persisted to data/<session_id>/coverage.json
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

from jinja2 import Environment, FileSystemLoader

import config
from llm.client import chat
from pipeline.state import (
    AgentSpec,
    CoverageItem,
    GroundabilityReport,
    TopicCoverage,
)
from vector_store import chroma_client as chroma
from vector_store.chunker import chunk_document, Chunk
from vector_store.embedder import embed_text

logger = logging.getLogger(__name__)

_jinja = Environment(
    loader=FileSystemLoader(str(config.PROMPTS_DIR)),
    trim_blocks=True,
    lstrip_blocks=True,
)

# Max chunks to send to LLM for topic analysis (cost/token control)
_MAX_ANALYSIS_CHUNKS = 40
# Hard cap on total chunks stored per session to prevent OOM on large PDFs
_MAX_TOTAL_CHUNKS = 120


class GroundabilityGuard:
    """
    Usage:
        guard = GroundabilityGuard()
        total_chunks = guard.ingest_documents(files, spec, progress_cb)
        report = guard.check(spec, progress_cb)      # includes topic analysis
    """

    # ── Ingestion ──────────────────────────────────────────────────────────────

    def ingest_documents(
        self,
        files: List[Tuple[str, bytes]],
        spec: AgentSpec,
        progress_cb: Optional[Callable[[str], None]] = None,
    ) -> int:
        """
        Parse → chunk → embed → store in ChromaDB.
        Returns total number of chunks stored.
        """
        col_name = chroma.collection_name(spec.domain, spec.session_id)
        all_chunks: List[Chunk] = []

        for filename, raw_bytes in files:
            if not raw_bytes:
                logger.warning("GroundabilityGuard: empty bytes for '%s', skipping", filename)
                continue
            if filename.lower().endswith(".csv"):
                try:
                    csv_dir = config.DATA_DIR / spec.session_id / "csv"
                    csv_dir.mkdir(parents=True, exist_ok=True)
                    (csv_dir / Path(filename).name).write_bytes(raw_bytes)
                except Exception as exc:
                    logger.warning("GroundabilityGuard: failed to save CSV '%s': %s", filename, exc)
            if progress_cb:
                progress_cb(f"Chunking {filename}…")
            try:
                chunks = chunk_document(
                    raw_bytes=raw_bytes,
                    filename=filename,
                    domain=spec.domain,
                    session_id=spec.session_id,
                )
            except Exception as exc:
                logger.error(
                    "GroundabilityGuard: chunk_document failed for '%s': %s", filename, exc
                )
                if progress_cb:
                    progress_cb(f"⚠ Could not parse '{filename}': {exc}")
                continue

            all_chunks.extend(chunks)
            logger.info(
                "GroundabilityGuard: %d chunks from '%s'", len(chunks), filename
            )
            if len(all_chunks) >= _MAX_TOTAL_CHUNKS:
                logger.warning(
                    "GroundabilityGuard: chunk cap %d reached, truncating remaining files",
                    _MAX_TOTAL_CHUNKS,
                )
                all_chunks = all_chunks[:_MAX_TOTAL_CHUNKS]
                break

        if not all_chunks:
            logger.warning(
                "GroundabilityGuard: no chunks extracted from %d file(s)", len(files)
            )
            return 0

        if progress_cb:
            progress_cb(
                f"Embedding {len(all_chunks)} chunks and storing in ChromaDB…"
            )

        try:
            chroma.add_chunks(col_name, all_chunks)
        except Exception as exc:
            logger.error("GroundabilityGuard: ChromaDB add_chunks failed: %s", exc)
            raise RuntimeError(f"Failed to store chunks in ChromaDB: {exc}") from exc

        logger.info(
            "GroundabilityGuard: stored %d chunks in collection '%s'",
            len(all_chunks), col_name,
        )
        return len(all_chunks)

    # ── LLM Topic Analysis ────────────────────────────────────────────────────

    def analyse_topics(
        self,
        spec: AgentSpec,
        progress_cb: Optional[Callable[[str], None]] = None,
    ) -> Tuple[List[TopicCoverage], List[TopicCoverage], List[str]]:
        """
        Ask LLM to identify supported and unsupported topics from the ingested chunks.
        Returns (supported_topics, unsupported_topics, prevention_rules).
        """
        col_name = chroma.collection_name(spec.domain, spec.session_id)
        total_chunks = chroma.collection_count(col_name)

        if total_chunks == 0:
            return [], [], []

        if progress_cb:
            progress_cb("Analysing document content for topic coverage…")

        # Sample representative chunks: query with broad terms
        sample_queries = (spec.success_criteria or [spec.domain])[:5]
        seen_ids: set = set()
        chunk_samples: List[Dict] = []

        for q in sample_queries:
            try:
                results = chroma.query(col_name, q, top_k=10, score_threshold=0.0)
                for r in results:
                    cid = r.get("id") or r.get("text", "")[:50]
                    if cid not in seen_ids:
                        seen_ids.add(cid)
                        chunk_samples.append({
                            "source_file": r.get("metadata", {}).get("source_file", "unknown"),
                            "chunk_index": r.get("metadata", {}).get("chunk_index", 0),
                            "text": r.get("text", ""),
                        })
            except Exception as exc:
                logger.warning("GroundabilityGuard.analyse_topics: query error: %s", exc)

        # Trim to budget
        chunk_samples = chunk_samples[:_MAX_ANALYSIS_CHUNKS]

        if not chunk_samples:
            logger.warning("GroundabilityGuard: no chunk samples for LLM analysis")
            return [], [], []

        try:
            tmpl = _jinja.get_template("groundability_analysis.j2")
            prompt = tmpl.render(
                domain=spec.domain,
                success_criteria=spec.success_criteria,
                out_of_scope=spec.out_of_scope,
                total_chunks=total_chunks,
                chunk_samples=chunk_samples,
            )
            response = chat(
                [{"role": "user", "content": prompt}],
                temperature=0.0,
                max_tokens=2048,
            )
        except Exception as exc:
            logger.error("GroundabilityGuard.analyse_topics: LLM call failed: %s", exc)
            return [], [], []

        return self._parse_topic_analysis(response["content"].strip())

    def _parse_topic_analysis(
        self, raw: str
    ) -> Tuple[List[TopicCoverage], List[TopicCoverage], List[str]]:
        """Parse LLM topic-analysis JSON response."""
        # Strip markdown fences
        raw = raw.strip()
        if raw.startswith("```"):
            lines = raw.split("\n")
            start = 1 if lines[0].startswith("```") else 0
            end = len(lines) - 1 if lines[-1].strip() == "```" else len(lines)
            raw = "\n".join(lines[start:end]).strip()

        try:
            data = json.loads(raw)
        except json.JSONDecodeError as e:
            logger.error("GroundabilityGuard: topic-analysis JSON parse failed: %s", e)
            return [], [], []

        supported: List[TopicCoverage] = []
        unsupported: List[TopicCoverage] = []

        for item in data.get("supported_topics", []):
            try:
                supported.append(TopicCoverage(**item))
            except Exception:
                pass

        for item in data.get("unsupported_topics", []):
            try:
                unsupported.append(TopicCoverage(**item))
            except Exception:
                pass

        prevention_rules: List[str] = data.get("prevention_rules", [])

        logger.info(
            "GroundabilityGuard: topic analysis – %d supported, %d unsupported topics",
            len(supported), len(unsupported),
        )
        return supported, unsupported, prevention_rules

    # ── Coverage Check ────────────────────────────────────────────────────────

    def check(
        self,
        spec: AgentSpec,
        progress_cb: Optional[Callable[[str], None]] = None,
    ) -> GroundabilityReport:
        """
        Full check: per-criterion similarity check + LLM topic analysis.
        Returns a GroundabilityReport including prevention rules for the system prompt.
        """
        col_name = chroma.collection_name(spec.domain, spec.session_id)
        total_chunks = chroma.collection_count(col_name)

        if total_chunks == 0:
            return GroundabilityReport(
                session_id=spec.session_id,
                coverage_score=0.0,
                total_chunks=0,
                total_documents=0,
                collection_name=col_name,
                warnings=[
                    "No documents were ingested. Upload documents to enable grounding."
                ],
                passed=False,
            )

        # ── Per-criterion similarity check ────────────────────────────────────
        covered: List[CoverageItem] = []
        uncovered: List[CoverageItem] = []

        for criterion in spec.success_criteria:
            if progress_cb:
                progress_cb(f"Checking coverage: {criterion[:60]}…")

            try:
                results = chroma.query(
                    col_name=col_name,
                    query_text=criterion,
                    top_k=5,
                    score_threshold=0.0,
                )
            except Exception as exc:
                logger.error(
                    "GroundabilityGuard.check: query failed for criterion '%s': %s",
                    criterion, exc,
                )
                results = []

            if results:
                max_score = max(r["score"] for r in results)
                top_preview = results[0]["text"][:200]
            else:
                max_score = 0.0
                top_preview = ""

            is_covered = max_score >= config.COVERAGE_SIMILARITY_THRESHOLD
            item = CoverageItem(
                criterion=criterion,
                covered=is_covered,
                max_similarity=round(max_score, 4),
                top_chunk_preview=top_preview,
            )
            if is_covered:
                covered.append(item)
            else:
                uncovered.append(item)

        total_criteria = len(spec.success_criteria)
        coverage_score = len(covered) / total_criteria if total_criteria > 0 else 0.0
        passed = coverage_score >= config.GROUNDABILITY_THRESHOLD

        # ── LLM Topic Analysis ────────────────────────────────────────────────
        supported_topics, unsupported_topics, prevention_rules = self.analyse_topics(
            spec, progress_cb=progress_cb
        )

        # ── Warnings ─────────────────────────────────────────────────────────
        warnings: List[str] = []
        if not passed:
            warnings.append(
                f"Coverage {coverage_score:.0%} is below the "
                f"{config.GROUNDABILITY_THRESHOLD:.0%} threshold. "
                "Consider uploading more documents covering: "
                + ", ".join(c.criterion for c in uncovered[:3])
            )
        for item in uncovered:
            warnings.append(
                f"Low coverage ({item.max_similarity:.2f}) for: '{item.criterion}'"
            )
        for ut in unsupported_topics:
            warnings.append(
                f"Gap topic '{ut.topic}': {ut.gap_description[:100]}"
            )

        # ── Count distinct source documents ───────────────────────────────────
        try:
            all_results = chroma.query(col_name, ".", top_k=min(total_chunks, 1000))
            distinct_docs = len(
                {r["metadata"].get("source_file", "") for r in all_results}
            )
        except Exception:
            distinct_docs = 0

        report = GroundabilityReport(
            session_id=spec.session_id,
            coverage_score=round(coverage_score, 4),
            covered_criteria=covered,
            uncovered_criteria=uncovered,
            supported_topics=supported_topics,
            unsupported_topics=unsupported_topics,
            total_chunks=total_chunks,
            total_documents=distinct_docs,
            collection_name=col_name,
            warnings=warnings,
            prevention_rules=prevention_rules,
            passed=passed,
        )

        # Persist coverage report
        self._persist_coverage(spec.session_id, report)

        logger.info(
            "GroundabilityGuard: coverage=%.0f%%, passed=%s, "
            "%d supported/%d unsupported topics, %d prevention rules",
            coverage_score * 100, passed,
            len(supported_topics), len(unsupported_topics), len(prevention_rules),
        )
        return report

    # ── Persistence ───────────────────────────────────────────────────────────

    @staticmethod
    def _persist_coverage(session_id: str, report: GroundabilityReport) -> None:
        """Write coverage.json to data/<session_id>/coverage.json."""
        try:
            session_dir = config.DATA_DIR / session_id
            session_dir.mkdir(parents=True, exist_ok=True)
            coverage_path = session_dir / "coverage.json"
            coverage_path.write_text(
                report.model_dump_json(indent=2), encoding="utf-8"
            )
            logger.info("GroundabilityGuard: coverage.json saved → %s", coverage_path)
        except Exception as exc:
            logger.warning(
                "GroundabilityGuard: could not persist coverage.json: %s", exc
            )
