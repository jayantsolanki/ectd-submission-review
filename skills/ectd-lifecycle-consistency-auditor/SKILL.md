---
name: ectd-lifecycle-consistency-auditor
description: Review eCTD lifecycle operations (replace/append/delete) for semantic consistency — that each operation logically matches the content it acts on and references a valid prior leaf. Use when reviewing eCTD sequences.
---

# eCTD Lifecycle Consistency Auditor

## Overview

Complements technical eCTD lifecycle validation with content-level reasoning:
does a `replace` point at a plausible prior document, does an `append` attach to
a compatible target, is a lifecycle operation consistent with the document type
it acts on? Requires an eCTD backbone. Findings are **advisory**.

## Working mode

```bash
python -m subreview.cli extract --package <SEQUENCE_PATH>
python -m subreview.cli payload --package <SEQUENCE_PATH> --check ectd_lifecycle
```

## Input payload

```json
{
  "submission_id": "...", "regulator": "FDA", "sequence": "0000",
  "leaves": [
    {"id": "L-m5-define-adam", "operation": "replace",
     "modified_leaf_id": "L-m5-define-adam-old",
     "title": "ADaM define.xml", "module_path": ["m5"], "href": "...",
     "target_title": "title of the referenced prior leaf, or null if not found in-sequence"}
  ],
  "known_leaf_ids": ["L-...", "..."]
}
```

## Required output

Return ONLY JSON validating skills/shared/findings_schema.json. Categories:

- `"Lifecycle inconsistency"` — operation/target mismatch (e.g. a dataset `append` onto a study report; `replace`/`append`/`delete` whose `modified_leaf_id` is not a known leaf).
- `"Out-of-date content"` — replacement whose title/content suggests it does not actually supersede the referenced target.
- `"Ambiguous update"` — operation intent unclear.

`finding_id` prefix: `ECTDLIFE-`.

## Process

1. For replace/append/delete, confirm `modified_leaf_id` is present in `known_leaf_ids`; if not, flag Lifecycle inconsistency.
2. Check the operation makes sense for the document types involved (compare titles/module paths of leaf and its target).
3. `new` leaves need no target. Verbatim evidence (leaf id, operation, titles).
