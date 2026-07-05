---
name: sdtm-ct-semantic-alignment
description: Review semantic use of controlled terminology in SDTM domains and metadata, beyond deterministic CT code validation. Use when assessing concept clarity for reviewers.
---

# SDTM Controlled Terminology Semantic Alignment

## Overview

Check whether CT codelists and values attached to SDTM variables match the
intended clinical concept and are described consistently across define.xml and
reviewer guides. Complements deterministic CT validation. Findings **advisory**.

## Working modes

**Mode B — interactive:**
```bash
python -m subreview.cli extract --package <PACKAGE_PATH>
python -m subreview.cli payload --package <PACKAGE_PATH> --check sdtm_ct
```
Never open datasets directly.

## Input payload

```json
{
  "submission_id": "...", "regulator": "FDA",
  "ct_usages": [
    {
      "domain_name": "AE", "variable_name": "AEACN", "label": "Action Taken with Study Treatment",
      "ct_codelist": "ACN", "ct_values": ["DOSE REDUCED","DRUG WITHDRAWN","DOSE NOT CHANGED"],
      "concept_description": "ADRG/SAP snippet (may be empty)",
      "metadata_text": "define.xml comment/description"
    }
  ]
}
```

## Required output

Return ONLY JSON validating skills/shared/findings_schema.json. Categories:

- `"CT-concept mismatch"` — codelist/values do not fit the variable's concept.
- `"Inconsistent CT naming"` — codelist naming inconsistent with values or across variables.
- `"Ambiguous CT usage"` — usage could confuse a reviewer.

`finding_id` prefix: `SDTMCT-`. Set `dataset` to the domain.

## Process

1. Compare label ↔ codelist ↔ values ↔ description per usage.
2. Flag only genuine concept confusion; conformant CDISC CT usage is expected.
3. Verbatim evidence; empty findings array when clean.
