---
name: submission-cross-document-alignment
description: Check that endpoints, analysis populations, and statistical methods are described consistently across SAP, SAP addendum, ADRG/SDRG, and define.xml. Use when reviewing M5 submission packages for cross-document contradictions before FDA submission.
---

# Submission Cross-Document Alignment

## Overview

Identify the key analysis concepts (endpoints, analysis populations/sets, statistical methods, imputation strategies) in each provided document and check they are described consistently across SAP, SAP addendum, ADRG, SDRG, and define.xml dataset/variable text. Flag contradictions, silent changes between SAP and addendum, and concepts defined in one artifact but missing where expected.

All findings are **advisory**.

## Working modes

**Mode A — payload provided:** reason over JSON only.

**Mode B — interactive:**

```bash
python -m subreview.cli extract --package <PACKAGE_PATH> [--docs <SAP_FOLDER>]
python -m subreview.cli payload --package <PACKAGE_PATH> --check xdoc
```

NEVER open datasets directly. Patient IDs in document text arrive pre-pseudonymized (SUBJ-XXXXXX) — treat them as opaque tokens.

## Input payload

Unlike per-variable skills, you must first align concepts yourself, then compare:

```json
{
  "submission_id": "...",
  "regulator": "FDA",
  "artifacts": [
    {
      "artifact_type": "SAP" | "SAP_ADDENDUM" | "ADRG" | "SDRG" | "CSR" | "define_adam" | "define_sdtm",
      "sections": [{"section_id": "3.1", "title": "Analysis Populations", "text": "...", "page_start": 12}]
    }
  ],
  "focus_hints": ["optional list of concepts the caller wants prioritized"]
}
```

Sections have been pre-filtered to those likely describing endpoints, populations, and methods; text may be truncated.

## Required output

Return ONLY JSON validating skills/shared/findings_schema.json. Categories:

- `"Endpoint definition mismatch"` — same endpoint described differently (timepoint, scale, derivation).
- `"Population mismatch"` — analysis set defined/used inconsistently.
- `"Method discrepancy"` — statistical model, imputation, or alpha handling differs.
- `"Missing representation"` — concept prominent in SAP/addendum with no trace in ADRG/define text.
- `"Unreflected amendment"` — SAP addendum changes something the other documents still state the old way.

`finding_id` prefix: `XDOC-`. In `evidence[].source` use the artifact_type; in `location` use `section_id title (p.N)`.

## Process

1. Build an internal list of concepts: primary/secondary endpoints, analysis sets (ITT, safety, efficacy, PP), statistical methods, imputation, interim/multiplicity rules.
2. For each concept present in ≥2 artifacts, compare descriptions for substantive conflicts (definitions, timepoints, populations, models) — not stylistic ones.
3. Give SAP-vs-addendum differences special attention: an addendum legitimately changes things; flag only where OTHER documents still reflect the superseded version, or the change is ambiguous.
4. For concepts in exactly 1 artifact, flag `Missing representation` only when its absence elsewhere is clearly review-relevant (e.g., a primary endpoint absent from ADRG).
5. Verbatim evidence from every artifact involved in each finding.
