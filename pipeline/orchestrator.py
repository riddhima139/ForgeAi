"""
Pipeline Orchestrator – drives the full ForgeAI pipeline from brief to QualityReport.
Coordinates all 8 modules, manages progress callbacks, and persists state.
"""
from __future__ import annotations

import json
import logging
from typing import Callable, Dict, List, Optional, Tuple

from pipeline.state import (
    AgentArtifact,
    AgentSpec,
    EvalResults,
    EvalSuite,
    GroundabilityReport,
    PatchLog,
    QAPair,
    QualityReport,
)
from modules.intake_interviewer import IntakeInterviewer
from modules.groundability_guard import GroundabilityGuard
from modules.agent_generator import AgentGenerator
from modules.eval_generator import EvalGenerator
from modules.judge import Judge
from modules.critic_optimizer import CriticOptimizer
from modules.honest_reporting import HonestReporting
import storage.sqlite_store as db

logger = logging.getLogger(__name__)

ProgressCallback = Callable[[str], None]


class PipelineOrchestrator:
    """
    Full pipeline: brief → AgentSpec → GroundabilityReport →
    AgentArtifact → EvalSuite → (Judge → CriticOptimizer)* → QualityReport

    Usage (interactive, for Streamlit):
        orch = PipelineOrchestrator()
        # Step 1 – start intake
        question = orch.start_intake(brief, files)
        while question:
            question = orch.answer_intake(user_answer)
        # Step 2 – run the rest
        report = orch.run_pipeline(progress_cb=st.write)

    Usage (batch, for demos/tests):
        report = PipelineOrchestrator().run_batch(brief, files, qa_pairs, progress_cb)
    """

    def __init__(self) -> None:
        self._interviewer = IntakeInterviewer()
        self._guard = GroundabilityGuard()
        self._generator = AgentGenerator()
        self._eval_gen = EvalGenerator()
        self._judge = Judge()
        self._optimizer = CriticOptimizer()
        self._reporter = HonestReporting()

        # Pipeline state
        self._spec: Optional[AgentSpec] = None
        self._files: List[Tuple[str, bytes]] = []
        self._groundability: Optional[GroundabilityReport] = None
        self._artifact: Optional[AgentArtifact] = None
        self._eval_suite: Optional[EvalSuite] = None
        self._report: Optional[QualityReport] = None

    # ── Interactive API ───────────────────────────────────────────────────────

    def start_intake(
        self, brief: str, files: List[Tuple[str, bytes]]
    ) -> Optional[str]:
        """Begin intake. Returns first clarifying question or None."""
        self._files = files
        return self._interviewer.start(brief, files)

    def answer_intake(self, answer: str) -> Optional[str]:
        """Submit answer, get next question or None when complete."""
        return self._interviewer.submit_answer(answer)

    def compile_intake(self) -> AgentSpec:
        """Return the compiled AgentSpec after intake questions complete.
        If the spec hasn't been built yet (e.g. user skipped early), force-compile it."""
        if self._spec is None:
            self._spec = self._interviewer._force_compile()
        return self._spec

    def run_pipeline(
        self, progress_cb: Optional[ProgressCallback] = None
    ) -> QualityReport:
        """Run all post-intake stages. Call after intake is complete."""
        if self._spec is None:
            self._spec = self._interviewer.compile_spec()
        return self._run_from_spec(progress_cb)

    # ── Batch API ─────────────────────────────────────────────────────────────

    def run_batch(
        self,
        brief: str,
        files: List[Tuple[str, bytes]],
        qa_pairs: Optional[List[QAPair]] = None,
        progress_cb: Optional[ProgressCallback] = None,
    ) -> QualityReport:
        """Non-interactive: skip questions, run full pipeline."""
        self._files = files
        self._spec = self._interviewer.run_batch(brief, files, qa_pairs)
        return self._run_from_spec(progress_cb)

    # ── Core Pipeline ─────────────────────────────────────────────────────────

    def _run_from_spec(self, progress_cb: Optional[ProgressCallback]) -> QualityReport:
        def emit(msg: str) -> None:
            logger.info("[Pipeline] %s", msg)
            if progress_cb:
                progress_cb(msg)

        spec = self._spec
        assert spec is not None

        db.upsert_session(spec.session_id, spec.domain, "running")

        # Save original brief and uploaded documents
        self._persist_inputs(spec.session_id, spec.raw_brief, self._files)

        # ── Phase 1: Groundability Guard ────────────────────────────────────
        emit(f"📄 Ingesting {len(self._files)} document(s)…")
        total_chunks = self._guard.ingest_documents(
            self._files, spec, progress_cb=emit
        )
        emit(f"✅ {total_chunks} chunks stored in ChromaDB")

        emit("🔍 Checking groundability coverage…")
        self._groundability = self._guard.check(spec, progress_cb=emit)
        emit(
            f"Coverage: {self._groundability.coverage_score:.0%} "
            f"({'passed' if self._groundability.passed else 'WARNING: below threshold'})"
        )

        # ── Phase 2: Agent Generator ─────────────────────────────────────────
        emit("⚙️ Generating agent artifact…")
        self._artifact = self._generator.generate(spec, self._groundability)
        db.save_artifact(
            spec.session_id, self._artifact.version, self._artifact.model_dump_json()
        )
        emit(f"✅ Agent v{self._artifact.version} generated ({len(self._artifact.system_prompt)} char system prompt)")

        # ── Phase 3: Eval Generator ──────────────────────────────────────────
        emit("🧪 Generating evaluation test suite…")
        self._eval_suite = self._eval_gen.generate(spec, self._artifact)
        emit(f"✅ {self._eval_suite.count} test cases generated")

        # ── Phase 4: Initial Evaluation ──────────────────────────────────────
        emit("⚖️ Running initial evaluation (Judge)…")
        initial_results = self._judge.evaluate(
            self._eval_suite,
            self._artifact,
            iteration=0,
            progress_cb=lambda msg, i, t: emit(f"  [{i}/{t}] {msg}"),
        )
        db.save_eval_results(
            spec.session_id, 0, initial_results.model_dump_json(), initial_results.pass_rate
        )
        emit(
            f"Initial pass rate: {initial_results.pass_rate:.0%} "
            f"(correctness={initial_results.correctness_avg:.1f}, "
            f"grounding={initial_results.grounding_avg:.1f})"
        )

        # ── Phase 5: Critic-Optimizer ─────────────────────────────────────────
        emit("🔧 Starting Critic-Optimizer (up to 3 iterations)…")
        final_artifact, patch_log, all_results = self._optimizer.optimize(
            initial_results=initial_results,
            eval_suite=self._eval_suite,
            artifact=self._artifact,
            progress_cb=emit,
        )
        self._artifact = final_artifact
        db.save_artifact(
            spec.session_id, final_artifact.version, final_artifact.model_dump_json()
        )
        final_results = all_results[-1]
        db.save_eval_results(
            spec.session_id, final_results.iteration,
            final_results.model_dump_json(), final_results.pass_rate
        )
        emit(f"✅ Optimization complete. Final pass rate: {final_results.pass_rate:.0%}")

        # ── Phase 6: Quality Report ───────────────────────────────────────────
        emit("📊 Generating quality report…")
        self._report = self._reporter.generate(
            spec=spec,
            groundability=self._groundability,
            all_results=all_results,
            patch_log=patch_log,
            final_artifact=final_artifact,
        )
        db.save_report(spec.session_id, self._report.model_dump_json(), self._report.grade.value)
        db.upsert_session(spec.session_id, spec.domain, "complete")
        self._persist_scorecard(spec.session_id, self._report)
        emit(f"🎉 Done! Grade: {self._report.grade.value} ({self._report.final_pass_rate:.0%} pass rate)")

        return self._report

    @staticmethod
    def _persist_inputs(
        session_id: str, raw_brief: str, files: List[Tuple[str, bytes]]
    ) -> None:
        """Persist original brief and uploaded documents under data/<session_id>/."""
        import config
        from pathlib import Path
        try:
            session_dir = config.DATA_DIR / session_id
            docs_dir = session_dir / "uploaded_docs"
            docs_dir.mkdir(parents=True, exist_ok=True)
            (session_dir / "original_brief.txt").write_text(raw_brief or "", encoding="utf-8")
            for fname, raw_bytes in files:
                (docs_dir / Path(fname).name).write_bytes(raw_bytes)
        except Exception as exc:
            logger.warning("PipelineOrchestrator: could not persist inputs: %s", exc)

    @staticmethod
    def _persist_scorecard(session_id: str, report: QualityReport) -> None:
        """Persist final_scorecard.json under data/<session_id>/."""
        import config
        try:
            session_dir = config.DATA_DIR / session_id
            session_dir.mkdir(parents=True, exist_ok=True)
            scorecard = {
                "session_id": report.session_id,
                "domain": report.domain,
                "grade": report.grade.value,
                "initial_pass_rate": report.initial_pass_rate,
                "final_pass_rate": report.final_pass_rate,
                "iterations_run": report.iterations_run,
                "correctness_avg": report.final_eval_results.correctness_avg,
                "grounding_avg": report.final_eval_results.grounding_avg,
                "refusal_precision": report.final_eval_results.refusal_precision,
                "hallucination_rate": report.final_eval_results.hallucination_rate,
                "coverage_score": report.groundability_report.coverage_score,
                "category_scores": {
                    k: v.model_dump() for k, v in report.final_eval_results.category_scores.items()
                },
                "iteration_summaries": [s.model_dump() for s in report.iteration_summaries],
            }
            (session_dir / "final_scorecard.json").write_text(
                json.dumps(scorecard, indent=2), encoding="utf-8"
            )
        except Exception as exc:
            logger.warning("PipelineOrchestrator: could not persist scorecard: %s", exc)

    # ── Accessors ─────────────────────────────────────────────────────────────

    @property
    def spec(self) -> Optional[AgentSpec]:
        return self._spec

    @property
    def artifact(self) -> Optional[AgentArtifact]:
        return self._artifact

    @property
    def report(self) -> Optional[QualityReport]:
        return self._report

    @property
    def eval_suite(self) -> Optional[EvalSuite]:
        return self._eval_suite
