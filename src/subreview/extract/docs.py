"""Extract sectioned text from submission documents (PDF, txt, md, docx).

Output per document:
{
  "path": ..., "role": "SAP"|"ADRG"|...,
  "sections": [{"section_id", "title", "text", "page_start"}]
}

Sectioning is heuristic: numbered headings (e.g. "3.1 Analysis Populations")
start a new section; otherwise text is grouped per page (PDF) or per heading
(md/txt). Good enough for building semantic-review payloads; not a rendering
tool.
"""

from __future__ import annotations

import re
from pathlib import Path

HEADING_RX = re.compile(
    r"^\s*((?:\d+\.){0,3}\d+\.?)\s+([A-Z][^\n]{3,80})\s*$|^\s*(APPENDIX\s+\w+)[.: ]\s*([^\n]{0,80})$",
    re.MULTILINE,
)
MD_HEADING_RX = re.compile(r"^(#{1,4})\s+(.+)$", re.MULTILINE)


def _sections_from_text(text: str, page_map=None) -> list[dict]:
    matches = list(HEADING_RX.finditer(text))
    sections = []
    if len(matches) >= 3:
        for i, m in enumerate(matches):
            num = m.group(1) or m.group(3) or ""
            title = (m.group(2) or m.group(4) or "").strip()
            start = m.end()
            end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
            body = text[start:end].strip()
            sections.append(
                {
                    "section_id": num.strip().rstrip("."),
                    "title": title,
                    "text": body,
                    "page_start": _page_of(m.start(), page_map),
                }
            )
        preamble = text[: matches[0].start()].strip()
        if preamble:
            sections.insert(
                0, {"section_id": "0", "title": "Front matter", "text": preamble, "page_start": 1}
            )
    else:
        # fall back: one section per ~3000 chars
        chunk = 3000
        for i in range(0, len(text), chunk):
            sections.append(
                {
                    "section_id": f"p{i // chunk + 1}",
                    "title": f"Text block {i // chunk + 1}",
                    "text": text[i : i + chunk].strip(),
                    "page_start": _page_of(i, page_map),
                }
            )
    return [s for s in sections if s["text"]]


def _page_of(char_pos: int, page_map) -> int | None:
    if not page_map:
        return None
    for page_no, start, end in page_map:
        if start <= char_pos < end:
            return page_no
    return None


def _extract_pdf(path: Path):
    from pypdf import PdfReader

    reader = PdfReader(str(path))
    text_parts, page_map, pos = [], [], 0
    for i, page in enumerate(reader.pages, start=1):
        t = page.extract_text() or ""
        text_parts.append(t)
        page_map.append((i, pos, pos + len(t) + 1))
        pos += len(t) + 1
    return "\n".join(text_parts), page_map


def _extract_docx(path: Path):
    try:
        import docx  # python-docx, optional
    except ImportError as e:
        raise RuntimeError("python-docx required for .docx extraction: pip install python-docx") from e
    d = docx.Document(str(path))
    return "\n".join(p.text for p in d.paragraphs), None


def extract_document(path: Path, role: str) -> dict:
    path = Path(path)
    ext = path.suffix.lower()
    if ext == ".pdf":
        text, page_map = _extract_pdf(path)
    elif ext == ".docx":
        text, page_map = _extract_docx(path)
    else:  # txt / md
        text, page_map = path.read_text(errors="replace"), None
    return {"path": path.name, "role": role, "sections": _sections_from_text(text, page_map)}


def extract_documents(package_root: Path, documents: list[dict], max_bytes: int = 30_000_000) -> list[dict]:
    """documents: inventory entries [{path, role}]. Skips huge files."""
    out = []
    for d in documents:
        p = Path(package_root) / d["path"]
        if p.stat().st_size > max_bytes:
            continue
        try:
            doc = extract_document(p, d["role"])
            doc["path"] = d["path"]
            out.append(doc)
        except Exception as e:  # never let one bad PDF kill a run
            out.append({"path": d["path"], "role": d["role"], "sections": [], "error": str(e)})
    return out
