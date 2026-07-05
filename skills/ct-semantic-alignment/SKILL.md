---
name: ct-semantic-alignment
description: Highlight semantic misuse of controlled terminology and clinical concepts across ADaM variable labels, CT codelists, and descriptions. Use when reviewing an M5 analysis package for concept clarity beyond deterministic CT code validation.
---

# ADaM Controlled Terminology Semantic Alignment

## Overview

Deterministic tools confirm a CT value is a valid member of its codelist. This
skill checks the *meaning*: does the codelist attached to a variable actually
fit that variable's clinical concept, is naming consistent, and do the label,
CT, and description tell one coherent story? Findings are **advisory**.

## Working modes

**Mode A — payload provided:** reason over JSON only.

**Mode B — interactive:**
```bash
python -m subreview.cli extract --package <PACKAGE_PATH>
python -m subreview.cli payload --package <PACKAGE_PATH> --check adam_ct
```
Never open datasets directly.

## Input payload

```json
{
  "submission_id": "...", "regulator": "FDA",
  "variables": [
    {
      "dataset": "ADAE", "variable": "AESEV", "label": "Severity/Intensity",
      "ct_codelist": "SEVERITY", "ct_values": ["MILD","MODERATE","SEVERE"],
      "concept_description": "ADRG/SAP snippet describing intended concept (may be empty)",
      "define_text": "define.xml comment/derivation text"
    }
  ]
}
```

## Required output

Return ONLY JSON validating skills/shared/findings_schema.json. Categories:

- `"Label-concept mismatch"` — label implies one concept, CT/description another.
- `"Inconsistent naming"` — same concept named differently across variables, or codelist name inconsistent with values.
- `"Ambiguous CT usage"` — CT values or codelist do not clearly express the concept.

`finding_id` prefix: `ADAMCT-`.

## Process

1. For each variable, compare label ↔ codelist name ↔ CT values ↔ description.
2. Flag only where a reviewer could be genuinely confused about the concept; ignore benign wording differences.
3. Verbatim evidence. Empty findings array when clean.
