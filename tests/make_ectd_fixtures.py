"""Generate dummy eCTD Phase-3 fixtures for the pilot package, with documented
planted issues so the eCTD/transform/miner skills have real material.

Creates (under the package root given as argv[1], default = pilot 900172):
  index.xml                         eCTD backbone (with a planted lifecycle issue)
  m2/27-clin-summary/clinical-summary.pdf   M2 clinical summary (planted claim vs CSR)
  m5/.../sdtm/mapping-spec.pdf       SDTM mapping spec (planted ambiguous rules)
  qc-log.csv                        historical QC log for review-feedback-miner

Planted issues are listed in tests/PLANTED_ISSUES_ECTD.md.
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer

styles = getSampleStyleSheet()
H = ParagraphStyle("H", parent=styles["Heading2"], spaceBefore=14)
B = styles["BodyText"]


def build_pdf(path: Path, title: str, blocks):
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(path), pagesize=letter, title=title)
    flow = [Paragraph(title, styles["Title"]), Spacer(1, 12)]
    for num, head, body in blocks:
        flow.append(Paragraph(f"{num} {head}", H))
        flow.append(Paragraph(body, B))
    doc.build(flow)
    print("wrote", path)


INDEX_XML = """<?xml version="1.0" encoding="UTF-8"?>
<ectd:ectd xmlns:ectd="http://www.ich.org/ectd" xmlns:xlink="http://www.w3.org/1999/xlink">
  <m1>
    <leaf ID="L-m1-cover" operation="new" xlink:href="m1/us/12-cov-let/cover.pdf" checksum="aaa1">
      <title>Cover Letter</title>
    </leaf>
  </m1>
  <m2>
    <leaf ID="L-m2-summary" operation="new" xlink:href="m2/27-clin-summary/clinical-summary.pdf" checksum="bbb2">
      <title>Clinical Summary</title>
    </leaf>
  </m2>
  <m5>
    <leaf ID="L-m5-csr" operation="new" xlink:href="m5/53-clin-stud-rep/535-rep-effic-safety-stud/5351-stud-rep-contr/cdiscpilot01/cdiscpilot01.pdf" checksum="ccc3">
      <title>Clinical Study Report CDISCPILOT01</title>
    </leaf>
    <leaf ID="L-m5-define-adam" operation="replace" modified-file="L-m5-define-adam-old" xlink:href="m5/datasets/cdiscpilot01/analysis/adam/datasets/define.xml" checksum="ddd4">
      <title>ADaM define.xml</title>
    </leaf>
    <leaf ID="L-m5-adsl" operation="append" modified-file="L-m5-csr" xlink:href="m5/datasets/cdiscpilot01/analysis/adam/datasets/adsl.xpt" checksum="eee5">
      <title>ADSL dataset</title>
    </leaf>
  </m5>
</ectd:ectd>
"""
# Planted lifecycle issues:
#  - L-m5-define-adam operation="replace" but modified-file points to a non-existent
#    prior leaf ID (L-m5-define-adam-old not defined in this sequence).
#  - L-m5-adsl operation="append" with modified-file pointing at the CSR leaf
#    (a dataset appending to a study report is semantically wrong).


def main():
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("../test-packages/900172")
    root.mkdir(parents=True, exist_ok=True)

    (root / "index.xml").write_text(INDEX_XML)
    print("wrote", root / "index.xml")

    # ---- M2 clinical summary with a planted claim inconsistency vs CSR ----
    # CSR narratives describe a fatal MI and a suicide among placebo/low-dose
    # subjects. The summary below overstates safety (planted).
    build_pdf(
        root / "m2" / "27-clin-summary" / "clinical-summary.pdf",
        "Clinical Summary (DUMMY, M2.7) — CDISCPILOT01",
        [
            ("2.1", "Efficacy Conclusion",
             "Xanomeline demonstrated a statistically significant improvement in ADAS-Cog change from "
             "baseline at Week 24 versus placebo for both dose groups. The primary endpoint was met."),
            ("2.2", "Safety Conclusion",
             "PLANTED CONTRADICTION: No deaths occurred during the study and no serious adverse events were "
             "considered related to study medication. Xanomeline was well tolerated. "
             "(The Module 5 CSR narratives describe a fatal myocardial infarction assessed as possibly related "
             "to study medication and additional on-study deaths, so this safety claim is inconsistent.)"),
            ("2.3", "Benefit-Risk",
             "The overall benefit-risk profile is favorable in mild-to-moderate Alzheimer's disease."),
        ],
    )

    # ---- SDTM mapping spec with planted ambiguous / contradictory rules ---
    build_pdf(
        root / "m5" / "datasets" / "cdiscpilot01" / "tabulations" / "sdtm" / "mapping-spec.pdf",
        "SDTM Mapping Specification (DUMMY) — CDISCPILOT01",
        [
            ("AE.AESEV", "Severity mapping",
             "PLANTED AMBIGUOUS: Map raw AE_SEVERITY to AESEV. If severity is missing, set AESEV per reviewer "
             "judgment. (No deterministic rule for missing values — ambiguous.)"),
            ("AE.AESER", "Serious flag",
             "PLANTED CONTRADICTORY: AESER = 'Y' when any seriousness criterion is met. Elsewhere the spec "
             "states AESER = 'Y' only when the event is fatal, which contradicts the first rule."),
            ("EX.EXDOSE", "Dose mapping",
             "PLANTED INCOMPLETE: Map raw dose to EXDOSE. (Units and handling of dose changes over time are not "
             "specified.)"),
            ("DM.AGE", "Age derivation",
             "AGE is derived as the integer years between birth date and informed consent date."),
        ],
    )

    # ---- QC log for the review-feedback-miner ----------------------------
    qc_rows = [
        {"entry_id": "Q1", "category": "Derivation", "source": "QC review",
         "location": "ADQSADAS.CHG", "snippet": "CHG sign reversed vs SAP; define says BASE-AVAL"},
        {"entry_id": "Q2", "category": "Derivation", "source": "QC review",
         "location": "ADTTE.AVAL", "snippet": "Time-to-event units unclear; days vs weeks not stated"},
        {"entry_id": "Q3", "category": "Cross-doc", "source": "Reviewer comment",
         "location": "ADRG vs SAP", "snippet": "Efficacy population defined off Safety set, not ITT"},
        {"entry_id": "Q4", "category": "CT", "source": "QC review",
         "location": "AE.AESEV", "snippet": "Severity codelist values inconsistent with label"},
        {"entry_id": "Q5", "category": "Derivation", "source": "QC review",
         "location": "ADSL.TRTDUR", "snippet": "Off-by-one: TRTEDT-TRTSDT missing +1 day"},
        {"entry_id": "Q6", "category": "Cross-doc", "source": "Reviewer comment",
         "location": "M2 vs CSR", "snippet": "Safety summary claims no related deaths; CSR shows related fatal MI"},
    ]
    with open(root / "qc-log.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["entry_id", "category", "source", "location", "snippet"])
        w.writeheader()
        w.writerows(qc_rows)
    print("wrote", root / "qc-log.csv")


if __name__ == "__main__":
    main()
