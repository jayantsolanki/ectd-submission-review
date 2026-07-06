---
name: review-feedback-miner
description: Analyze historical QC logs and reviewer comments to extract recurring issue patterns and propose new check categories and input fields for the other review skills. Offline design-refinement tool, not a per-submission check.
---

# Review Feedback Miner

## Overview

Offline tool. Reads a corpus of historical QC-log entries and reviewer comments,
clusters them into recurring patterns, and recommends which review skills and
input fields should cover each pattern. Output is design guidance, **not**
per-submission findings — so it has its own output schema (`patterns`), not the
findings schema.

## Working mode

```bash
python -m subreview.cli mine --logs qc-log.csv            # CSV or JSON
```

## Input payload

```json
{
  "corpus_id": "...",
  "entries": [
    {"entry_id": "Q1", "category": "Derivation", "source": "QC review",
     "location": "ADQSADAS.CHG", "snippet": "CHG sign reversed vs SAP", "metadata": {}}
  ]
}
```

## Required output

Return ONLY this JSON object:

```json
{
  "patterns": [
    {
      "pattern_id": "P1", "name": "Sign/direction errors in change-from-baseline",
      "description": "Recurring CHG derivations with reversed sign vs SAP.",
      "example_entries": ["Q1", "Q5"],
      "recommended_category": "Formula bug",
      "recommended_skills": ["adam-derivation-consistency"],
      "recommended_fields": ["code_pseudo", "adrg_text"]
    }
  ],
  "notes": ["free-text recommendations for refining skills/orchestrator"]
}
```

## Process

1. Cluster entries by textual similarity and existing category.
2. Summarize each cluster into a named pattern with example entry ids.
3. Map each pattern to the skill(s) and input field(s) that should catch it.
4. Add free-text `notes` proposing new categories or payload fields where gaps exist.
