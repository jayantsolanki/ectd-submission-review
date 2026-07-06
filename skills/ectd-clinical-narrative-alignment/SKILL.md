---
name: ectd-clinical-narrative-alignment
description: Check that clinical claims and summaries in Module 2 (and Module 5 summaries) are consistent with the underlying CSR narratives and study reports. Use when reviewing an eCTD for narrative/data consistency of key efficacy and safety claims.
---

# eCTD Clinical Narrative Alignment

## Overview

Compare key claims in Module 2 clinical summaries/overviews (efficacy and safety
conclusions) against supporting text from the Module 5 CSR and narratives. Flags
claims the detailed reports do not support or contradict. Findings **advisory**.
Patient IDs arrive pre-pseudonymized — treat `SUBJ-XXXXXX` as opaque.

## Working mode

```bash
python -m subreview.cli extract --package <SEQUENCE_PATH>
python -m subreview.cli payload --package <SEQUENCE_PATH> --check ectd_narrative
```

## Input payload

```json
{
  "submission_id": "...", "regulator": "FDA",
  "claims": [
    {
      "claim_id": "C1", "label": "Safety conclusion",
      "module_sources": [{"module_id": "m2", "section_id": "2.2", "location": "...", "snippet": "M2 claim text"}],
      "csr_sources": [{"study_id": "CDISCPILOT01", "section_id": "narratives", "location": "...", "snippet": "CSR/narrative text"}]
    }
  ]
}
```

Claims are extracted from M2 summary sections; CSR sources are the most
topically-related CSR/narrative snippets.

## Required output

Return ONLY JSON validating skills/shared/findings_schema.json. Categories:

- `"Claim inconsistency"` — M2 claim contradicts the CSR (e.g. "no related deaths" vs a related fatal event in narratives).
- `"Narrative-data mismatch"` — summary characterization not supported by narrative detail.
- `"Ambiguous claim"` — claim too vague to reconcile.

`finding_id` prefix: `ECTDNARR-`.

## Process

1. For each claim, compare the M2 statement with the CSR/narrative snippets.
2. Flag contradictions and unsupported characterizations, especially safety claims about deaths, SAEs, and relatedness.
3. Quote both the M2 claim and the contradicting CSR text verbatim.
