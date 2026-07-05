---
name: hyperlink-semantic-auditor
description: Verify that hyperlink anchor text and surrounding prose accurately describe the linked target (table, figure, listing, section), beyond link integrity. Use when reviewing submission documents for misleading or out-of-date references.
---

# Hyperlink Semantic Auditor

## Overview

Deterministic tools (including your existing hyperlink checker) confirm a link
exists and resolves. This skill checks whether the link's **anchor text and
context actually describe what the target contains** — catching links that
resolve correctly but point at the wrong or outdated content. Findings are
**advisory**.

## Input source

This skill consumes the output of an existing link checker. Provide a links file
via `--links <PATH>` (JSON or CSV). Expected normalized fields per link (map your
checker's columns to these):

```json
{
  "submission_id": "...", "regulator": "FDA",
  "links": [
    {
      "link_id": "L1",
      "source_file": "adrg.pdf", "anchor_text": "Table 14-3.01",
      "source_context_before": "...prose before the link...",
      "source_context_after": "...prose after the link...",
      "target_file": "t-14-3-01.pdf", "target_type": "table",
      "target_caption": "Summary of Adverse Events by System Organ Class",
      "target_snippet": "first lines / caption of the target"
    }
  ]
}
```

If no links file is supplied, the runner falls back to define.xml `leaf`
href/title pairs, which support only weak title-vs-anchor checks.

## Working mode

```bash
python -m subreview.cli payload --package <PACKAGE_PATH> --check hyperlink --links linkcheck.json
python -m subreview.cli run --package <PACKAGE_PATH> --checks hyperlink --links linkcheck.json
```

## Required output

Return ONLY JSON validating skills/shared/findings_schema.json. Categories:

- `"Wrong target content"` — anchor/context describes something the target isn't.
- `"Misleading description"` — anchor text overstates/understates the target.
- `"Out-of-date reference"` — reference appears to point at a superseded version.

`finding_id` prefix: `HLINK-`.

## Process

1. For each link, compare anchor text + surrounding context against target caption/snippet.
2. Flag semantic mismatches only; link existence/target validity are assumed already checked deterministically.
3. Verbatim evidence from both source context and target.
