"""Findings JSON → Excel QC workbook.

Sheets: Summary, Bundles (if bundling ran), one sheet per skill.
Every findings sheet has auto-filter and a blank Disposition/Comment column
for the human reviewer. JSON stays the source of truth; the workbook is a view.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

HDR_FILL = PatternFill("solid", fgColor="1F4E79")
HDR_FONT = Font(color="FFFFFF", bold=True)
RISK_FILL = {"high": "C00000", "medium": "ED7D31", "low": "70AD47"}
WRAP = Alignment(wrap_text=True, vertical="top")

FINDING_COLS = [
    ("Finding ID", 14), ("Category", 24), ("Severity", 10), ("Confidence", 11),
    ("Dataset", 10), ("Variable", 12), ("Summary", 60),
    ("Evidence source(s)", 22), ("Evidence location(s)", 28), ("Evidence snippet(s)", 80),
    ("Disposition", 14), ("Reviewer comment", 40),
]


def _style_header(ws, ncols):
    for c in range(1, ncols + 1):
        cell = ws.cell(row=1, column=c)
        cell.fill, cell.font = HDR_FILL, HDR_FONT
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(ncols)}1"


def _sheet_for_findings(wb, title, findings):
    ws = wb.create_sheet(title[:31])
    for c, (name, width) in enumerate(FINDING_COLS, start=1):
        ws.cell(row=1, column=c, value=name)
        ws.column_dimensions[get_column_letter(c)].width = width
    _style_header(ws, len(FINDING_COLS))
    for r, f in enumerate(findings, start=2):
        ev = f.get("evidence", [])
        row = [
            f.get("finding_id"), f.get("category"), f.get("severity"), f.get("confidence", ""),
            f.get("dataset") or "", f.get("variable") or "", f.get("summary"),
            "\n".join(e.get("source", "") for e in ev),
            "\n".join(e.get("location", "") for e in ev),
            "\n---\n".join(e.get("snippet", "") for e in ev),
            "", "",
        ]
        for c, v in enumerate(row, start=1):
            cell = ws.cell(row=r, column=c, value=v)
            cell.alignment = WRAP
    return ws


def write_report(run_dir: Path, out_path: Path | None = None) -> Path:
    run_dir = Path(run_dir)
    findings = json.loads((run_dir / "findings.json").read_text())
    manifest = json.loads((run_dir / "manifest.json").read_text()) if (run_dir / "manifest.json").exists() else {}
    bundles_file = run_dir / "bundles.json"
    bundles = json.loads(bundles_file.read_text()) if bundles_file.exists() else None

    wb = Workbook()
    ws = wb.active
    ws.title = "Summary"
    ws.column_dimensions["A"].width = 30
    ws.column_dimensions["B"].width = 70
    meta_rows = [
        ("Submission Semantic Review", ""),
        ("Generated", datetime.now().isoformat(timespec="seconds")),
        ("Package", manifest.get("package", "")),
        ("Package fingerprint", manifest.get("fingerprint", "")),
        ("Model", manifest.get("model", "")),
        ("Regulator", manifest.get("regulator", "")),
        ("Checks run", ", ".join(manifest.get("checks", []))),
        ("", ""),
        ("NOTE", "All findings are ADVISORY. They complement, never replace, deterministic validation (P21, define conformance, hyperlink checks)."),
        ("", ""),
    ]
    for a, b in meta_rows:
        ws.append([a, b])
    ws.cell(row=1, column=1).font = Font(bold=True, size=14)
    ws.append(["Skill", "Findings"])
    hdr = ws.max_row
    for c in (1, 2):
        ws.cell(row=hdr, column=c).fill, ws.cell(row=hdr, column=c).font = HDR_FILL, HDR_FONT
    by_skill = {}
    for f in findings:
        by_skill.setdefault(f.get("skill_name", "unknown"), []).append(f)
    for skill, fs in sorted(by_skill.items()):
        ws.append([skill, len(fs)])
    ws.append(["TOTAL", len(findings)])
    ws.cell(row=ws.max_row, column=1).font = Font(bold=True)

    if bundles:
        bs = wb.create_sheet("Bundles")
        cols = [("Bundle", 10), ("Risk", 8), ("Title", 45), ("Findings", 30), ("Summary", 90)]
        for c, (name, width) in enumerate(cols, start=1):
            bs.cell(row=1, column=c, value=name)
            bs.column_dimensions[get_column_letter(c)].width = width
        _style_header(bs, len(cols))
        for r, b in enumerate(bundles.get("bundles", []), start=2):
            bs.cell(row=r, column=1, value=b["bundle_id"]).alignment = WRAP
            risk = bs.cell(row=r, column=2, value=b["risk_level"])
            risk.alignment = WRAP
            if b["risk_level"] in RISK_FILL:
                risk.fill = PatternFill("solid", fgColor=RISK_FILL[b["risk_level"]])
                risk.font = Font(color="FFFFFF", bold=True)
            bs.cell(row=r, column=3, value=b["title"]).alignment = WRAP
            bs.cell(row=r, column=4, value=", ".join(b["finding_ids"])).alignment = WRAP
            bs.cell(row=r, column=5, value=b["summary"]).alignment = WRAP
        if bundles.get("unbundled_findings"):
            bs.append([])
            bs.append(["Unbundled", "", ", ".join(bundles["unbundled_findings"])])

    for skill, fs in sorted(by_skill.items()):
        _sheet_for_findings(wb, skill, fs)

    out_path = out_path or run_dir / "review-report.xlsx"
    wb.save(out_path)
    return out_path
