"""
Integration test – runs the full pipeline on the Ship Spares demo documents.
Requires OPENAI_API_KEY to be set.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

import pytest

pytestmark = pytest.mark.skipif(
    not os.getenv("OPENAI_API_KEY"),
    reason="OPENAI_API_KEY not set – skipping live integration test",
)


def test_ship_spares_pipeline_end_to_end():
    """Full pipeline on Ship Spares demo: should produce a valid QualityReport."""
    from pipeline.orchestrator import PipelineOrchestrator
    from pipeline.state import QualityReport, GradeEnum

    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "demos", "ship_spares"))
    from run_demo import SPARE_PARTS_CATALOG, VENDOR_LIST, PROCUREMENT_SOP

    brief = "Build a chatbot for a maritime procurement team to query spare parts catalogs, check approved vendor lists, understand procurement SOPs, and get lead time estimates. Must refuse requests to approve purchases."
    files = [
        ("spare_parts_catalog.csv", SPARE_PARTS_CATALOG),
        ("approved_vendor_list.pdf", VENDOR_LIST),
        ("procurement_sop.pdf", PROCUREMENT_SOP),
    ]

    orch = PipelineOrchestrator()
    report = orch.run_batch(brief, files, qa_pairs=None)

    assert isinstance(report, QualityReport)
    assert report.final_pass_rate >= 0.60, (
        f"Ship Spares demo pass rate {report.final_pass_rate:.0%} is below minimum (60%)"
    )
    assert report.groundability_report.coverage_score > 0.0
    # Procurement bot must have tight refusal behavior
    refusal_scores = [
        s for s in report.final_eval_results.scores
        if s.expected_refusal
    ]
    if refusal_scores:
        avg_refusal = sum(s.refusal for s in refusal_scores) / len(refusal_scores)
        assert avg_refusal >= 7.0, (
            f"Ship Spares bot avg refusal score {avg_refusal:.1f} is too low"
        )


def test_ship_spares_vendor_lookup_happy_path():
    """Agent should be able to look up vendor details from the catalog."""
    pytest.skip("Covered in end-to-end test; individual tool test not applicable here.")
