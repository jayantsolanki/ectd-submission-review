"""Core safety + correctness tests. Run: pytest tests/test_core.py -q"""

import os
from pathlib import Path

import pytest

from subreview.config import Config
from subreview.extract.pid_scrub import PidScrubber
from subreview.extract.xpt_meta import read_dataset_metadata
from subreview.extract.define_xml import parse_define

PKG = Path(__file__).resolve().parents[1].parent / "test-packages" / "900172"
ADAM = PKG / "m5/datasets/cdiscpilot01/analysis/adam/datasets"
SDTM = PKG / "m5/datasets/cdiscpilot01/tabulations/sdtm"
HAVE_PKG = ADAM.exists()
pkgmark = pytest.mark.skipif(not HAVE_PKG, reason="pilot package not present")


# ---- DATA POLICY: metadata only, never rows -----------------------------
@pkgmark
def test_xpt_reads_zero_rows():
    meta = read_dataset_metadata(ADAM / "adsl.xpt")
    assert meta["n_variables"] > 0
    assert "variables" in meta
    # returned structure carries no cell values, only var-level metadata keys
    for v in meta["variables"]:
        assert set(v).issubset({"name", "label", "type", "format"})


@pkgmark
def test_xpt_never_returns_cell_values():
    """Ensure no data payload key ever appears in metadata output."""
    meta = read_dataset_metadata(SDTM / "dm.xpt")
    import json
    blob = json.dumps(meta)
    # header row count is fine, but there must be no 'values'/'data'/'rows' arrays
    assert '"data"' not in blob and '"rows":' not in blob and '"values"' not in blob


# ---- PID scrubber --------------------------------------------------------
def test_pid_scrub_deterministic_and_irreversible():
    s = PidScrubber([r"\b\d{2}-\d{3}-\d{4}\b"], salt="unit-salt")
    a = s.scrub("Subject 01-701-1015 completed; see 01-701-1015 again.")
    assert "01-701-1015" not in a
    tok = s.token("01-701-1015")
    assert a.count(tok) == 2                       # same id -> same token
    assert tok.startswith("SUBJ-")
    # different salt -> different token
    s2 = PidScrubber([r"\b\d{2}-\d{3}-\d{4}\b"], salt="other-salt")
    assert s2.token("01-701-1015") != tok


def test_pid_scrub_nested_objects():
    s = PidScrubber([r"\bSUBJ\d+\b"], salt="x")
    obj = {"a": ["SUBJ123", {"b": "hello SUBJ123"}], "c": 5}
    out = s.scrub_obj(obj)
    assert "SUBJ123" not in str(out)
    assert out["c"] == 5


def test_default_patterns_catch_pilot_ids():
    cfg = Config()
    s = PidScrubber(cfg.pid_patterns, cfg.pid_salt)
    assert "01-701-1015" not in s.scrub("Subject 01-701-1015 enrolled")
    assert "CDISCPILOT01-701-1015" not in s.scrub("id CDISCPILOT01-701-1015 here")


# ---- define.xml parsing (v1.0 pilot) ------------------------------------
@pkgmark
def test_parse_adam_define_v1():
    d = parse_define(ADAM / "define.xml")
    assert d["define_version"] == "1.0"
    assert d["study_name"] == "CDISCPILOT01"
    names = {ds["name"] for ds in d["datasets"]}
    assert {"ADSL", "ADAE", "ADTTE"}.issubset(names)
    # every variable resolvable; derivation available via comment fallback
    assert len(d["variables"]) > 100
    adsl_usubjid = [v for v in d["variables"] if v["dataset"] == "ADSL" and v["name"] == "USUBJID"]
    assert adsl_usubjid and adsl_usubjid[0]["comment"]


@pkgmark
def test_parse_sdtm_define_v1():
    d = parse_define(SDTM / "define.xml")
    names = {ds["name"] for ds in d["datasets"]}
    assert "AE" in names and "DM" in names
    assert len(d["codelists"]) > 0


