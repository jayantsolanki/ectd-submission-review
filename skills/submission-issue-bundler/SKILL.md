---
name: submission-issue-bundler
description: Group advisory findings from submission-review skills into reviewer-friendly bundles with risk levels. Use after running semantic checks to organize findings for the QC report — never invents new evidence.
---

# Submission Issue Bundler

## Overview

Take raw advisory findings from the other skills and group related ones into bundles a human reviewer can process as units (e.g., all findings touching the primary endpoint). Assign qualitative risk. You must NOT invent findings, alter evidence, or drop findings.

## Input payload

```json
{
  "submission_id": "...",
  "regulator": "FDA",
  "findings": [
    {"finding_id": "...", "skill_name": "...", "category": "...", "severity": "advisory",
     "dataset": null, "variable": null, "summary": "...", "evidence": [...]}
  ],
  "risk_config": {"Formula bug": "high", "Unreflected amendment": "high", "Label mismatch": "low"}
}
```

## Required output

Return ONLY JSON:

```json
{
  "bundles": [
    {"bundle_id": "B-001", "title": "Primary endpoint derivation and description", "risk_level": "high",
     "finding_ids": ["ADAMDRV-001", "XDOC-002"],
     "summary": "2-3 sentences a reviewer reads first: what is inconsistent, where, why it matters for FDA review"}
  ],
  "unbundled_findings": ["SDTMDEF-004"]
}
```

## Process

1. Group by shared concept (same endpoint/population/variable/dataset), not merely same category.
2. Risk: use `risk_config` when a category is mapped; otherwise judge conservatively — anything touching primary/secondary endpoints or safety analyses is at least "medium".
3. Every input finding_id appears exactly once: in one bundle or in `unbundled_findings`.
4. Bundle summaries may synthesize across findings but must not introduce facts absent from the evidence.
