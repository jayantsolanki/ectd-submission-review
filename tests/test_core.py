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
