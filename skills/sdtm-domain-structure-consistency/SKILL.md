---
name: sdtm-domain-structure-consistency
description: Review SDTM domain structure and variable usage for semantic consistency with specs and the SDTM IG, beyond deterministic structural checks. Use when assessing SDTM packages for reviewer-facing clarity.
---

# SDTM Domain Structure Consistency

## Overview

Examine SDTM domains and their variables (from define.xml) to spot semantic
design issues deterministic structural rules may miss: domains used against
their class intent, variable roles that don't fit the variable, mixing of
concept types, or ambiguous domain purpose. Findings are **advisory**.

## Working modes

**Mode B — interactive:**
```bash
python -m subreview.cli extract --package <PACKAGE_PATH>
python -m subreview.cli payload --package <PACKAGE_PATH> --check sdtm_struct
```
Never open datasets directly — variable roles/labels come from define.xml.

## Input payload

```json
{
  "submission_id": "...", "regulator": "FDA",
  "domains": [
    {
      "domain_name": "AE", "class": "EVENTS",
      "spec_summary": "dataset label + structure from define",
      "variable_summaries": [
        {"variable_name": "AESEV", "role": "RECORD QUALIFIER", "label": "Severity/Intensity", "comments": "define comment"}
      ],
      "usage_notes": "ADRG snippet about the domain (may be empty)"
    }
  ]
}
```

## Required output

Return ONLY JSON validating skills/shared/findings_schema.json. Categories:

- `"Domain misuse"` — e.g. events content in an interventions domain, or SUPP used where a standard qualifier fits.
- `"Variable misuse"` — role/label/usage inconsistent (timing var used as identifier, misnamed qualifier).
- `"Ambiguous domain purpose"` — spec/usage text doesn't clearly establish what the domain represents.

`finding_id` prefix: `SDTMSTR-`. Set `dataset` to the domain name.

## Process

1. Check each domain's class vs its described purpose and topic variable.
2. Review variable roles against names/labels for obvious misuse.
3. Flag only reviewer-relevant issues; standard SDTM identifiers/timing are expected — don't flag conformant usage.
4. Verbatim evidence from spec/define/ADRG.
