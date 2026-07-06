"""Build skill input payloads from the extraction cache."""

from __future__ import annotations

import re
from pathlib import Path

from .cache import ExtractionCache
from .config import MAX_DOC_SECTION_CHARS, MAX_SNIPPET_CHARS

XDOC_KEYWORDS = re.compile(
    r"endpoint|population|analysis set|itt\b|intent[- ]to[- ]treat|per[- ]protocol|safety (set|population)"
    r"|efficacy|primary|secondary|estimand|imputation|locf|mmrm|ancova|multiplic|interim|alpha"
    r"|statistical (method|model|analysis)|baseline|change from",
    re.IGNORECASE,
)


# A comment that is just "DOMAIN.VAR" (optionally a bare variable) = direct copy, nothing to review.
_TRIVIAL_COPY = re.compile(r"^[A-Za-z0-9]+\.[A-Za-z0-9_]+$|^[A-Za-z][A-Za-z0-9_]{0,7}$")


def _clip(s: str, n: int = MAX_SNIPPET_CHARS) -> str:
    s = (s or "").strip()
    return s if len(s) <= n else s[: n - 3] + "..."


def _doc_snippets_for_variable(documents: list[dict], dataset: str, variable: str) -> str:
    """Pull ADRG snippets mentioning DATASET.VARIABLE or the bare variable name."""
    rx = re.compile(rf"\b{re.escape(variable)}\b", re.IGNORECASE)
    hits = []
    for doc in documents:
        if doc.get("role") not in ("ADRG", "SDRG"):
            continue
        for sec in doc.get("sections", []):
            if rx.search(sec["text"]) and (dataset.lower() in sec["text"].lower() or len(variable) > 4):
                for m in rx.finditer(sec["text"]):
                    a, b = max(0, m.start() - 250), min(len(sec["text"]), m.end() + 250)
                    hits.append(f"[{doc['role']} §{sec['section_id']} {sec['title']}] ...{sec['text'][a:b]}...")
                    break
        if len(hits) >= 3:
            break
    return _clip("\n".join(hits))


def build_adam_payload(cache: ExtractionCache, submission_id: str, regulator: str) -> dict:
    define = cache.load("define_adam") if cache.has("define_adam") else None
    if not define:
        raise FileNotFoundError("No ADaM define.xml found in package")
    documents = cache.load("documents")
    variables = []
    for v in define["variables"]:
        origin = (v.get("origin") or "").lower()
        derivation = v.get("derivation_text") or v.get("comment") or ""
        is_derived = bool(v.get("method_oid")) or "deriv" in origin or bool(derivation)
        if not is_derived:
            continue
        # skip trivial passthrough copies like "DM.STUDYID" — no derivation logic to review
        if not v.get("method_oid") and _TRIVIAL_COPY.match(derivation.strip()):
            continue
        variables.append(
            {
                "dataset": v["dataset"],
                "variable": v["name"],
                "label": v.get("label", ""),
                "define_xml_text": _clip(derivation),
                "adrg_text": _doc_snippets_for_variable(documents, v["dataset"], v["name"]),
                "spec_text": "",
                "code_pseudo": "",
                "flags": {"origin": v.get("origin", "")},
            }
        )
    return {"submission_id": submission_id, "regulator": regulator, "variables": variables}


