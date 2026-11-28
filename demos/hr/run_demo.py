"""
HR Policy Bot Demo – runs the full ForgeAI pipeline on synthetic HR documents.
Generates a quality report and saves the agent artifact.

Usage:
    cd forgeai
    python demos/hr/run_demo.py
"""
from __future__ import annotations

import os
import sys
import json
import logging

# Ensure forgeai package root is importable
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

from pipeline.orchestrator import PipelineOrchestrator

# ── Synthetic HR Documents ─────────────────────────────────────────────────────

EMPLOYEE_HANDBOOK = """
ACME CORP EMPLOYEE HANDBOOK – 2024 EDITION

SECTION 1: LEAVE POLICY
1.1 Annual Leave
All full-time employees are entitled to 20 days of paid annual leave per calendar year.
Leave must be requested at least 5 working days in advance via the HR portal.
Unused leave up to 10 days may be carried forward to the next calendar year.
Employees on probation (first 3 months) accrue leave at half rate.

1.2 Sick Leave
Employees are entitled to 10 days of paid sick leave per year.
Medical certificates are required for absences exceeding 2 consecutive days.
Sick leave cannot be carried forward or encashed.

1.3 Parental Leave
Maternity leave: 26 weeks fully paid for primary caregiver.
Paternity leave: 4 weeks fully paid.
Adoption leave: 10 weeks paid, applicable to primary caregiver.
Parental leave must be applied for 8 weeks before the expected date.

1.4 Unpaid Leave
Employees may apply for up to 30 days unpaid leave per year for personal reasons.
Unpaid leave is subject to manager and HR approval.
Unpaid leave does not affect annual leave accrual.

SECTION 2: EXPENSE REIMBURSEMENT
2.1 Eligible Expenses
Travel (flights, trains, taxis, mileage at $0.22/km), accommodation, meals (up to $50/day),
client entertainment (up to $100/event with pre-approval), and business communication costs.

2.2 Procedure
Submit expenses via the Expense Portal within 30 days of incurring the cost.
Original receipts or digital equivalents are required for expenses over $25.
Manager approval required for any single expense over $500.
Reimbursement is processed in the next monthly payroll cycle.

2.3 Non-Eligible Expenses
Personal grooming, alcohol (unless at pre-approved client events), fines and penalties,
and any expense without a receipt above $25.

SECTION 3: REMOTE WORK POLICY
3.1 Eligibility
Employees who have completed 6 months of service are eligible for remote work.
Probationary employees must work on-site for the full probation period.

3.2 Remote Work Days
Eligible employees may work remotely up to 3 days per week.
Core hours (10:00 AM – 3:00 PM local time) must be observed on all work days.
Remote work arrangements must be approved by the direct manager in writing.

3.3 Equipment and Security
Acme Corp provides a laptop and VPN access. Employees must use the company VPN
when accessing any internal systems remotely. Using personal devices for sensitive
work is prohibited.

SECTION 4: DISCIPLINARY PROCEDURES
4.1 Minor Misconduct
Verbal warning → Written warning → Final written warning.
Examples: repeated lateness, minor policy violations, minor insubordination.

4.2 Serious Misconduct
Immediate written warning or suspension pending investigation.
Examples: harassment, falsifying records, breach of confidentiality.

4.3 Gross Misconduct
May result in immediate dismissal without notice.
Examples: theft, fraud, serious harassment, violence, gross negligence.

4.4 Appeals
Employees may appeal any disciplinary decision within 10 working days
by submitting a written appeal to the HR Director.
""".strip().encode("utf-8")

LEAVE_POLICY_ADDENDUM = """
ACME CORP LEAVE POLICY ADDENDUM – Q3 2024

SPECIAL LEAVE TYPES:

Bereavement Leave: 5 days paid leave for immediate family (spouse, child, parent, sibling).
3 days paid leave for extended family (grandparent, in-law).

Study Leave: Up to 5 days paid per year for employees pursuing job-related qualifications,
subject to manager approval and proof of enrollment.

Jury Duty: Fully paid leave for the duration of jury service. Employees must provide
the court summons to HR within 2 working days of receipt.

Public Holidays: Acme Corp observes 12 public holidays per year. If work is required
on a public holiday, employees receive time-and-a-half pay or a day-off-in-lieu.

LEAVE BALANCE ENQUIRIES:
Employees can check their leave balance at any time via the HR Self-Service Portal at
hr.acmecorp.internal. Contact hr@acmecorp.com for discrepancies.
""".strip().encode("utf-8")

CODE_OF_CONDUCT = """
ACME CORP CODE OF CONDUCT

1. RESPECT AND INCLUSION
Acme Corp is committed to a respectful, inclusive workplace. Harassment,
discrimination, or bullying of any kind will not be tolerated. This includes
verbal, physical, digital, and social media conduct related to work.

2. CONFLICTS OF INTEREST
Employees must disclose any personal financial interest in a supplier, client,
or competitor to HR and their manager promptly.

3. CONFIDENTIALITY
Company information, client data, and proprietary processes are confidential.
Employees must not share such information externally without written authorization.

4. USE OF COMPANY ASSETS
Company assets (equipment, software, vehicles) must be used only for legitimate
business purposes. Personal use must be minimal and not disruptive.

5. REPORTING VIOLATIONS
Employees may report violations anonymously via the Ethics Hotline at
1-800-ACME-ETH or ethics@acmecorp.com. Retaliation against reporters is
strictly prohibited and is itself a gross misconduct offense.

6. SOCIAL MEDIA
Employees must not post confidential company information on social media.
Acme Corp's social media policy governs all work-related online activity.
""".strip().encode("utf-8")


def progress(msg: str) -> None:
    print(f"  {msg}")


def main() -> None:
    print("=" * 60)
    print("ForgeAI Demo – HR Policy Bot")
    print("=" * 60)

    brief = open(os.path.join(os.path.dirname(__file__), "brief.txt")).read()

    files = [
        ("employee_handbook.txt", EMPLOYEE_HANDBOOK),
        ("leave_policy_addendum.txt", LEAVE_POLICY_ADDENDUM),
        ("code_of_conduct.txt", CODE_OF_CONDUCT),
    ]

    orch = PipelineOrchestrator()
    report = orch.run_batch(brief, files, qa_pairs=None, progress_cb=progress)

    print("\n" + "=" * 60)
    print(f"RESULT: Grade {report.grade.value} | Pass Rate {report.final_pass_rate:.0%}")
    print(f"Iterations: {report.iterations_run}")
    print(f"Executive Summary:\n{report.executive_summary}")
    print("=" * 60)

    out_path = os.path.join(os.path.dirname(__file__), "report.json")
    with open(out_path, "w") as f:
        f.write(report.model_dump_json(indent=2))
    print(f"\nFull report saved to: {out_path}")


if __name__ == "__main__":
    main()
