---
name: submission-scope-auditor
description: Check that ADaM datasets and variables are in-scope relative to SAP/ADRG analyses, and that in-scope analyses are represented in ADaM/define.xml. Use when reviewing M5 analysis packages for scope gaps and orphaned content.
---

# ADaM Submission Scope Auditor

## Overview

Compare the analysis scope described in high-level documents (SAP, ADRG) with
what is actually implemented in ADaM datasets and define.xml. Flags analyses
with no ADaM representation, ADaM content that maps to no planned analysis, and
scope escalation/mislabeling. Findings are **advisory**.

## Working modes

**Mode B — interactive:**
```bash
python -m subreview.cli extract --package <PACKAGE_PATH> [--docs <SAP_FOLDER>]
python -m subreview.cli payload --package <PACKAGE_PATH> --check adam_scope
```

## Input payload

```json
{
  "submission_id": "...", "regulator": "FDA",
  "analyses": [
    {"analysis_id": "A1", "label": "Primary efficacy — ADAS-Cog CFB Week 24",
     "scope": "primary",
     "sources": [{"artifact_type": "SAP", "location": "§3.1", "snippet": "..."}]}
  ],
  "representations": [
    {"analysis_id": null, "representation_type": "dataset|variable",
     "dataset": "ADQSADAS", "variable": "CHG", "location": "define ADQSADAS.CHG",
     "snippet": "define/label text"}
  ]
}
```

`analyses` are extracted from document sections describing endpoints/analyses;
`representations` are ADaM datasets and analysis-relevant variables from
define.xml. `analysis_id` on representations is usually null — you infer the
mapping.

## Required output

Return ONLY JSON validating skills/shared/findings_schema.json. Categories:

- `"Missing representation"` — a planned analysis with no clear ADaM/define representation.
- `"Orphaned representation"` — ADaM content that maps to no planned analysis.
- `"Scope escalation"` — implementation appears broader than planned scope.
- `"Scope mislabeling"` — analysis labeled primary/secondary inconsistently between SAP and ADRG.

`finding_id` prefix: `ADAMSCOPE-`.

## Process

1. Map each analysis to representations by concept (endpoint name, dataset, variable).
2. Flag planned analyses (especially primary/secondary) lacking representation.
3. Flag clearly orphaned datasets/variables — but do NOT flag standard ADaM infrastructure (ADSL, population flags, treatment vars) as orphaned.
4. Note scope escalation/mislabeling only with document evidence on both sides.
5. Verbatim evidence from every artifact involved.
