# CLAUDE.md — guidance for Claude Code / Cowork in this repo

This repo performs **semantic** review of M5 clinical submission data packages.
Findings are always **advisory** and complement deterministic tools (P21, define
conformance, hyperlink checks) — they never replace them.

## Absolute rules

1. **Never read dataset rows.** `.xpt` / `.sas7bdat` are read metadata-only via
   `subreview.extract.xpt_meta.read_dataset_metadata` (pyreadstat
   `metadataonly=True`). Do NOT load these files with pandas/pyreadstat in a way
   that reads rows, and do NOT open them to inspect values.
2. **Never emit real patient IDs.** Document text is pseudonymized during
   extraction. If you handle raw text yourself, run it through
   `subreview.extract.pid_scrub.PidScrubber` first. Treat `SUBJ-XXXXXX` tokens
   as opaque.
3. **Evidence must be verbatim** and every finding must cite a source + location.

## How to run a check interactively

```bash
# 1. Extract (cached by package fingerprint; --force-reread to rebuild)
python -m subreview.cli extract --package <PACKAGE_PATH> [--docs <SAP_FOLDER>]

# 2. Build the payload for the check you want
python -m subreview.cli payload --package <PACKAGE_PATH> --check adam   # or sdtm | xdoc
```

Then load the matching `skills/<name>/SKILL.md`, read the emitted
`payload_<check>.json` from the cache dir, apply the skill's instructions, and
return findings JSON conforming to `skills/shared/findings_schema.json`.

For a full automated run (all skills → bundle → Excel), use:

```bash
python -m subreview.cli run --package <PACKAGE_PATH> --checks all
# add --mock to test the pipeline without API calls
```

## Skills

- `adam-derivation-consistency` — ADaM derivation formula/text mismatches.
- `sdtm-define-alignment` — SDTM dataset ↔ define.xml drift.
- `submission-cross-document-alignment` — SAP / addendum / ADRG / define conflicts.
- `submission-issue-bundler` — group findings by concept with risk tags.

Each `SKILL.md` documents its exact input payload and output schema. Follow them
literally; return only JSON when asked for findings.

## Repo map

- `src/subreview/extract/` — deterministic extraction (define.xml v1.0 & v2.x,
  xpt metadata, docs, PID scrub). Cache under `<package>/.subreview-cache/`.
- `src/subreview/payloads.py` — turns cache into skill payloads.
- `src/subreview/api_client.py` — Messages API client (chunking, JSON validation).
- `src/subreview/report_xlsx.py` — findings JSON → Excel.
- `skills/` — the SKILL.md files, shared across CLI and Claude Code.
- `runs/` — per-run audit trail. `tests/` — safety tests + dummy-doc generator.

## Git

When committing in this repo, use the user's identity (Jayant), not an assistant
name, in the commit author/message.
