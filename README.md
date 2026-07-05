# submission-review

Agentic, skills-based **semantic** review of clinical submission (M5) data
packages. Complements your existing deterministic checks (Pinnacle 21, define
conformance, hyperlink integrity) with judgment-based advisory findings —
derivation consistency, define/dataset alignment, and cross-document alignment
(SAP / SAP-addendum / ADRG / define) — backed by verbatim evidence.

Built to run **two ways** from the same skills:

- **Python CLI / Agent SDK** — batch validation runs, scriptable in your pipeline.
- **Claude Code** — interactive: point it at a package and ask it to check.

## Design principles

1. **Deterministic-first.** Hard rules stay in Python/P21. Skills only reason
   over text where judgment is needed. Every finding is `advisory`.
2. **Data minimization & privacy.** Dataset files (`.xpt`/`.sas7bdat`) are read
   **metadata-only — never rows** (enforced in code and by a unit test).
   Patient IDs found in documents are replaced with stable pseudonyms
   (`SUBJ-XXXXXX`) before anything leaves the machine.
3. **Reproducible & auditable.** Every run logs its inputs, outputs, model, and
   package fingerprint under `runs/<id>_<timestamp>/`.
4. **Parse once.** Extraction is cached by package fingerprint; `--force-reread`
   rebuilds from scratch.

## Install

```bash
cd submission-review
pip install -e .            # add ".[dev]" for tests + dummy-doc generator
```

## Configure (env vars)

| Var | Purpose | Default |
|---|---|---|
| `ANTHROPIC_API_KEY` | API key (required for live runs) | — |
| `ANTHROPIC_BASE_URL` | company API gateway, if any | Anthropic default |
| `SUBREVIEW_MODEL` | model id | `claude-opus-4-8` |
| `SUBREVIEW_PID_SALT` | fixed salt → stable pseudonyms across runs | dev default |

Model can also be set per-run with `--model`. To run through Bedrock/Vertex,
point `ANTHROPIC_BASE_URL` at your gateway (or swap the client in
`api_client.py`).

## Use — Python CLI

```bash
# 1. Extract (cached). Optional --docs points to a side folder of SAP/CSR PDFs.
subreview extract --package /path/to/900172 [--docs /path/to/sap] [--force-reread]

# 2. Full run: extract → skills → bundle → Excel report
subreview run --package /path/to/900172 --checks all --submission-id STUDY123

# Pipeline test without an API key (synthetic findings):
subreview run --package /path/to/900172 --mock

# Pick checks / model:
subreview run --package /path/to/900172 --checks adam,xdoc --model claude-sonnet-5

# Inspect a single skill's payload:
subreview payload --package /path/to/900172 --check adam --out adam.json

# Rebuild the Excel from an existing run's findings.json:
subreview report --run runs/STUDY123_20260705_1200
```

Outputs land in `runs/<submission>_<timestamp>/`:
`findings.json` (source of truth), `bundles.json`, `manifest.json`,
`review-report.xlsx`, and `io/` (per-skill inputs & outputs for audit).

## Use — Claude Code

From the repo, tell Claude Code e.g. *"Check the ADaM derivations in
/path/to/900172"*. It reads `CLAUDE.md`, runs `subreview extract`, builds the
payload, and applies the relevant `skills/*/SKILL.md`. Same skills, same
safety guarantees.

## Checks implemented (Phase 1)

| Check (`--check`) | Skill | What it finds |
|---|---|---|
| `adam` | adam-derivation-consistency | Formula/sign/condition mismatches in ADaM derivations across define & ADRG |
| `sdtm` | sdtm-define-alignment | Label/description/origin/codelist drift between SDTM datasets and define.xml |
| `xdoc` | submission-cross-document-alignment | Endpoint/population/method conflicts across SAP, addendum, ADRG, define |
| (auto) | submission-issue-bundler | Groups findings into risk-tagged bundles for the report |

Phases 2–3 (more SDTM/ADaM auditors, hyperlink-semantic on top of your existing
hyperlink output, full-eCTD scope/lifecycle) are scoped in `../PLAN.md`.

## Output formats

Excel workbook now (Summary + Bundles + one sheet per skill, filterable, with a
blank Disposition column). JSON is always written. **TODO:** Markdown summary
and HTML dashboard (generate from the same `findings.json`).

## Safety notes for company data

- The metadata-only guarantee is enforced by `pyreadstat(..., metadataonly=True)`
  plus an assertion and a unit test (`test_xpt_reads_zero_rows`).
- Set a secret `SUBREVIEW_PID_SALT` in your environment so pseudonyms are stable
  but the mapping is not reproducible by anyone without the salt. The real→token
  map lives only in memory during a run and is never written to disk.
- Review `skills/*/SKILL.md` and `src/subreview/config.py` `DEFAULT_PID_PATTERNS`
  and extend the patterns to your company's USUBJID/SUBJID conventions before
  first production use.

## Tests

```bash
pip install -e ".[dev]"
pytest -q                                   # core safety + parsing tests
python tests/make_dummy_docs.py <adam_datasets_dir>   # (re)generate dummy SAP/ADRG
```

See `tests/PLANTED_ISSUES.md` for the ground-truth issues the dummy docs
contain, used to validate the checks find real problems without inventing
false positives.
