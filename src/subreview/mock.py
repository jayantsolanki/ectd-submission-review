"""Mock skill runner — produces synthetic findings from real payloads.

Lets you test the full pipeline (extract → payload → findings → Excel)
without an API key. Never used unless --mock is passed.
"""

from __future__ import annotations

PREFIX = {
    "adam-derivation-consistency": ("ADAMDRV", "Text mismatch"),
    "sdtm-define-alignment": ("SDTMDEF", "Label mismatch"),
    "submission-cross-document-alignment": ("XDOC", "Method discrepancy"),
    "ct-semantic-alignment": ("ADAMCT", "Ambiguous CT usage"),
    "submission-scope-auditor": ("ADAMSCOPE", "Missing representation"),
    "sdtm-domain-structure-consistency": ("SDTMSTR", "Ambiguous domain purpose"),
    "sdtm-scope-auditor": ("SDTMSCOPE", "Orphaned domain"),
    "sdtm-ct-semantic-alignment": ("SDTMCT", "Ambiguous CT usage"),
    "hyperlink-semantic-auditor": ("HLINK", "Misleading description"),
    "sdtm-transform-spec-auditor": ("SDTMXFORM", "Ambiguous mapping"),
    "ectd-module-scope-auditor": ("ECTDSCOPE", "Missing section"),
    "ectd-lifecycle-consistency-auditor": ("ECTDLIFE", "Lifecycle inconsistency"),
    "ectd-clinical-narrative-alignment": ("ECTDNARR", "Claim inconsistency"),
}

# payload array key -> (dataset field, variable field) used to label mock findings
_ARRAYS = [
    ("variables", "dataset", "variable"),
    ("ct_usages", "domain_name", "variable_name"),
    ("domains", "domain_name", None),
    ("analyses", None, None),
    ("planned_collections", None, None),
    ("links", None, None),
    ("mappings", "domain_name", "target_variable"),
    ("claims", None, None),
    ("leaves", None, None),
    ("delivered_sections", "module_id", None),
]


def _flatten_artifacts(payload):
    """xdoc payloads carry `artifacts[].sections[]` — flatten to pseudo-items."""
    items = []
    for a in payload.get("artifacts", []):
        for sec in a.get("sections", []):
            items.append({"label": f"{a['artifact_type']} §{sec.get('section_id')} {sec.get('title','')}"})
    return items


def mock_findings(skill_name: str, payload: dict) -> dict:
    prefix, category = PREFIX.get(skill_name, ("MOCK", "Text mismatch"))
    findings = []
    items, ds_f, var_f = [], None, None
    for key, dsf, varf in _ARRAYS:
        if payload.get(key):
            items, ds_f, var_f = payload[key], dsf, varf
            break
    if not items and payload.get("artifacts"):
        items = _flatten_artifacts(payload)
    for i, it in enumerate(items[:3], start=1):
        label = it.get("label") or it.get("title") or it.get("anchor_text") or str(it)[:40]
        findings.append(
            {
                "finding_id": f"{prefix}-{i:03d}",
                "category": category,
                "severity": "advisory",
                "confidence": "low",
                "dataset": it.get(ds_f) if ds_f else None,
                "variable": it.get(var_f) if var_f else None,
                "summary": f"[MOCK] synthetic {skill_name} finding for pipeline testing ({label})",
                "evidence": [{"source": "payload", "location": label, "snippet": str(label)[:200] or "(empty)"}],
                "skill_name": skill_name,
            }
        )
    return {"findings": findings}


def mock_bundles(findings: list[dict]) -> dict:
    ids = [f["finding_id"] for f in findings]
    if not ids:
        return {"bundles": [], "unbundled_findings": []}
    half = max(1, len(ids) // 2)
    return {
        "bundles": [
            {"bundle_id": "B-001", "title": "[MOCK] pipeline test bundle", "risk_level": "low",
             "finding_ids": ids[:half],
             "summary": "Synthetic bundle produced by --mock to exercise the report generator."}
        ],
        "unbundled_findings": ids[half:],
    }