def build_sdtm_payload(cache: ExtractionCache, submission_id: str, regulator: str) -> dict:
    define = cache.load("define_sdtm") if cache.has("define_sdtm") else None
    if not define:
        raise FileNotFoundError("No SDTM define.xml found in package")
    metas = [m for m in cache.load("datasets_meta") if m.get("standard") == "SDTM" and not m.get("error")]
    meta_by_ds = {m["dataset"].upper(): m for m in metas}
    def_vars = {(v["dataset"].upper(), v["name"].upper()): v for v in define["variables"]}
    codelists = define.get("codelists", {})

    variables, datasets = [], []
    for ds in define["datasets"]:
        name = ds["name"].upper()
        m = meta_by_ds.get(name)
        datasets.append(
            {
                "domain": name,
                "xpt_label": m["label"] if m else "(dataset file missing)",
                "define_label": ds.get("label", ""),
                "define_structure": ds.get("structure", ""),
                "n_variables_xpt": m["n_variables"] if m else None,
                "n_variables_define": sum(1 for v in define["variables"] if v["dataset"].upper() == name),
            }
        )
        if not m:
            continue
        for xv in m["variables"]:
            dv = def_vars.get((name, xv["name"].upper()))
            if not dv:
                continue
            cl = codelists.get(dv.get("codelist") or "", {})
            variables.append(
                {
                    "domain": name,
                    "variable": xv["name"],
                    "xpt_label": xv.get("label", ""),
                    "define_label": dv.get("label", ""),
                    "define_description": _clip(dv.get("comment") or dv.get("derivation_text") or ""),
                    "define_origin": dv.get("origin", ""),
                    "xpt_type": xv.get("type", ""),
                    "define_type": dv.get("type", ""),
                    "codelist_name": cl.get("name"),
                    "codelist_values": [i["coded_value"] for i in cl.get("items", [])][:25],
                }
            )
    return {"submission_id": submission_id, "regulator": regulator, "variables": variables, "datasets": datasets}


def build_xdoc_payload(cache: ExtractionCache, submission_id: str, regulator: str) -> dict:
    documents = cache.load("documents")
    artifacts = []
    for doc in documents:
        if doc.get("role") in (None, "OTHER") or doc.get("error"):
            continue
        sections = []
        for sec in doc.get("sections", []):
            if XDOC_KEYWORDS.search(sec["title"]) or XDOC_KEYWORDS.search(sec["text"][:2000]):
                sections.append(
                    {
                        "section_id": sec["section_id"],
                        "title": sec["title"],
                        "text": _clip(sec["text"], MAX_DOC_SECTION_CHARS),
                        "page_start": sec.get("page_start"),
                    }
                )
        if sections:
            artifacts.append({"artifact_type": doc["role"], "sections": sections[:20]})

    # define.xml as artifacts: analysis dataset descriptions + derived variable texts
    for key, atype in (("define_adam", "define_adam"), ("define_sdtm", "define_sdtm")):
        if not cache.has(key):
            continue
        define = cache.load(key)
        secs = [
            {"section_id": ds["name"], "title": ds.get("label", ""), "text": _clip(ds.get("structure", "") + " " + ds.get("purpose", "")), "page_start": None}
            for ds in define["datasets"]
        ]
        var_texts = [
            f"{v['dataset']}.{v['name']} ({v.get('label','')}): {v.get('derivation_text') or v.get('comment','')}"
            for v in define["variables"]
            if XDOC_KEYWORDS.search((v.get("label") or "") + " " + (v.get("derivation_text") or "") + " " + (v.get("comment") or ""))
        ]
        for i in range(0, len(var_texts), 40):
            secs.append(
                {"section_id": f"vars-{i//40+1}", "title": "Variable derivations (excerpt)",
                 "text": _clip("\n".join(var_texts[i : i + 40]), MAX_DOC_SECTION_CHARS), "page_start": None}
            )
        if secs:
            artifacts.append({"artifact_type": atype, "sections": secs[:15]})

    return {"submission_id": submission_id, "regulator": regulator, "artifacts": artifacts, "focus_hints": []}


# ---------------------------------------------------------------------------
# Phase 2 builders
# ---------------------------------------------------------------------------

# SDTM special-purpose / trial-design domains that are standard infrastructure.
_SDTM_INFRA = {"DM", "SV", "SE", "TS", "TA", "TE", "TI", "TV", "RELREC", "CO", "SM"}

_ANALYSIS_KW = re.compile(
    r"endpoint|primary|secondary|efficacy|analysis (of|population|set)|time to|change from|"
    r"adas|cibic|npi|survival|response",
    re.IGNORECASE,
)
_COLLECTION_KW = re.compile(
    r"adverse event|concomitant|medical history|vital sign|laboratory|lab\b|ecg|exposure|"
    r"dosing|questionnaire|demographic|disposition|randomi",
    re.IGNORECASE,
)


