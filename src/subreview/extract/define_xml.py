"""Parse define.xml — supports Define-XML 1.0 (ODM 1.2) and 2.x (ODM 1.3.2).

Namespace-agnostic (matches on local names) so vendor namespace variations
don't break parsing. Output is a normalized dict:

{
  "define_version": "1.0" | "2.0" | "2.1" | "unknown",
  "study_name": str,
  "datasets": [{name, label, structure, purpose, class, keys}],
  "variables": [{dataset, name, label, type, origin, codelist, comment,
                 method_oid, derivation_text, mandatory}],
  "methods": {oid: {name, type, description}},
  "codelists": {oid: {name, items: [{coded_value, decode}]}},
  "hrefs": [{dataset_or_doc, href, title}],
}
"""

from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _findall(el, name):
    return [c for c in el.iter() if _local(c.tag) == name]


def _children(el, name):
    return [c for c in el if _local(c.tag) == name]


def _attr(el, name, default=""):
    """Get attribute by local name regardless of namespace prefix."""
    for k, v in el.attrib.items():
        if _local(k) == name:
            return v
    return default


def _text_of(el) -> str:
    if el is None:
        return ""
    return " ".join(t.strip() for t in el.itertext() if t.strip())


def parse_define(path: Path) -> dict:
    path = Path(path)
    tree = ET.parse(path)
    root = tree.getroot()

    ns_def = ""
    for k, v in root.attrib.items():
        pass
    # detect def namespace version from xmlns declarations in raw text (ElementTree drops them)
    head = path.read_text(errors="replace")[:4000]
    if "def/v2.1" in head:
        version = "2.1"
    elif "def/v2.0" in head:
        version = "2.0"
    elif "def/v1.0" in head:
        version = "1.0"
    else:
        version = "unknown"

    out = {
        "define_version": version,
        "source_file": str(path),
        "study_name": "",
        "datasets": [],
        "variables": [],
        "methods": {},
        "codelists": {},
        "hrefs": [],
    }

    sn = _findall(root, "StudyName")
    if sn:
        out["study_name"] = _text_of(sn[0])

    # --- methods -----------------------------------------------------------
    # v2.x: <MethodDef OID Name Type><Description><TranslatedText>
    for m in _findall(root, "MethodDef"):
        oid = _attr(m, "OID")
        desc = ""
        for d in _children(m, "Description"):
            desc = _text_of(d)
        out["methods"][oid] = {"name": _attr(m, "Name"), "type": _attr(m, "Type"), "description": desc}
    # v1.0: <def:ComputationMethod OID>text</def:ComputationMethod>
    for m in _findall(root, "ComputationMethod"):
        oid = _attr(m, "OID")
        out["methods"][oid] = {"name": oid, "type": "Computation", "description": _text_of(m)}

    # --- codelists ----------------------------------------------------------
    for cl in _findall(root, "CodeList"):
        oid = _attr(cl, "OID")
        items = []
        for ci in _children(cl, "CodeListItem") + _children(cl, "EnumeratedItem"):
            coded = _attr(ci, "CodedValue")
            decode = ""
            for d in _children(ci, "Decode"):
                decode = _text_of(d)
            items.append({"coded_value": coded, "decode": decode})
        out["codelists"][oid] = {"name": _attr(cl, "Name"), "items": items}

    # --- comments (v2.x def:CommentDef) --------------------------------------
    comments = {}
    for c in _findall(root, "CommentDef"):
        comments[_attr(c, "OID")] = _text_of(c)

    # --- leaves / hrefs -------------------------------------------------------
    for leaf in _findall(root, "leaf"):
        href = _attr(leaf, "href")
        title = ""
        for t in _children(leaf, "title"):
            title = _text_of(t)
        out["hrefs"].append({"id": _attr(leaf, "ID"), "href": href, "title": title})

    # --- ItemDefs indexed by OID ---------------------------------------------
    itemdefs = {}
    for it in _findall(root, "ItemDef"):
        oid = _attr(it, "OID")
        label = _attr(it, "Label")
        desc = ""
        origin = _attr(it, "Origin")  # v1.0 attribute
        comment_oid = _attr(it, "CommentOID")
        for d in _children(it, "Description"):
            desc = _text_of(d)
        if not label:
            label = desc
        # v2.x def:Origin element
        for o in _findall(it, "Origin"):
            origin = _attr(o, "Type") or _text_of(o) or origin
        codelist = None
        for ref in _findall(it, "CodeListRef"):
            codelist = _attr(ref, "CodeListOID")
        itemdefs[oid] = {
            "name": _attr(it, "Name"),
            "label": label,
            "type": _attr(it, "DataType"),
            "origin": origin,
            "codelist": codelist,
            "comment": comments.get(comment_oid, _attr(it, "Comment")),
            # v1.0 puts derivation on ItemDef via ComputationMethodOID
            "method_oid": _attr(it, "ComputationMethodOID") or None,
        }

    # --- ItemGroupDefs → datasets + variables ---------------------------------
    for ig in _findall(root, "ItemGroupDef"):
        ds_name = _attr(ig, "Name") or _attr(ig, "OID")
        ds = {
            "name": ds_name,
            "label": _attr(ig, "Label") or "",
            "structure": _attr(ig, "Structure"),
            "purpose": _attr(ig, "Purpose"),
            "class": _attr(ig, "Class"),
            "keys": [],
        }
        if not ds["label"]:
            for d in _children(ig, "Description"):
                ds["label"] = _text_of(d)
        # v2.1 Class may be an element
        for c in _children(ig, "Class"):
            ds["class"] = _attr(c, "Name") or ds["class"]
        refs = []
        for ref in _children(ig, "ItemRef"):
            oid = _attr(ref, "ItemOID")
            item = itemdefs.get(oid, {})
            method_oid = _attr(ref, "MethodOID") or item.get("method_oid")
            key_seq = _attr(ref, "KeySequence")
            if key_seq:
                ds["keys"].append((int(key_seq), item.get("name", oid)))
            derivation = ""
            if method_oid and method_oid in out["methods"]:
                derivation = out["methods"][method_oid]["description"]
            refs.append(
                {
                    "dataset": ds_name,
                    "name": item.get("name", oid),
                    "label": item.get("label", ""),
                    "type": item.get("type", ""),
                    "role": _attr(ref, "Role"),
                    "origin": item.get("origin", ""),
                    "codelist": item.get("codelist"),
                    "codelist_name": out["codelists"].get(item.get("codelist") or "", {}).get("name"),
                    "comment": item.get("comment", ""),
                    "method_oid": method_oid,
                    "derivation_text": derivation,
                    "mandatory": _attr(ref, "Mandatory"),
                }
            )
        ds["keys"] = [n for _, n in sorted(ds["keys"])]
        out["datasets"].append(ds)
        out["variables"].extend(refs)

    return out
