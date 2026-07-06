"""Configuration. Everything overridable via env vars or CLI flags.

Env vars:
  ANTHROPIC_API_KEY   required for live runs
  ANTHROPIC_BASE_URL  optional, for company API gateways
  SUBREVIEW_MODEL     model override (default: claude-opus-4-8)
  SUBREVIEW_PID_SALT  salt for deterministic patient-ID pseudonyms
                      (set a fixed value to keep pseudonyms stable across runs)
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_MODEL = "claude-opus-4-8"

# Regex patterns treated as patient identifiers in extracted document text.
# Extend for your company's USUBJID/SUBJID conventions.
DEFAULT_PID_PATTERNS = [
    r"\b[A-Za-z][A-Za-z0-9]{1,15}-\d{2,4}-\d{3,6}(?:-\d{3,6})?\b",  # STUDY-SITE-SUBJ e.g. CDISCPILOT01-701-1015
    r"\b\d{2,4}-\d{3,4}-\d{3,6}\b",                                 # SITE-SUBJ e.g. 01-701-1015
]

# Filenames (lowercased, no extension) recognised as key documents.
DOC_ROLES = {
    "adrg": "ADRG",
    "sdrg": "SDRG",
    "analysis-data-reviewers-guide": "ADRG",
    "study-data-reviewers-guide": "SDRG",
    "sap": "SAP",
    "sap-addendum": "SAP_ADDENDUM",
    "sap_addendum": "SAP_ADDENDUM",
    "protocol": "PROTOCOL",
    "csr": "CSR",
    "dataguide": "ADRG",  # CDISC pilot naming
    "clinical-overview": "M2_CLINICAL",
    "clinical-summary": "M2_CLINICAL",
    "clinical_overview": "M2_CLINICAL",
    "clinical_summary": "M2_CLINICAL",
    "summary-clin-efficacy": "M2_CLINICAL",
    "summary-clin-safety": "M2_CLINICAL",
    "m2": "M2_CLINICAL",
    "mapping-spec": "MAPPING_SPEC",
    "sdtm-mapping": "MAPPING_SPEC",
    "mapping_spec": "MAPPING_SPEC",
    "qc-log": "QC_LOG",
    "qc_log": "QC_LOG",
    "review-log": "QC_LOG",
}

MAX_VARS_PER_CALL = 30      # chunk size for per-variable skills
MAX_SNIPPET_CHARS = 1200    # cap any single snippet sent to the API
MAX_DOC_SECTION_CHARS = 6000


@dataclass
class Config:
    model: str = field(default_factory=lambda: os.environ.get("SUBREVIEW_MODEL", DEFAULT_MODEL))
    api_key: str | None = field(default_factory=lambda: os.environ.get("ANTHROPIC_API_KEY"))
    base_url: str | None = field(default_factory=lambda: os.environ.get("ANTHROPIC_BASE_URL"))
    pid_salt: str = field(default_factory=lambda: os.environ.get("SUBREVIEW_PID_SALT", "subreview-default-salt"))
    regulator: str = "FDA"
    max_tokens: int = 8192
    pid_patterns: list = field(default_factory=lambda: list(DEFAULT_PID_PATTERNS))

    @staticmethod
    def repo_root() -> Path:
        return Path(__file__).resolve().parents[2]

    def skills_dir(self) -> Path:
        return self.repo_root() / "skills"
