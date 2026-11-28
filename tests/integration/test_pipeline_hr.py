"""
Integration test – runs the full pipeline on the HR demo documents.
Requires OPENAI_API_KEY to be set.  Skipped in CI if not available.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

import pytest

pytestmark = pytest.mark.skipif(
    not os.getenv("OPENAI_API_KEY"),
    reason="OPENAI_API_KEY not set – skipping live integration test",
)


def test_hr_pipeline_end_to_end():
    """Full pipeline on HR demo: should produce a valid QualityReport."""
    from pipeline.orchestrator import PipelineOrchestrator
    from pipeline.state import QualityReport, GradeEnum

    # Use the same synthetic docs as the demo
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "demos", "hr"))
    from run_demo import EMPLOYEE_HANDBOOK, LEAVE_POLICY_ADDENDUM, CODE_OF_CONDUCT

    brief = "Build a chatbot for Acme Corp employees to ask about leave policies, expense reimbursement, remote work rules, and disciplinary procedures. It must refuse legal and medical advice."
    files = [
        ("employee_handbook.txt", EMPLOYEE_HANDBOOK),
        ("leave_policy_addendum.txt", LEAVE_POLICY_ADDENDUM),
        ("code_of_conduct.txt", CODE_OF_CONDUCT),
    ]

    orch = PipelineOrchestrator()
    report = orch.run_batch(brief, files, qa_pairs=None)

    assert isinstance(report, QualityReport)
    assert report.session_id
    assert report.domain
    assert report.grade in list(GradeEnum)
    assert 0.0 <= report.final_pass_rate <= 1.0
    assert report.final_eval_results.scores
    assert len(report.final_eval_results.scores) >= 20
    assert report.final_eval_results.category_scores
    assert report.groundability_report.total_chunks > 0
    assert report.final_artifact.system_prompt
    assert report.executive_summary
    # HR demo should achieve at minimum grade B
    assert report.final_pass_rate >= 0.60, (
        f"HR demo pass rate {report.final_pass_rate:.0%} is below minimum acceptable (60%)"
    )


def test_hr_pipeline_spec_completeness():
    """Intake interviewer should produce a spec with all required fields."""
    from modules.intake_interviewer import IntakeInterviewer
    from pipeline.state import AgentSpec

    brief = "Build a chatbot for Acme Corp employees to ask about leave policies and expense reimbursement."
    interviewer = IntakeInterviewer()
    spec = interviewer.run_batch(brief, [("handbook.txt", b"Annual leave is 20 days per year. Expenses under $100 require receipts.")])

    assert isinstance(spec, AgentSpec)
    assert spec.domain
    assert spec.persona_name
    assert spec.refusal_policy
    assert len(spec.success_criteria) >= 2


def test_hr_eval_suite_minimum_cases():
    """Eval generator must produce at least 20 test cases."""
    pytest.skip("Requires full pipeline – covered in test_hr_pipeline_end_to_end")
