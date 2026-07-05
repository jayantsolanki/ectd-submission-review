---
name: adam-derivation-consistency
description: Detect semantic mismatches in ADaM variable derivations across define.xml, ADRG, and program code. Use when reviewing an M5 analysis data package to find formula bugs, contradictory derivation text, or ambiguous derivations before FDA submission.
---

# ADaM Derivation Consistency

## Overview

Compare how each derived ADaM variable is described across submission artifacts (define.xml method text, ADRG text, spec text, program pseudo-code when available) and flag semantic inconsistencies: sign errors, wrong denominators or baselines, missing conditions, contradictory or ambiguous derivation text.

All findings are **advisory** — they support a human statistical reviewer and never replace deterministic validation (P21, define conformance).

## Working modes

**Mode A — payload provided (batch runner):** you receive the JSON payload described below. Reason over it only; do not read files.

**Mode B — interactive (Claude Code / Cowork):** the user points you at a package folder. Build the payload yourself first:

```bash
python -m subreview.cli extract --package <PACKAGE_PATH>          # cached; add --force-reread to rebuild
python -m subreview.cli payload --package <PACKAGE_PATH> --check adam
```

Then reason over the emitted payload. NEVER open .xpt/.sas7bdat files directly — dataset rows are prohibited; the extract step reads metadata only and pseudonymizes patient IDs.

## Input payload

```json
{
  "submission_id": "...",
  "regulator": "FDA",
  "variables": [
    {
      "dataset": "ADSL",
      "variable": "TRTDUR",
      "label": "...",
      "define_xml_text": "derivation from define.xml MethodDef/ComputationMethod",
      "adrg_text": "relevant ADRG snippets (may be empty)",
      "spec_text": "spec text if provided by caller (may be empty)",
      "code_pseudo": "pseudo-code if available (may be empty)",
      "flags": {"is_primary_endpoint": false}
    }
  ]
}
```

## Required output

Return ONLY a JSON object, no prose, validating skills/shared/findings_schema.json:

```json
{"findings": [{
  "finding_id": "ADAMDRV-001",
  "category": "Formula bug" | "Text mismatch" | "Ambiguous derivation" | "Missing derivation",
  "severity": "advisory",
  "dataset": "ADSL", "variable": "TRTDUR",
  "confidence": "high",
  "summary": "one-sentence issue description",
  "evidence": [{"source": "define_xml", "location": "ADSL.TRTDUR MethodDef", "snippet": "verbatim text"}]
}]}
```

## Process

1. For each variable, compare all non-empty description sources for mathematical and logical equivalence.
2. Flag only review-relevant issues:
   - Sign/ordering differences (`A - B` vs `B - A`), off-by-one date arithmetic (+1 present in one source only).
   - Different denominators, baselines, visit windows, or analysis populations.
   - Conditions present in one source but absent in another (e.g., LOCF mentioned only in ADRG).
   - Derived variables whose define.xml derivation is empty or circular ("derived as per SAP").
3. Do NOT flag: wording style differences, abbreviations, reordered but equivalent logic.
4. Quote evidence verbatim. Empty `findings` array if nothing found. Prioritize variables flagged `is_primary_endpoint`.
