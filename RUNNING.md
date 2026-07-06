# Running submission-review

Two ways to run the same skills: the **Python CLI** (batch, scriptable, Agent
SDK) and **Claude Code** (interactive). Both read the same `skills/` and enforce
the same safety guarantees (dataset metadata only, patient-ID pseudonyms).

---

## One-time setup

```bash
cd submission-review
pip install -e .            # add ".[dev]" for tests + the dummy-fixture generators
```

Set environment variables (a company API gateway and model are both optional):

```bash
export ANTHROPIC_API_KEY="sk-..."            # required for live runs
export ANTHROPIC_BASE_URL="https://your-gateway"   # optional company gateway
export SUBREVIEW_MODEL="claude-opus-4-8"     # optional; this is the default
export SUBREVIEW_PID_SALT="<your-secret>"    # keep patient-ID pseudonyms stable & private
```

Before the first production run, extend `DEFAULT_PID_PATTERNS` in
`src/subreview/config.py` to match your company's USUBJID/SUBJID format.

---

## A. Python CLI

> If `subreview` isn't found after install, either add `~/.local/bin` to your
> PATH or use the module form: replace `subreview` with `python -m subreview.cli`
> in any command below (e.g. `python -m subreview.cli run --package ...`).

```bash
# Smoke-test the whole pipeline with NO API calls (synthetic findings):
subreview run --package /path/to/PACKAGE --mock

# Real run — Phase 1 + 2 checks, then the Excel report:
subreview run --package /path/to/PACKAGE --checks all --submission-id STUDY123

# Include the eCTD-level (Phase 3) checks (skipped automatically if inputs absent):
subreview run --package /path/to/PACKAGE --checks all,ectd --submission-id STUDY123

# Cross-doc checks with SAP/CSR in a side folder; override the model:
subreview run --package /path/to/PACKAGE --docs /path/to/sap \
              --checks all --model claude-sonnet-5

# Hyperlink check on your existing link-checker output:
subreview run --package /path/to/PACKAGE --checks hyperlink --links linkcheck.json

# Offline: mine historical QC logs into check-design patterns:
subreview mine --logs qc-log.csv

# Utilities:
subreview extract --package /path/to/PACKAGE [--force-reread]   # (re)build the cache
subreview payload --package /path/to/PACKAGE --check adam       # inspect one payload
subreview report  --run runs/STUDY123_20260705_1200            # rebuild Excel from findings.json
```

Also callable from Python / an Agent SDK script:

```python
from subreview.cli import main
main(["run", "--package", "/path/to/PACKAGE", "--checks", "all", "--mock"])
```

Outputs go to `runs/<submission>_<timestamp>/`: `findings.json` (source of
truth), `bundles.json`, `manifest.json`, `review-report.xlsx`, and `io/`
(per-skill inputs/outputs for audit).

---

## B. Claude Code (interactive)

From the repo root, launch Claude Code and just describe the task — it reads
`CLAUDE.md` and drives the same CLI + skills. Examples:

```
> Check the ADaM derivations in /path/to/PACKAGE
> Run all semantic checks on /path/to/PACKAGE and give me the Excel report
> Are the SAP and ADRG consistent for /path/to/PACKAGE?
> Mine tests/.../qc-log.csv for recurring review patterns
```

Under the hood Claude Code will:

1. `subreview extract --package <PACKAGE>` (cached; metadata-only, IDs scrubbed).
2. `subreview payload --package <PACKAGE> --check <adam|sdtm|xdoc|...>`.
3. Apply the matching `skills/<name>/SKILL.md` and return findings JSON.

Or hand it the whole thing: *"run `subreview run --package <PACKAGE> --checks
all` and summarize the high-risk bundles."*

The safety rules in `CLAUDE.md` (never read dataset rows, never emit real
patient IDs, evidence must be verbatim) apply to interactive runs too.

---

## Which checks run

- `--checks all` → Phase 1 + 2 (8 checks). Safe on any M5 package.
- `--checks all,ectd` → also the 4 eCTD/full-sequence checks; each self-skips if its input (backbone, Module 2, mapping spec) is missing.
- `--checks hyperlink` → opt-in; needs `--links <your link-checker output>`.
- `subreview mine` → offline QC-log analysis, separate from a submission run.

See `README.md` for the full check table and `PLAN.md` (repo parent) for scope
and remaining TODOs (Markdown/HTML reports, finalizing the hyperlink column map).

---

## Testing

```bash
pip install -e ".[dev]"
pytest -q                                             # 14 safety + parsing tests
python tests/make_dummy_docs.py <adam_datasets_dir>   # regenerate dummy SAP/ADRG
python tests/make_ectd_fixtures.py <package_root>     # regenerate dummy eCTD fixtures
```

Ground-truth planted issues: `tests/PLANTED_ISSUES.md` and
`tests/PLANTED_ISSUES_ECTD.md`.
