"""Mock skill runner — produces synthetic findings from real payloads.

Lets you test the full pipeline (extract → payload → findings → Excel)
without an API key. Never used unless --mock is passed.
"""

from __future__ import annotations


def mock_findings(skill_name: str, payload: dict) -> dict:
    prefix = {"adam-derivation-consistency": "ADAMDRV",
              "sdtm-define-alignment": "SDTMDEF",
              "submission-cross-document-alignment": "XDOC"}.get(skill_name, "MOCK")
    findings = []
    variables = payload.get("variables") or []
    for i, v in enumerate(variables[:3], start=1):
        findings.append(
            {
                "finding_id": f"{prefix}-{i:03d}",
                "category": "Text mismatch" if prefix == "ADAMDRV" else "Label mismatch" if prefix == "SDTMDEF" else "Method discrepancy",
                "severity": "advisory",
                "confidence": "low",
                "dataset": v.get("dataset") or v.get("domain"),
                "variable": v.get("variable"),
                "summary": f"[MOCK] synthetic finding for pipeline testing on {v.get('variable')}",
                "evidence": [
                    {"source": "define_xml", "location": f"{v.get('dataset') or v.get('domain')}.{v.get('variable')}",
                     "snippet": (v.get("define_xml_text") or v.get("define_label") or "")[:200] or "(empty)"},
                ],
                "skill_name": skill_name,
            }
        )
    if not variables and payload.get("artifacts"):
        a = payload["artifacts"][0]
        sec = a["sections"][0]
        findings.append(
            {
                "finding_id": f"{prefix}-001",
                "category": "Method discrepancy",
                "severity": "advisory",
                "confidence": "low",
                "dataset": None,
                "variable": None,
                "summary": "[MOCK] synthetic cross-document finding for pipeline testing",
                "evidence": [{"source": a["artifact_type"], "location": f"§{sec['section_id']} {sec['title']}", "snippet": sec["text"][:200]}],
                "skill_name": skill_name,
            }
        )
    return {"findings": findings}


def mock_bundles(findings: list[dict]) -> dict:
    ids = [f["finding_id"] for f in findings]
    if not ids:
        return {"bundles": [], "unbundled_findings": []}
    return {
        "bundles": [
            {"bundle_id": "B-001", "title": "[MOCK] pipeline test bundle", "risk_level": "low",
             "finding_ids": ids[: max(1, len(ids) // 2)],
             "summary": "Synthetic bundle produced by --mock to exercise the report generator."}
        ],
        "unbundled_findings": ids[max(1, len(ids) // 2):],
    }