def _doc_sections(documents, roles, keyword_rx):
    """Yield (role, section) for documents in `roles` whose title/text matches."""
    for doc in documents:
        if doc.get("role") not in roles or doc.get("error"):
            continue
        for sec in doc.get("sections", []):
            if keyword_rx.search(sec["title"]) or keyword_rx.search(sec["text"][:1500]):
                yield doc["role"], sec


def _concept_desc_for(documents, roles, term):
    rx = re.compile(rf"\b{re.escape(term)}\b", re.IGNORECASE)
    for doc in documents:
        if doc.get("role") not in roles:
            continue
        for sec in doc.get("sections", []):
            m = rx.search(sec["text"])
            if m:
                a, b = max(0, m.start() - 150), min(len(sec["text"]), m.end() + 200)
                return f"[{doc['role']} §{sec['section_id']}] ...{sec['text'][a:b]}..."
    return ""


def build_adam_ct_payload(cache, submission_id, regulator):
    define = cache.load("define_adam") if cache.has("define_adam") else None
    if not define:
        raise FileNotFoundError("No ADaM define.xml found in package")
    documents = cache.load("documents")
    codelists = define.get("codelists", {})
    variables = []
    for v in define["variables"]:
        if not v.get("codelist"):
            continue
        cl = codelists.get(v["codelist"], {})
        variables.append(
            {
                "dataset": v["dataset"],
                "variable": v["name"],
                "label": v.get("label", ""),
                "ct_codelist": cl.get("name") or v.get("codelist"),
                "ct_values": [i["coded_value"] for i in cl.get("items", [])][:25],
                "concept_description": _clip(_concept_desc_for(documents, {"ADRG", "SAP", "SAP_ADDENDUM"}, v["name"])),
                "define_text": _clip(v.get("comment") or v.get("derivation_text") or ""),
            }
        )
    return {"submission_id": submission_id, "regulator": regulator, "variables": variables}


def build_sdtm_ct_payload(cache, submission_id, regulator):
    define = cache.load("define_sdtm") if cache.has("define_sdtm") else None
    if not define:
        raise FileNotFoundError("No SDTM define.xml found in package")
    documents = cache.load("documents")
    codelists = define.get("codelists", {})
    ct_usages = []
    for v in define["variables"]:
        if not v.get("codelist"):
            continue
        cl = codelists.get(v["codelist"], {})
        ct_usages.append(
            {
                "domain_name": v["dataset"],
                "variable_name": v["name"],
                "label": v.get("label", ""),
                "ct_codelist": cl.get("name") or v.get("codelist"),
                "ct_values": [i["coded_value"] for i in cl.get("items", [])][:25],
                "concept_description": _clip(_concept_desc_for(documents, {"ADRG", "SDRG", "SAP"}, v["name"])),
                "metadata_text": _clip(v.get("comment") or ""),
            }
        )
    return {"submission_id": submission_id, "regulator": regulator, "ct_usages": ct_usages}


def build_sdtm_struct_payload(cache, submission_id, regulator):
    define = cache.load("define_sdtm") if cache.has("define_sdtm") else None
    if not define:
        raise FileNotFoundError("No SDTM define.xml found in package")
    documents = cache.load("documents")
    vars_by_ds = {}
    for v in define["variables"]:
        vars_by_ds.setdefault(v["dataset"], []).append(v)
    domains = []
    for ds in define["datasets"]:
        name = ds["name"]
        usage = _concept_desc_for(documents, {"ADRG", "SDRG"}, name)
        domains.append(
            {
                "domain_name": name,
                "class": ds.get("class", ""),
                "spec_summary": _clip((ds.get("label", "") + " " + ds.get("structure", "")).strip()),
                "variable_summaries": [
                    {"variable_name": v["name"], "role": v.get("role", ""), "label": v.get("label", ""),
                     "comments": _clip(v.get("comment", ""), 200)}
                    for v in vars_by_ds.get(name, [])
                ],
                "usage_notes": _clip(usage),
            }
        )
    return {"submission_id": submission_id, "regulator": regulator, "domains": domains}


