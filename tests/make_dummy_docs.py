"""Generate dummy SAP, SAP addendum, and ADRG PDFs for the CDISC pilot package,
with deliberately planted inconsistencies so the semantic checks have real
material to catch. Planted issues are documented in PLANTED_ISSUES.md.

Usage:
    python tests/make_dummy_docs.py <PACKAGE_M5_ADAM_DATASETS_DIR>
e.g.
    python tests/make_dummy_docs.py \
      "../test-packages/900172/m5/datasets/cdiscpilot01/analysis/adam/datasets"
"""

from __future__ import annotations

import sys
from pathlib import Path

from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer

styles = getSampleStyleSheet()
H = ParagraphStyle("H", parent=styles["Heading2"], spaceBefore=14)
B = styles["BodyText"]


def build(path: Path, title: str, blocks: list[tuple[str, str, str]]):
    doc = SimpleDocTemplate(str(path), pagesize=letter, title=title)
    flow = [Paragraph(title, styles["Title"]), Spacer(1, 12)]
    for num, head, body in blocks:
        flow.append(Paragraph(f"{num} {head}", H))
        flow.append(Paragraph(body, B))
    doc.build(flow)
    print("wrote", path)


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")
    out.mkdir(parents=True, exist_ok=True)

    # ---- SAP (baseline definitions) --------------------------------------
    sap_blocks = [
        ("2.1", "Study Populations",
         "The Intent-to-Treat (ITT) population includes all randomized subjects. "
         "The Safety population includes all subjects who received at least one dose of study drug. "
         "The Efficacy population includes all ITT subjects with a baseline and at least one post-baseline "
         "ADAS-Cog assessment. Example subject 01-701-1015 is included in all populations."),
        ("3.1", "Primary Efficacy Endpoint",
         "The primary efficacy endpoint is the change from baseline to Week 24 in the ADAS-Cog (11-item) total score. "
         "Baseline is defined as the last non-missing assessment on or before the date of first study drug dose. "
         "Change from baseline is computed as (post-baseline value) minus (baseline value)."),
        ("3.2", "Secondary Endpoints",
         "Secondary endpoints include change from baseline to Week 24 in the CIBIC+ score and time to "
         "discontinuation due to adverse event."),
        ("7.1", "Site Pooling",
         "Sites with fewer than a prespecified number of subjects will be pooled. If pooled, the pooled site "
         "group SITEGR1 is set to 900; otherwise SITEGR1 equals the site identifier."),
        ("8.2", "Handling of Missing Data",
         "Missing post-baseline efficacy values will be imputed using Last Observation Carried Forward (LOCF) "
         "for the primary analysis. A Mixed Model for Repeated Measures (MMRM) will be used as sensitivity analysis."),
        ("9.1", "Multiplicity",
         "A fixed-sequence testing procedure controls the family-wise Type I error rate at a two-sided alpha of 0.05."),
    ]
    build(out / "sap.pdf", "Statistical Analysis Plan (DUMMY) — CDISCPILOT01", sap_blocks)

    # ---- SAP Addendum (changes one thing; PLANTED unreflected amendment) --
    addendum_blocks = [
        ("A.1", "Purpose",
         "This addendum updates the primary analysis missing-data strategy defined in SAP Section 8.2."),
        ("A.2", "Revised Handling of Missing Data",
         "PLANTED CHANGE: The primary analysis for the ADAS-Cog primary endpoint is updated from LOCF to a "
         "Mixed Model for Repeated Measures (MMRM). LOCF is retained only as a sensitivity analysis. "
         "This supersedes SAP Section 8.2. (The ADRG and define.xml still describe LOCF, which the "
         "cross-document check should flag as an unreflected amendment.)"),
        ("A.3", "Primary Endpoint Timepoint",
         "PLANTED CHANGE: The primary comparison timepoint is clarified as Week 24; no change from SAP."),
    ]
    build(out / "sap-addendum.pdf", "SAP Addendum 1 (DUMMY) — CDISCPILOT01", addendum_blocks)

    # ---- ADRG (with planted contradictions vs SAP) -----------------------
    adrg_blocks = [
        ("1.1", "Purpose",
         "This Analysis Data Reviewer's Guide (DUMMY) describes the ADaM datasets for CDISCPILOT01."),
        ("3.1", "Analysis Populations",
         "PLANTED CONTRADICTION: The Efficacy population is defined here as all Safety subjects with at least "
         "one post-baseline ADAS-Cog assessment (SAP Section 2.1 instead requires ITT membership and a "
         "baseline assessment). Subject 01-701-1015 appears in the listings."),
        ("4.2", "Primary Endpoint Derivation (ADQSADAS)",
         "PLANTED CONTRADICTION: Change from baseline (CHG) is derived as (baseline value) minus (post-baseline "
         "value), i.e., the sign is reversed relative to SAP Section 3.1 which specifies post-baseline minus baseline. "
         "AVAL holds the ADAS-Cog total score."),
        ("4.3", "Missing Data",
         "Missing post-baseline efficacy values are imputed using LOCF for the primary analysis. "
         "(Note: this reflects the original SAP and not Addendum 1.)"),
        ("5.1", "Time-to-Event (ADTTE)",
         "Time to discontinuation due to adverse event is derived in ADTTE; censoring is applied at the last "
         "known contact date for subjects without the event."),
    ]
    build(out / "adrg.pdf", "Analysis Data Reviewer's Guide (DUMMY) — CDISCPILOT01", adrg_blocks)


if __name__ == "__main__":
    main()
