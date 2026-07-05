"""Dataset METADATA extraction — .xpt and .sas7bdat.

DATA POLICY: this module must NEVER read data rows. It uses
pyreadstat with metadataonly=True, which reads headers only. The returned
structure contains no cell values — only dataset/variable-level metadata.
"""

from __future__ import annotations

from pathlib import Path

import pyreadstat


def read_dataset_metadata(path: Path) -> dict:
    """Return dataset+variable metadata. Never reads rows (metadataonly=True)."""
    path = Path(path)
    ext = path.suffix.lower()
    if ext == ".xpt":
        df, meta = pyreadstat.read_xport(str(path), metadataonly=True)
    elif ext == ".sas7bdat":
        df, meta = pyreadstat.read_sas7bdat(str(path), metadataonly=True)
    else:
        raise ValueError(f"Unsupported dataset format: {path}")

    assert len(df) == 0, "DATA POLICY VIOLATION: rows were read from dataset"

    variables = []
    for name in meta.column_names:
        variables.append(
            {
                "name": name,
                "label": (meta.column_names_to_labels or {}).get(name) or "",
                "type": (meta.readstat_variable_types or {}).get(name) or "",
                "format": (meta.original_variable_types or {}).get(name) or "",
            }
        )
    return {
        "file": path.name,
        "dataset": (meta.table_name or path.stem).upper(),
        "label": meta.file_label or "",
        "n_rows": meta.number_rows,      # count only, from header
        "n_variables": len(variables),
        "variables": variables,
    }