def build_adam_scope_payload(cache, submission_id, regulator):
    if not cache.has("define_adam"):
        raise FileNotFoundError("No ADaM define.xml found in package")
    define = cache.load("define_adam")
    documents = cache.load("documents")
    analyses = []
    for i, (role, sec) in enumerate(_doc_sections(documents, {"SAP", "SAP_ADDENDUM", "ADRG"}, _ANALYSIS_KW), start=1):
        scope = "primary" if re.search(r"primary", sec["title"] + sec["text"][:200], re.I) else \
                "secondary" if re.search(r"secondary", sec["title"] + sec["text"][:200], re.I) else "other"
        analyses.append(
            {"analysis_id": f"A{i}", "label": sec["title"] or sec["text"][:60], "scope": scope,
             "sources": [{"artifact_type": role, "location": f"§{sec['section_id']}", "snippet": _clip(sec["text"])}]}
        )
    representations = [
        {"analysis_id": None, "representation_type": "dataset", "dataset": ds["name"], "variable": None,
         "location": f"define {ds['name']}", "snippet": _clip(ds.get("label", ""))}
        for ds in define["datasets"]
    ]
    for v in define["variables"]:
        if _ANALYSIS_KW.search((v.get("label") or "") + " " + (v.get("comment") or "")):
            representations.append(
                {"analysis_id": None, "representation_type": "variable", "dataset": v["dataset"], "variable": v["name"],
                 "location": f"define {v['dataset']}.{v['name']}", "snippet": _clip(v.get("label", "") + " — " + (v.get("comment") or ""), 200)}
            )
    return {"submission_id": submission_id, "regulator": regulator, "analyses": analyses[:40], "representations": representations[:120]}


def build_sdtm_scope_payload(cache, submission_id, regulator):
    if not cache.has("define_sdtm"):
        raise FileNotFoundError("No SDTM define.xml found in package")
    define = cache.load("define_sdtm")
    documents = cache.load("documents")
    planned = []
    for i, (role, sec) in enumerate(_doc_sections(documents, {"SAP", "SDRG", "ADRG", "PROTOCOL"}, _COLLECTION_KW), start=1):
        planned.append(
            {"collection_id": f"C{i}", "label": sec["title"] or sec["text"][:60],
             "sources": [{"artifact_type": role, "location": f"§{sec['section_id']}", "snippet": _clip(sec["text"])}]}
        )
    sdtm_domains = [
        {"domain_name": ds["name"], "class": ds.get("class", ""), "purpose": _clip(ds.get("label", ""))}
        for ds in define["datasets"] if ds["name"].upper() not in _SDTM_INFRA and not ds["name"].upper().startswith("SUPP")
    ]
    return {"submission_id": submission_id, "regulator": regulator, "planned_collections": planned[:40], "sdtm_domains": sdtm_domains}


def build_hyperlink_payload(cache, submission_id, regulator, links_file: str | None = None):
    """Consume an external link-checker file (JSON or CSV). Falls back to
    define.xml leaf href/title pairs (weak) if no file supplied."""
    if links_file:
        p = Path(links_file)
        if p.suffix.lower() == ".json":
            import json
            data = json.loads(p.read_text())
            links = data["links"] if isinstance(data, dict) else data
        else:
            import csv
            with open(p, newline="") as fh:
                links = list(csv.DictReader(fh))
    else:
        links = []
        for key in ("define_adam", "define_sdtm"):
            if cache.has(key):
                for h in cache.load(key).get("hrefs", []):
                    links.append(
                        {"link_id": h.get("id", ""), "source_file": key, "anchor_text": h.get("title", ""),
                         "source_context_before": "", "source_context_after": "",
                         "target_file": h.get("href", ""), "target_type": "leaf",
                         "target_caption": h.get("title", ""), "target_snippet": ""}
                    )
    return {"submission_id": submission_id, "regulator": regulator, "links": links[:200]}


# ---------------------------------------------------------------------------
# Phase 3 builders (eCTD-level + transform spec). Opt-in; skip when inputs absent.
# ---------------------------------------------------------------------------

# FDA CTD Module 2 clinical sections expected as a soft checklist.
_M2_REQUIRED = ["2.5 Clinical Overview", "2.7 Clinical Summary"]

