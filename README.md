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

**→ For step-by-step run instructions (Python CLI and Claude Code), see [RUNNING.md](RUNNING.md).**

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

## Checks implemented

`--checks all` runs every Phase 1 + Phase 2 check except `hyperlink` (opt-in,
needs a link-checker file). Pass a comma list to select, e.g.
`--checks adam,sdtm_ct` or `--checks all,hyperlink`.

**Phase 1**

| Check | Skill | What it finds |
|---|---|---|
| `adam` | adam-derivation-consistency | Formula/sign/condition mismatches in ADaM derivations across define & ADRG |
| `sdtm` | sdtm-define-alignment | Label/description/origin/codelist drift between SDTM datasets and define.xml |
| `xdoc` | submission-cross-document-alignment | Endpoint/population/method conflicts across SAP, addendum, ADRG, define |
| (auto) | submission-issue-bundler | Groups findings into risk-tagged bundles for the report |

**Phase 2**

| Check | Skill | What it finds |
|---|---|---|
| `adam_ct` | ct-semantic-alignment | ADaM label ↔ codelist ↔ concept mismatches |
| `adam_scope` | submission-scope-auditor | Planned analyses vs ADaM/define representation; orphaned content |
| `sdtm_struct` | sdtm-domain-structure-consistency | Domain/variable-role misuse vs SDTM class intent |
| `sdtm_scope` | sdtm-scope-auditor | Planned collections vs delivered SDTM domains |
| `sdtm_ct` | sdtm-ct-semantic-alignment | SDTM CT codelist/value usage vs intended concept |
| `hyperlink` | hyperlink-semantic-auditor | Anchor/context vs target content (consumes your link-checker output via `--links`) |

**Hyperlink check** — point it at your existing checker's output:
```bash
subreview run --package <PKG> --checks hyperlink --links linkcheck.json   # or .csv
```
Map your checker's columns to the fields documented in
`skills/hyperlink-semantic-auditor/SKILL.md`. Without `--links` it falls back to
define.xml `leaf` href/title pairs (weak checks only).

**Phase 3** (opt-in; needs a full eCTD sequence with `index.xml`, Module 2, a
mapping spec, or QC logs — run `--checks ectd` to include all four findings
checks)

| Check | Skill | What it finds |
|---|---|---|
| `sdtm_transform` | sdtm-transform-spec-auditor | Ambiguous / contradictory / incomplete raw→SDTM mapping rules |
| `ectd_scope` | ectd-module-scope-auditor | Missing / orphaned CTD modules & sections vs plan |
| `ectd_lifecycle` | ectd-lifecycle-consistency-auditor | replace/append/delete operations whose target or intent is inconsistent |
| `ectd_narrative` | ectd-clinical-narrative-alignment | Module 2 claims contradicting the Module 5 CSR/narratives |

```bash
subreview run --package <SEQUENCE> --checks all,ectd        # everything applicable
subreview run --package <SEQUENCE> --checks ectd            # just the eCTD-level checks
```

**Review-feedback miner** (offline design tool — outputs check-design patterns,
not per-submission findings):
```bash
subreview mine --logs qc-log.csv        # CSV or JSON of historical QC entries
```

Checks whose required inputs are absent are skipped with a message, so
`--checks all,ectd` is safe to run against an M5-only package. Generate the
Phase-3 dummy fixtures for testing with
`python tests/make_ectd_fixtures.py <package>`.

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