@pkgmark
def test_parse_captures_role_and_codelist_name():
    d = parse_define(SDTM / "define.xml")
    roles = {v.get("role") for v in d["variables"] if v.get("role")}
    assert "IDENTIFIER" in roles and "TIMING" in roles
    assert any(v.get("codelist_name") for v in d["variables"])


# ---- Phase-2 payload builders (all produce valid, chunkable payloads) ----
@pkgmark
def test_all_phase2_builders_run():
    from subreview.cache import ExtractionCache
    from subreview.config import Config
    from subreview.extract.runner import extract_package
    from subreview.payloads import BUILDERS, DEFAULT_CHECKS

    cfg = Config()
    cache = extract_package(PKG, cfg, force=False, verbose=False)
    for check in DEFAULT_CHECKS:
        _, builder = BUILDERS[check]
        payload = builder(cache, "CDISCPILOT01", "FDA")
        assert payload["submission_id"] == "CDISCPILOT01"
        # each has at least one non-empty primary array
        arrays = [v for k, v in payload.items() if isinstance(v, list)]
        assert any(len(a) > 0 for a in arrays), f"{check} produced empty payload"


@pkgmark
def test_hyperlink_builder_fallback_to_leaves():
    from subreview.extract.runner import extract_package
    from subreview.config import Config
    from subreview.payloads import build_hyperlink_payload

    cache = extract_package(PKG, Config(), force=False, verbose=False)
    payload = build_hyperlink_payload(cache, "CDISCPILOT01", "FDA", links_file=None)
    assert "links" in payload  # falls back to define.xml leaves


# ---- Phase-3: eCTD backbone + builders -----------------------------------
HAVE_BACKBONE = (PKG / "index.xml").exists()
bbmark = pytest.mark.skipif(not HAVE_BACKBONE, reason="run make_ectd_fixtures.py first")


@bbmark
def test_ectd_backbone_parses_operations():
    from subreview.extract.ectd_backbone import parse_ectd_backbone
    b = parse_ectd_backbone(PKG / "index.xml")
    ops = b["operations_summary"]
    assert ops["replace"] >= 1 and ops["append"] >= 1
    ids = {leaf["id"] for leaf in b["leaves"]}
    # planted: a replace references a leaf id not in the sequence
    dangling = [l for l in b["leaves"] if l["operation"] in ("replace", "append")
                and l["modified_leaf_id"] and l["modified_leaf_id"] not in ids]
    assert dangling, "expected at least one dangling lifecycle reference"


@bbmark
def test_phase3_builders_run():
    from subreview.extract.runner import extract_package
    from subreview.config import Config
    from subreview.payloads import BUILDERS, ECTD_CHECKS

    cache = extract_package(PKG, Config(), force=True, verbose=False)
    for check in ECTD_CHECKS:
        _, builder = BUILDERS[check]
        payload = builder(cache, "CDISCPILOT01", "FDA")
        arrays = [v for v in payload.values() if isinstance(v, list)]
        assert any(len(a) > 0 for a in arrays), f"{check} produced empty payload"


@bbmark
def test_csr_narratives_are_scrubbed():
    """Real subject IDs in narratives.txt must not survive into the cache."""
    import glob
    from subreview.extract.runner import extract_package
    from subreview.config import Config

    extract_package(PKG, Config(), force=True, verbose=False)
    docs = glob.glob(str(PKG / ".subreview-cache" / "*" / "documents.json"))
    assert docs
    blob = open(docs[0]).read()
    for real in ("01-701-1083", "01-701-1211", "01-701-1445"):
        assert real not in blob, f"unscrubbed subject id {real} in cache"


def test_miner_payload_from_csv(tmp_path):
    import csv
    from subreview.payloads import build_miner_payload

    p = tmp_path / "qc.csv"
    with open(p, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["entry_id", "category", "snippet"])
        w.writeheader()
        w.writerow({"entry_id": "Q1", "category": "Derivation", "snippet": "sign flip"})
    payload = build_miner_payload(str(p))
    assert payload["entries"][0]["entry_id"] == "Q1"
