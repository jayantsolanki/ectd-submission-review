---
name: ectd-module-scope-auditor
description: Check that eCTD modules/sections delivered in the backbone are complete and in-scope relative to the submission plan and key product claims. Use when reviewing a full eCTD sequence for missing or orphaned sections.
---

# eCTD Module Scope Auditor

## Overview

Compare what the eCTD backbone (index.xml) actually delivers against what the
submission plan / regional expectations require, flagging missing required
sections and orphaned/unexpected content. Requires an eCTD backbone; skip if
absent. Findings are **advisory**.

## Working mode

```bash
python -m subreview.cli extract --package <SEQUENCE_PATH>
python -m subreview.cli payload --package <SEQUENCE_PATH> --check ectd_scope
```

## Input payload

```json
{
  "submission_id": "...", "regulator": "FDA",
  "planned_modules": [
    {"module_id": "m2", "label": "Common Technical Document Summaries",
     "required_sections": ["2.5 Clinical Overview", "2.7 Clinical Summary"],
     "sources": [{"artifact_type": "submission_plan", "location": "...", "snippet": "..."}]}
  ],
  "delivered_sections": [
    {"module_id": "m2", "section_id": "L-m2-summary", "title": "Clinical Summary", "content_summary": "href/title"}
  ]
}
```

When no explicit submission plan is available, `planned_modules` is derived from
FDA CTD expectations for the submission type; treat it as a checklist, not a
hard rule.

## Required output

Return ONLY JSON validating skills/shared/findings_schema.json. Categories:
`"Missing section"`, `"Orphaned section"`, `"Scope mismatch"`.
`finding_id` prefix: `ECTDSCOPE-`.

## Process

1. Match delivered sections to required sections per module.
2. Flag required-but-missing and delivered-but-unexpected sections.
3. Do not flag optional regional documents as orphaned. Verbatim evidence.
