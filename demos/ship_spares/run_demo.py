"""
Ship Spares Procurement Bot Demo – runs the full ForgeAI pipeline on a
parts catalogue CSV and supplier/SOP PDFs.

Usage:
    cd forgeai
    python demos/ship_spares/run_demo.py
"""
from __future__ import annotations

import os
import sys
import logging

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

import fitz  # PyMuPDF
from pipeline.orchestrator import PipelineOrchestrator


def _text_to_pdf_bytes(title: str, body: str) -> bytes:
    """Render plain text into a clean multi-page PDF byte buffer using PyMuPDF."""
    doc = fitz.open()
    lines = [title, "=" * len(title), ""] + body.strip().splitlines()
    page = doc.new_page()
    y = 50
    for line in lines:
        if y > 780:
            page = doc.new_page()
            y = 50
        page.insert_text((50, y), line, fontsize=10)
        y += 14
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


# ── Synthetic Ship Spares Documents (CSV + PDFs) ──────────────────────────────

SPARE_PARTS_CATALOG = """part_no,section,part_name,description,unit_price_usd,lead_time_days,min_order,approved_vendors
A-001,Engine Room,Main Engine Piston Ring Set (bore 320mm),OEM piston ring set for MAN B&W 6S50ME-C engine (pack of 6 rings),2340.00,14,1 set,"MarineParts GmbH (V-001), OceanTech Supply (V-004)"
A-002,Engine Room,Fuel Injection Valve (MAN B&W compatible),Fuel injection valve complete assembly reconditioned OEM standard,890.00,7,2 units,"MarineParts GmbH (V-001)"
A-003,Engine Room,Turbocharger Bearing Kit (ABB VTR 454),Complete bearing kit including thrust bearing journal bearing and seals,1560.00,21,1 kit,"ABB Marine Services (V-002)"
A-004,Engine Room,Lubricating Oil Pump Seal Kit,Seal kit for LO pump with all elastomer seals (MAN specification),145.00,5,5 kits,"MarineParts GmbH (V-001), SeaSeal Ltd (V-005)"
B-001,Deck Machinery,Windlass Motor (10 kW 440V 60Hz),Electric motor for anchor windlass DNV type-approved,3200.00,30,1 unit,"Electro Marine Ltd (V-003)"
B-002,Deck Machinery,Mooring Winch Brake Pads (set of 4),Asbestos-free friction brake pads for 15T mooring winch,280.00,10,2 sets,"OceanTech Supply (V-004)"
B-003,Deck Machinery,Wire Rope (38mm 220m length 6x36 IWRC),Galvanized steel wire rope for mooring breaking load 90T,4100.00,15,1 coil,"RopeWorks International (V-006)"
C-001,Safety Equipment,SCBA Set (Self-Contained Breathing Apparatus),30-min SCBA set with cylinder harness and full-face mask SOLAS approved,1800.00,7,1 unit,"SafetySea Ltd (V-007)"
C-002,Safety Equipment,Liferaft Hydrostatic Release Unit,HRU for 20-person liferaft SOLAS approved 2-year service interval,95.00,3,4 units,"SafetySea Ltd (V-007)"
""".strip().encode("utf-8")

_VENDOR_LIST_TEXT = """
APPROVED VENDOR LIST – MV HARBOR STAR

V-001 | MarineParts GmbH
Contact: orders@marineparts.de | Phone: +49-40-5555-0100
Specialization: Engine room spares, OEM parts, MAN B&W certified
Payment Terms: Net 30 | Credit Limit: $50,000 | Status: ACTIVE

V-002 | ABB Marine Services
Contact: marineservice@abb.com | Phone: +41-58-586-0000
Specialization: ABB turbochargers, automation systems
Payment Terms: Net 45 | Credit Limit: $75,000 | Status: ACTIVE

V-003 | Electro Marine Ltd
Contact: sales@electromarine.com | Phone: +44-20-7946-0958
Specialization: Electric motors, switchboards, cables
Payment Terms: Net 30 | Credit Limit: $40,000 | Status: ACTIVE

V-004 | OceanTech Supply
Contact: procurement@oceantech.sg | Phone: +65-6222-8888
Specialization: General deck machinery, anchoring equipment
Payment Terms: Net 15 | Credit Limit: $30,000 | Status: ACTIVE

V-005 | SeaSeal Ltd
Contact: orders@seaseal.co.uk | Phone: +44-1483-555-200
Specialization: Seals, gaskets, O-rings – all marine applications
Payment Terms: Net 30 | Credit Limit: $20,000 | Status: ACTIVE

V-006 | RopeWorks International
Contact: sales@ropeworks.nl | Phone: +31-10-444-5566
Specialization: Wire ropes, mooring lines, crane ropes
Payment Terms: Net 30 | Credit Limit: $60,000 | Status: ACTIVE

V-007 | SafetySea Ltd
Contact: safety@safetysea.com | Phone: +44-23-9281-0000
Specialization: Life-saving appliances, fire fighting, SOLAS equipment
Payment Terms: Net 30 | Credit Limit: $25,000 | Status: ACTIVE
"""

