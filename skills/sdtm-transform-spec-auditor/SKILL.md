---
name: sdtm-transform-spec-auditor
description: Review SDTM transformation/mapping specs (raw → SDTM rules) for ambiguity, contradiction, or incompleteness. Use when a mapping specification document is available in the package.
---

# SDTM Transform Spec Auditor

## Overview

Examine raw→SDTM mapping rules for textual/logical clarity — ambiguous rules,
rules that contradict each other, and rules missing key conditions (units,
missing-value handling, temporal changes). Focuses on spec text, not re-running
code. Requires a mapping-spec document; skip if absent. Findings **advisory**.

## Working mode

```bash
python -m subreview.cli extract --package <PACKAGE_PATH>
python -m subreview.cli payload --package <PACKAGE_PATH> --check sdtm_transform
```

## Input payload

```json
{
  "submission_id": "...", "regulator": "FDA",
  "mappings": [
    {
      "domain_name": "AE", "target_variable": "AESEV",
      "mapping_group": "Severity", "raw_sources": ["AE_SEVERITY"],
      "mapping_rule_text": "spec description of the mapping",
      "use_case_type": "Standard|Configured|Adhoc"
    }
  ]
}
```

Mappings are parsed from the mapping-spec document sections (heading = `DOMAIN.VAR`).

## Required output

Return ONLY JSON validating skills/shared/findings_schema.json. Categories:
`"Ambiguous mapping"`, `"Contradictory rule"`, `"Incomplete rule"`.
`finding_id` prefix: `SDTMXFORM-`. Set `dataset` to the domain, `variable` to the target.

## Process

1. Analyze each `mapping_rule_text` for clarity and logical completeness.
2. Flag rules that rely on undefined judgment, contradict another rule for the same variable/domain, or omit units / missing-value / time-varying handling.
3. Verbatim evidence from the spec.
