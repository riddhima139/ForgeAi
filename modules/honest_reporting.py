"""
Honest Reporting – assembles a comprehensive QualityReport from all pipeline artifacts.
Includes final agent definition, initial/final evaluation scores, iteration scorecards,
remaining failures with explanations, grounding & refusal metrics, and downloadable files.
"""
from __future__ import annotations

import logging
from collections import Counter
from typing import Any, Dict, List

import config
from llm.client import chat
from pipeline.state import (
    AgentArtifact,
    AgentSpec,
    EvalResults,
    GradeEnum,
    GroundabilityReport,
    IterationSummary,
    PatchLog,
    QualityReport,
)

logger = logging.getLogger(__name__)


def _assign_grade(pass_rate: float) -> GradeEnum:
    for grade, threshold in config.GRADE_BANDS.items():
        if pass_rate >= threshold:
            return GradeEnum(grade)
    return GradeEnum.F


class HonestReporting:
    """
    Usage:
        reporter = HonestReporting()
        report = reporter.generate(spec, groundability, all_results, patch_log, final_artifact)
    """

    def generate(
        self,
        spec: AgentSpec,
        groundability: GroundabilityReport,
        all_results: List[EvalResults],
        patch_log: PatchLog,
        final_artifact: AgentArtifact,
    ) -> QualityReport:
        if not all_results:
            raise ValueError("HonestReporting.generate requires at least one EvalResults entry.")

        initial_results = all_results[0]
        final_results = all_results[-1]
        grade = _assign_grade(final_results.pass_rate)

        iteration_summaries: List[IterationSummary] = []
        for results in all_results:
            patches_this_iter = [
                p for p in patch_log.patches if p.iteration == results.iteration
            ]
            iteration_summaries.append(
                IterationSummary(
                    iteration=results.iteration,
                    pass_rate=results.pass_rate,
                    correctness_avg=results.correctness_avg,
                    grounding_avg=results.grounding_avg,
                    refusal_precision=results.refusal_precision,
                    patches_applied=patches_this_iter,
                )
            )

        remaining_failures = self._extract_remaining_failures(final_results)
        known_limitations = self._extract_limitations(groundability, final_results, spec)

        executive_summary = self._generate_executive_summary(
            spec=spec,
            initial_results=initial_results,
            final_results=final_results,
            grade=grade,
            groundability=groundability,
            iterations_run=len(all_results),
            known_limitations=known_limitations,
        )

        report = QualityReport(
            session_id=spec.session_id,
            domain=spec.domain,
            grade=grade,
            initial_pass_rate=initial_results.pass_rate,
            final_pass_rate=final_results.pass_rate,
            iterations_run=len(all_results),
            iteration_summaries=iteration_summaries,
            initial_eval_results=initial_results,
            final_eval_results=final_results,
            groundability_report=groundability,
            final_artifact=final_artifact,
            patch_log=patch_log,
            remaining_failures=remaining_failures,
            known_limitations=known_limitations,
            executive_summary=executive_summary,
        )

        self._persist_reports(report)

        logger.info(
            "HonestReporting: grade=%s, initial=%.0f%%, final=%.0f%%, remaining_failures=%d",
            grade.value,
            initial_results.pass_rate * 100,
            final_results.pass_rate * 100,
            len(remaining_failures),
        )
        return report

    # ── Helpers ───────────────────────────────────────────────────────────────

    @staticmethod
    def _extract_remaining_failures(results: EvalResults) -> List[Dict[str, Any]]:
        failures: List[Dict[str, Any]] = []
        for s in results.failed_scores():
            reasons = [r for r in (s.correctness_rationale, s.grounding_rationale, s.refusal_rationale) if r]
            failures.append({
                "test_id": s.test_id,
                "category": s.category.value,
                "user_input": s.user_input,
                "failure_classes": [fc.value for fc in s.failure_classes],
                "correctness": s.correctness,
                "grounding": s.grounding,
                "refusal": s.refusal,
                "explanation": " | ".join(reasons) if reasons else "Score below threshold.",
            })
        return failures

    @staticmethod
    def _extract_limitations(
        groundability: GroundabilityReport,
        results: EvalResults,
        spec: AgentSpec,
    ) -> List[str]:
        limitations = []
        for item in groundability.uncovered_criteria:
            limitations.append(
                f"Limited coverage for: '{item.criterion}' "
                f"(similarity {item.max_similarity:.2f}). "
                "Agent may give uncertain answers on this topic."
            )
        all_failures = []
        for score in results.failed_scores():
            all_failures.extend(score.failure_classes)
        for fc, count in Counter(all_failures).most_common():
            if count >= 2:
                limitations.append(
                    f"Recurring {fc.value} failures ({count} tests). "
                    "Consider enriching the document set or reviewing the refusal policy."
                )
        return limitations

    @staticmethod
    def _generate_executive_summary(
        spec: AgentSpec,
        initial_results: EvalResults,
        final_results: EvalResults,
        grade: GradeEnum,
        groundability: GroundabilityReport,
        iterations_run: int,
        known_limitations: List[str],
    ) -> str:
        prompt = f"""You are writing the executive summary section of a quality report for an AI chatbot.

Domain: {spec.domain}
Agent Name: {spec.persona_name}
Final Grade: {grade.value}
Initial Pass Rate: {initial_results.pass_rate:.0%}
Final Pass Rate: {final_results.pass_rate:.0%}
Correctness Avg: {final_results.correctness_avg:.1f}/10
Grounding Avg: {final_results.grounding_avg:.1f}/10
Refusal Precision: {final_results.refusal_precision:.0%}
Hallucination Rate: {final_results.hallucination_rate:.0%}
Document Coverage: {groundability.coverage_score:.0%}
Optimization Iterations: {iterations_run}
Known Limitations: {', '.join(known_limitations[:3]) if known_limitations else 'None identified'}

Write a 3–4 sentence executive summary suitable for a business stakeholder.
Be honest about limitations. State the grade and what it means for deployment readiness.
Do not use bullet points. Write in professional prose."""

        try:
            response = chat(
                [{"role": "user", "content": prompt}],
                temperature=0.3,
                max_tokens=300,
            )
            return response["content"].strip()
        except Exception as exc:
            logger.warning("HonestReporting: executive summary LLM call failed: %s", exc)
            return (
                f"The {spec.domain} agent ({spec.persona_name}) achieved Grade {grade.value} "
                f"with a final pass rate of {final_results.pass_rate:.0%} "
                f"(up from {initial_results.pass_rate:.0%} initially) across {iterations_run} evaluation run(s). "
                f"Average correctness is {final_results.correctness_avg:.1f}/10, grounding is "
                f"{final_results.grounding_avg:.1f}/10, and refusal precision is {final_results.refusal_precision:.0%}."
            )

    @staticmethod
    def to_markdown(report: QualityReport) -> str:
        """Render a downloadable Markdown quality report."""
        gr = report.groundability_report
        er = report.final_eval_results
        lines = [
            f"# ForgeAI Quality Report — {report.domain}",
            f"- **Session ID:** `{report.session_id}`",
            f"- **Grade:** **{report.grade.value}**",
            f"- **Initial Pass Rate:** {report.initial_pass_rate:.0%}",
            f"- **Final Pass Rate:** {report.final_pass_rate:.0%}",
            f"- **Correctness Avg:** {er.correctness_avg:.2f}/10",
            f"- **Grounding Avg:** {er.grounding_avg:.2f}/10",
            f"- **Refusal Precision:** {er.refusal_precision:.0%}",
            f"- **Document Coverage:** {gr.coverage_score:.0%}",
            "",
            "## Executive Summary",
            report.executive_summary,
            "",
            "## Iteration Scorecards",
            "| Iteration | Pass Rate | Correctness | Grounding | Refusal Precision | Patches |",
            "|---:|---:|---:|---:|---:|---:|",
        ]
        for s in report.iteration_summaries:
            lines.append(
                f"| {s.iteration} | {s.pass_rate:.0%} | {s.correctness_avg:.2f} | "
                f"{s.grounding_avg:.2f} | {s.refusal_precision:.0%} | {len(s.patches_applied)} |"
            )
        if report.remaining_failures:
            lines.append("")
            lines.append("## Remaining Failures")
            for f in report.remaining_failures:
                lines.append(
                    f"- **{f['test_id']}** (`{f['category']}` · {', '.join(f['failure_classes'])}): "
                    f"{f['user_input']} — {f['explanation']}"
                )
        return "\n".join(lines)

    @staticmethod
    def _persist_reports(report: QualityReport) -> None:
        """Persist downloadable quality_report.json and quality_report.md."""
        try:
            session_dir = config.DATA_DIR / report.session_id
            session_dir.mkdir(parents=True, exist_ok=True)
            (session_dir / "quality_report.json").write_text(
                report.model_dump_json(indent=2), encoding="utf-8"
            )
            (session_dir / "quality_report.md").write_text(
                HonestReporting.to_markdown(report), encoding="utf-8"
            )
        except Exception as exc:
            logger.warning("HonestReporting: could not persist report files: %s", exc)