_SAFETY_KW = re.compile(r"death|died|fatal|serious|sae|suicide|myocardial|related|tolerat|adverse", re.IGNORECASE)
_EFF_KW = re.compile(r"efficacy|endpoint|primary|response|improv|significant|benefit", re.IGNORECASE)


def _require_backbone(cache):
    if not cache.has("ectd_backbone"):
        raise FileNotFoundError("No eCTD backbone (index.xml) in package")
    return cache.load("ectd_backbone")


def build_ectd_scope_payload(cache, submission_id, regulator):
    bb = _require_backbone(cache)
    modules = {}
    for leaf in bb["leaves"]:
        top = leaf["module_path"][0] if leaf["module_path"] else "unknown"
        modules.setdefault(top, []).append(leaf)
    delivered = [
        {"module_id": (leaf["module_path"][0] if leaf["module_path"] else "unknown"),
         "section_id": leaf["id"], "title": leaf["title"], "content_summary": _clip(leaf["href"], 200)}
        for leaf in bb["leaves"]
    ]
    planned_modules = [
        {"module_id": "m2", "label": "CTD Summaries", "required_sections": _M2_REQUIRED,
         "sources": [{"artifact_type": "fda_ctd_expectation", "location": "CTD M2", "snippet": "FDA CTD expects Clinical Overview (2.5) and Clinical Summary (2.7)."}]},
    ]
    return {"submission_id": submission_id, "regulator": regulator,
            "planned_modules": planned_modules, "delivered_sections": delivered}


def build_ectd_lifecycle_payload(cache, submission_id, regulator):
    bb = _require_backbone(cache)
    known = {leaf["id"] for leaf in bb["leaves"] if leaf["id"]}
    title_by_id = {leaf["id"]: leaf["title"] for leaf in bb["leaves"]}
    leaves = []
    for leaf in bb["leaves"]:
        if leaf["operation"] == "new":
            continue
        leaves.append(
            {"id": leaf["id"], "operation": leaf["operation"], "modified_leaf_id": leaf["modified_leaf_id"],
             "title": leaf["title"], "module_path": leaf["module_path"], "href": leaf["href"],
             "target_title": title_by_id.get(leaf["modified_leaf_id"])}
        )
    if not leaves:
        raise FileNotFoundError("No lifecycle operations (replace/append/delete) in backbone")
    return {"submission_id": submission_id, "regulator": regulator, "sequence": bb["sequence"],
            "leaves": leaves, "known_leaf_ids": sorted(known)}


def build_ectd_narrative_payload(cache, submission_id, regulator):
    documents = cache.load("documents")
    m2 = [d for d in documents if d.get("role") == "M2_CLINICAL" and not d.get("error")]
    csr = [d for d in documents if d.get("role") == "CSR" and not d.get("error")]
    # CSR narratives may also be a plain txt document classified OTHER; include those too.
    csr += [d for d in documents if d.get("role") in ("OTHER", None) and "narrativ" in d.get("path", "").lower()]
    if not m2:
        raise FileNotFoundError("No Module 2 clinical summary found for narrative alignment")

    csr_snippets = []
    for doc in csr:
        for sec in doc.get("sections", []):
            if _SAFETY_KW.search(sec["text"]) or _EFF_KW.search(sec["text"]):
                csr_snippets.append({"study_id": submission_id, "section_id": sec["section_id"],
                                     "location": doc["path"], "snippet": _clip(sec["text"])})
    csr_snippets = csr_snippets[:20]

    claims = []
    cid = 0
    for doc in m2:
        for sec in doc.get("sections", []):
            if not (_SAFETY_KW.search(sec["text"]) or _EFF_KW.search(sec["text"])):
                continue
            cid += 1
            topic = _SAFETY_KW if _SAFETY_KW.search(sec["text"]) else _EFF_KW
            related = [c for c in csr_snippets if topic.search(c["snippet"])][:6] or csr_snippets[:4]
            claims.append(
                {"claim_id": f"C{cid}", "label": sec["title"] or "M2 claim",
                 "module_sources": [{"module_id": "m2", "section_id": sec["section_id"], "location": doc["path"], "snippet": _clip(sec["text"])}],
                 "csr_sources": related}
            )
    return {"submission_id": submission_id, "regulator": regulator, "claims": claims}


