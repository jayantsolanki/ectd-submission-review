"""Extraction orchestrator: package → cached normalized JSON.

Cache artifacts (all PID-scrubbed before write):
  inventory.json      file classification
  define_adam.json    parsed ADaM define.xml (if present)
  define_sdtm.json    parsed SDTM define.xml (if present)
  datasets_meta.json  metadata-only info for every .xpt/.sas7bdat
  documents.json      sectioned text of ADRG/SDRG/SAP/CSR/etc.
"""

from __future__ import annotations

from pathlib import Path

from ..cache import ExtractionCache
from ..config import Config
from .define_xml import parse_define
from .docs import extract_documents
from .ectd_backbone import parse_ectd_backbone
from .package_scan import scan_package
from .pid_scrub import PidScrubber
from .xpt_meta import read_dataset_metadata


def extract_package(package: Path, cfg: Config | None = None, force: bool = False,
                    docs_path: Path | None = None, verbose: bool = True) -> ExtractionCache:
    cfg = cfg or Config()
    package = Path(package)
    cache = ExtractionCache(package, force=force)
    scrub = PidScrubber(cfg.pid_patterns, cfg.pid_salt)

    def log(msg):
        if verbose:
            print(f"[extract] {msg}")

    if not cache.has("inventory"):
        inv = scan_package(package)
        # optional side folder with SAP/CSR etc.
        if docs_path:
            side = scan_package(Path(docs_path))
            for d in side["documents"]:
                inv["documents"].append({"path": str(Path(docs_path) / d["path"]), "role": d["role"], "external": True})
        cache.save("inventory", inv)
        log(f"inventory: {len(inv['defines'])} defines, {len(inv['datasets'])} datasets, {len(inv['documents'])} documents")
    inv = cache.load("inventory")

    for entry in inv["defines"]:
        key = f"define_{entry['standard'].lower()}"
        if not cache.has(key):
            parsed = parse_define(package / entry["path"])
            parsed["standard"] = entry["standard"]
            parsed["package_path"] = entry["path"]
            cache.save(key, scrub.scrub_obj(parsed))
            log(f"{key}: v{parsed['define_version']}, {len(parsed['datasets'])} datasets, {len(parsed['variables'])} variables")

    if inv.get("backbones") and not cache.has("ectd_backbone"):
        for bb in inv["backbones"]:
            if bb["kind"] == "ectd":
                try:
                    parsed = parse_ectd_backbone(package / bb["path"])
                    cache.save("ectd_backbone", scrub.scrub_obj(parsed))
                    log(f"ectd_backbone: seq {parsed['sequence']}, {len(parsed['leaves'])} leaves, ops {parsed['operations_summary']}")
                except Exception as e:
                    log(f"ectd_backbone: parse error {e}")
                break

    if not cache.has("datasets_meta"):
        metas = []
        for d in inv["datasets"]:
            try:
                m = read_dataset_metadata(package / d["path"])
                m["standard"] = d["standard"]
                m["package_path"] = d["path"]
                metas.append(m)
            except Exception as e:
                metas.append({"package_path": d["path"], "standard": d["standard"], "error": str(e)})
        cache.save("datasets_meta", scrub.scrub_obj(metas))
        log(f"datasets_meta: {len(metas)} datasets (metadata only — no rows read)")

    if not cache.has("documents"):
        docs = []
        for d in inv["documents"]:
            root = Path("/") if Path(d["path"]).is_absolute() else package
            docs.extend(extract_documents(root, [d]))
        cache.save("documents", scrub.scrub_obj(docs))
        n_err = sum(1 for x in docs if x.get("error"))
        log(f"documents: {len(docs)} extracted ({n_err} errors), PID-scrubbed ({len(scrub.seen)} unique IDs tokenized)")

    return cache
