---
name: sdtm-scope-auditor
description: Ensure SDTM domains are in-scope relative to protocol/SAP/ADRG planned data collections, and that key planned collections are represented as SDTM domains. Use when reviewing SDTM packages for scope alignment.
---

# SDTM Scope Auditor

## Overview

Compare planned data collections (protocol/SAP/ADRG) against the SDTM domains
delivered. Flags planned collections with no SDTM representation and domains
whose purpose matches no planned collection. Findings are **advisory**.

## Working modes

**Mode B — interactive:**
```bash
python -m subreview.cli extract --package <PACKAGE_PATH> [--docs <SAP_FOLDER>]
python -m subreview.cli payload --package <PACKAGE_PATH> --check sdtm_scope
```

## Input payload

```json
{
  "submission_id": "...", "regulator": "FDA",
  "planned_collections": [
    {"collection_id": "C1", "label": "Adverse events",
     "sources": [{"artifact_type": "SAP", "location": "§2.2", "snippet": "..."}]}
  ],
  "sdtm_domains": [
    {"domain_name": "AE", "class": "EVENTS", "purpose": "define/label description"}
  ]
}
```

## Required output

Return ONLY JSON validating skills/shared/findings_schema.json. Categories:

- `"Missing domain"` — planned collection with no matching SDTM domain.
- `"Orphaned domain"` — domain whose purpose matches no planned collection.
- `"Scope mismatch"` — protocol/SAP vs ADRG disagree on SDTM coverage.

`finding_id` prefix: `SDTMSCOPE-`. Set `dataset` to the domain when relevant.

## Process

1. Map planned collections to domains by concept.
2. Flag unrepresented planned collections and unexplained domains.
3. Do NOT flag trial-design/special-purpose domains (TS, TA, TE, TI, TV, DM, SV, SE, RELREC, SUPP--) as orphaned — they are standard infrastructure.
4. Verbatim evidence.