def build_sdtm_transform_payload(cache, submission_id, regulator):
    documents = cache.load("documents")
    specs = [d for d in documents if d.get("role") == "MAPPING_SPEC" and not d.get("error")]
    if not specs:
        raise FileNotFoundError("No SDTM mapping spec found in package")
    # Split on DOMAIN.VAR headings (e.g. "AE.AESEV") which the generic sectioner
    # (numeric-heading based) does not recognise.
    dv_rx = re.compile(r"\b([A-Z]{2,8})\.([A-Z0-9]{2,12})\b")
    mappings = []
    for doc in specs:
        full = "\n".join(sec["text"] for sec in doc.get("sections", []))
        marks = list(dv_rx.finditer(full))
        if len(marks) >= 2:
            for i, m in enumerate(marks):
                start = m.start()
                end = marks[i + 1].start() if i + 1 < len(marks) else len(full)
                mappings.append(
                    {"domain_name": m.group(1), "target_variable": m.group(2), "mapping_group": m.group(0),
                     "raw_sources": [], "mapping_rule_text": _clip(full[start:end]), "use_case_type": "Standard"}
                )
        else:
            for sec in doc.get("sections", []):
                domain, _, target = sec["section_id"].partition(".")
                mappings.append(
                    {"domain_name": domain.upper(), "target_variable": target.upper() or sec["title"][:12],
                     "mapping_group": sec["title"], "raw_sources": [], "mapping_rule_text": _clip(sec["text"]),
                     "use_case_type": "Standard"}
                )
    return {"submission_id": submission_id, "regulator": regulator, "mappings": mappings}


def build_miner_payload(logs_file: str) -> dict:
    p = Path(logs_file)
    if p.suffix.lower() == ".json":
        import json
        data = json.loads(p.read_text())
        entries = data["entries"] if isinstance(data, dict) else data
    else:
        import csv
        with open(p, newline="") as fh:
            entries = list(csv.DictReader(fh))
    for e in entries:
        e.setdefault("metadata", {})
    return {"corpus_id": p.stem, "entries": entries}


BUILDERS = {
    "adam": ("adam-derivation-consistency", build_adam_payload),
    "sdtm": ("sdtm-define-alignment", build_sdtm_payload),
    "xdoc": ("submission-cross-document-alignment", build_xdoc_payload),
    "adam_ct": ("ct-semantic-alignment", build_adam_ct_payload),
    "adam_scope": ("submission-scope-auditor", build_adam_scope_payload),
    "sdtm_struct": ("sdtm-domain-structure-consistency", build_sdtm_struct_payload),
    "sdtm_scope": ("sdtm-scope-auditor", build_sdtm_scope_payload),
    "sdtm_ct": ("sdtm-ct-semantic-alignment", build_sdtm_ct_payload),
    "hyperlink": ("hyperlink-semantic-auditor", build_hyperlink_payload),
    "sdtm_transform": ("sdtm-transform-spec-auditor", build_sdtm_transform_payload),
    "ectd_scope": ("ectd-module-scope-auditor", build_ectd_scope_payload),
    "ectd_lifecycle": ("ectd-lifecycle-consistency-auditor", build_ectd_lifecycle_payload),
    "ectd_narrative": ("ectd-clinical-narrative-alignment", build_ectd_narrative_payload),
}

# Checks run by "all". Opt-in checks (need special inputs) are excluded:
#   hyperlink (needs --links), ectd_* + sdtm_transform (need backbone / mapping spec).
DEFAULT_CHECKS = ["adam", "sdtm", "xdoc", "adam_ct", "adam_scope", "sdtm_struct", "sdtm_scope", "sdtm_ct"]

# eCTD/full-sequence checks; opt in with --checks or 'ectd'.
ECTD_CHECKS = ["sdtm_transform", "ectd_scope", "ectd_lifecycle", "ectd_narrative"]
