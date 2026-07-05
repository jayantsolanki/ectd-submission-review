---
name: sdtm-define-alignment
description: Check that SDTM dataset metadata (labels, types, formats) aligns semantically with define.xml (labels, descriptions, origins, codelists). Use when reviewing an SDTM package in an M5 submission for define.xml/dataset drift before FDA submission.
---

# SDTM Define-XML Alignment

## Overview

Compare SDTM dataset metadata (from .xpt headers) and define.xml entries per variable. Deterministic conformance rules (P21) catch exact structural violations; this skill catches the *semantic* drift they miss: labels that differ in meaning (not just case), origins contradicting derivation comments, codelist names that don't match the variable's clinical concept.

All findings are **advisory**.

## Working modes

**Mode A — payload provided:** reason over the JSON only.

**Mode B — interactive:** build the payload first:

```bash
python -m subreview.cli extract --package <PACKAGE_PATH>
python -m subreview.cli payload --package <PACKAGE_PATH> --check sdtm
```

NEVER open datasets directly — extraction reads header metadata only.

## Input payload

```json
{
  "submission_id": "...",
  "regulator": "FDA",
  "variables": [
    {
      "domain": "AE",
      "variable": "AESEV",
      "xpt_label": "label from dataset header",
      "define_label": "label from define.xml",
      "define_description": "define.xml description/comment text",
      "define_origin": "CRF | Derived | Assigned | ...",
      "xpt_type": "double|string", "define_type": "...",
      "codelist_name": "name of referenced codelist or null",
      "codelist_values": ["MILD", "MODERATE", "SEVERE"]
    }
  ],
  "datasets": [
    {"domain": "AE", "xpt_label": "...", "define_label": "...", "define_structure": "...", "n_variables_xpt": 35, "n_variables_define": 35}
  ]
}
```

## Required output

Return ONLY JSON validating skills/shared/findings_schema.json. Categories:

- `"Label mismatch"` — semantic difference between xpt and define labels (ignore case/punctuation).
- `"Description mismatch"` — define description contradicts label or origin.
- `"Origin mismatch"` — e.g., origin=CRF but description says derived, or origin=Derived with no method text.
- `"Codelist mismatch"` — codelist name/values don't fit the variable concept.
- `"Structural drift"` — dataset-level label/variable-count discrepancies with semantic impact.

`finding_id` prefix: `SDTMDEF-`.

## Process

1. Compare labels for meaning; flag only differences a reviewer would find confusing.
2. Cross-check origin vs description text vs presence of derivation.
3. Sanity-check codelists against variable concept (e.g., severity variable with an action-taken codelist).
4. Verbatim evidence from both sides; empty findings array if clean.