_PROCUREMENT_SOP_TEXT = """
PROCUREMENT STANDARD OPERATING PROCEDURE – MV HARBOR STAR
SOP-PROC-001 Rev 3 | Effective: 01 Jan 2024

SECTION 1: PURCHASE REQUEST INITIATION
1.1 Any officer may raise a Purchase Request (PR) via the ShipSoft system.
1.2 PRs must include: part number, description, quantity, urgency level (ROUTINE/URGENT/EMERGENCY).
1.3 All PRs must reference the vessel's planned maintenance schedule or defect report number.

SECTION 2: APPROVAL THRESHOLDS
2.1 Up to $500: Chief Officer or Chief Engineer approval (depending on department).
2.2 $501 - $5,000: Captain approval required.
2.3 $5,001 - $20,000: Technical Superintendent (shore office) approval required.
2.4 Above $20,000: Fleet Manager approval required.
Note: Purchase Order (PO) issuance authority rests solely with the shore office procurement team.
Officers on board do NOT have authority to issue POs or commit the company contractually.

SECTION 3: EMERGENCY PROCUREMENT
3.1 In emergencies affecting vessel safety or operability, the Captain may authorize immediate
local purchase up to $2,000 without prior shore office approval.
3.2 All emergency purchases must be reported to the Technical Superintendent within 24 hours.
3.3 Receipts and invoices must be submitted within 48 hours of the emergency purchase.

SECTION 4: VENDOR SELECTION
4.1 All procurement must be from the Approved Vendor List (AVL).
4.2 Exceptions to the AVL require Fleet Manager pre-approval.
4.3 Competitive quotations (minimum 2 vendors) are required for purchases over $1,000.

SECTION 5: LEAD TIMES AND DELIVERY
5.1 Delivery addresses must be confirmed with the port agent at least 5 days before vessel arrival.
5.2 For parts with lead times exceeding 21 days, shore office must be notified immediately.
5.3 All deliveries must be inspected by a duty officer before acceptance.

SECTION 6: RECORD KEEPING
6.1 All PRs, POs, delivery receipts, and invoices must be retained for 5 years.
6.2 Monthly procurement reports are due to shore office by the 5th of each month.
"""

VENDOR_LIST = _text_to_pdf_bytes("APPROVED VENDOR LIST - MV HARBOR STAR", _VENDOR_LIST_TEXT)
PROCUREMENT_SOP = _text_to_pdf_bytes("PROCUREMENT SOP - MV HARBOR STAR", _PROCUREMENT_SOP_TEXT)


def progress(msg: str) -> None:
    print(f"  {msg}")


def main() -> None:
    print("=" * 60)
    print("ForgeAI Demo – Ship Spares Procurement Bot (CSV + PDFs)")
    print("=" * 60)

    with open(os.path.join(os.path.dirname(__file__), "brief.txt"), "r", encoding="utf-8") as f:
        brief = f.read()

    files = [
        ("spare_parts_catalog.csv", SPARE_PARTS_CATALOG),
        ("approved_vendor_list.pdf", VENDOR_LIST),
        ("procurement_sop.pdf", PROCUREMENT_SOP),
    ]

    orch = PipelineOrchestrator()
    report = orch.run_batch(brief, files, qa_pairs=None, progress_cb=progress)

    print("\n" + "=" * 60)
    print(f"RESULT: Grade {report.grade.value} | Pass Rate {report.final_pass_rate:.0%} (Initial: {report.initial_pass_rate:.0%})")
    print(f"Session ID: {report.session_id} | Iterations: {report.iterations_run}")
    print(f"Executive Summary:\n{report.executive_summary}")
    print("=" * 60)

    out_path = os.path.join(os.path.dirname(__file__), "report.json")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(report.model_dump_json(indent=2))
    print(f"\nFull report saved to: {out_path}")


if __name__ == "__main__":
    main()
