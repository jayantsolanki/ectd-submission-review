"""Parse an eCTD backbone (index.xml) and regional backbone.

Namespace-agnostic (matches local names) so ICH/US/EU variations parse.
Output:

{
  "sequence": "0000",
  "dtd_version": "...",
  "leaves": [
     {"id", "operation", "modified_leaf_id", "checksum", "href",
      "title", "module_path": ["m5","53-clin-stud-rep",...]}
  ],
  "modules": {"m1": [leaf_id,...], "m2": [...], ...},
  "operations_summary": {"new": n, "replace": n, "append": n, "delete": n}
}

The eCTD backbone nests <m1>/<m2>/.../<leaf> elements; leaf carries
operation, xlink:href, and an optional modified-file reference for lifecycle
operations (replace/append/delete).
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _attr(el, name, default=""):
    for k, v in el.attrib.items():
        if _local(k) == name:
            return v
    return default


def _text(el) -> str:
    return " ".join(t.strip() for t in el.itertext() if t.strip())


def parse_ectd_backbone(path: Path) -> dict:
    path = Path(path)
    root = ET.parse(path).getroot()

    head = path.read_text(errors="replace")[:2000]
    seq = ""
    for el in root.iter():
        if _local(el.tag) == "sequence":
            seq = _text(el) or _attr(el, "value")
            break
    if not seq:
        # sequence often the parent folder name (e.g. .../0000/index.xml)
        seq = path.parent.name

    out = {
        "sequence": seq,
        "source_file": str(path),
        "leaves": [],
        "modules": {},
        "operations_summary": {"new": 0, "replace": 0, "append": 0, "delete": 0},
    }

    def walk(el, module_path):
        local = _local(el.tag)
        # module container elements look like m1..m5 or named sections
        new_path = module_path
        if local == "leaf":
            op = _attr(el, "operation") or "new"
            title = ""
            for c in el:
                if _local(c.tag) == "title":
                    title = _text(c)
            leaf = {
                "id": _attr(el, "ID") or _attr(el, "id"),
                "operation": op,
                "modified_leaf_id": _attr(el, "modified-file") or _attr(el, "modifiedfile") or _attr(el, "modified_leaf"),
                "checksum": _attr(el, "checksum"),
                "href": _attr(el, "href"),
                "title": title,
                "module_path": list(module_path),
            }
            out["leaves"].append(leaf)
            out["operations_summary"][op] = out["operations_summary"].get(op, 0) + 1
            top = module_path[0] if module_path else "unknown"
            out["modules"].setdefault(top, []).append(leaf["id"])
            return
        if local not in ("ectd", "fda-regional", "eu-regional", "index"):
            new_path = module_path + [local]
        for child in el:
            walk(child, new_path)

    walk(root, [])
    return out
