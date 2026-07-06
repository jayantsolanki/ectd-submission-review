"""Inventory an M5 data package: classify every file by role.

Handles both full m5 trees (m5/datasets/<study>/analysis/adam/...,
m5/datasets/<study>/tabulations/sdtm/...) and flat component folders.
"""

from __future__ import annotations

from pathlib import Path

from ..cache import iter_package_files
from ..config import DOC_ROLES

DATASET_EXTS = {".xpt", ".sas7bdat"}
DOC_EXTS = {".pdf", ".txt", ".md", ".docx"}


def _standard(path_lower: str) -> str | None:
    if "/adam/" in path_lower or "/analysis/" in path_lower or path_lower.startswith("adam"):
        return "ADaM"
    if "/sdtm/" in path_lower or "/tabulations/" in path_lower or path_lower.startswith("sdtm"):
        return "SDTM"
    name = Path(path_lower).stem
    if name.startswith(("ad", "ax")):
        return "ADaM"
    return "SDTM"


def scan_package(package: Path) -> dict:
    package = Path(package)
    inv = {
        "package_root": str(package),
        "defines": [],       # {path, standard}
        "datasets": [],      # {path, standard, name, format}
        "documents": [],     # {path, role}
        "programs": [],      # {path}
        "backbones": [],     # {path, kind: ectd|regional}
        "other": [],
    }
    for p in iter_package_files(package):
        rel = str(p.relative_to(package)).replace("\\", "/")
        low = rel.lower()
        ext = p.suffix.lower()
        stem = p.stem.lower()
        if p.name.lower() == "index.xml":
            inv["backbones"].append({"path": rel, "kind": "ectd"})
        elif p.name.lower().endswith("regional.xml") or stem in ("us-regional", "eu-regional", "regional"):
            inv["backbones"].append({"path": rel, "kind": "regional"})
        elif p.name.lower() == "define.xml":
            inv["defines"].append({"path": rel, "standard": _standard(low)})
        elif ext in DATASET_EXTS:
            inv["datasets"].append(
                {"path": rel, "standard": _standard(low), "name": p.stem.lower(), "format": ext.lstrip(".")}
            )
        elif ext == ".sas":
            inv["programs"].append({"path": rel})
        elif ext in DOC_EXTS:
            role = DOC_ROLES.get(stem)
            if role is None:
                # fuzzy: sap-v2, adrg_final, csr-body ...
                for key, r in DOC_ROLES.items():
                    if stem.startswith(key) or key in stem:
                        role = r
                        break
            inv["documents"].append({"path": rel, "role": role or "OTHER"})
        else:
            inv["other"].append(rel)
    return inv
