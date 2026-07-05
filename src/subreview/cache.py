"""Package fingerprinting + extraction cache.

A package fingerprint is a sha256 over (relative path, size, mtime) of every
file in the package. Extraction results are cached under
<package>/.subreview-cache/<fingerprint>/ so unchanged packages are never
re-parsed. --force-reread bypasses and rebuilds the cache.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

CACHE_DIRNAME = ".subreview-cache"

# Never fingerprint or scan our own cache/outputs.
SKIP_DIRS = {CACHE_DIRNAME, ".git", "__pycache__"}


def iter_package_files(package: Path):
    for p in sorted(package.rglob("*")):
        if p.is_dir():
            continue
        if any(part in SKIP_DIRS for part in p.relative_to(package).parts):
            continue
        yield p


def fingerprint(package: Path) -> str:
    h = hashlib.sha256()
    for p in iter_package_files(package):
        st = p.stat()
        h.update(str(p.relative_to(package)).encode())
        h.update(str(st.st_size).encode())
        h.update(str(int(st.st_mtime)).encode())
    return h.hexdigest()[:16]


class ExtractionCache:
    def __init__(self, package: Path, force: bool = False):
        self.package = Path(package)
        self.fp = fingerprint(self.package)
        self.dir = self.package / CACHE_DIRNAME / self.fp
        if force and self.dir.exists():
            shutil.rmtree(self.dir)
        self.dir.mkdir(parents=True, exist_ok=True)

    def path(self, name: str) -> Path:
        return self.dir / f"{name}.json"

    def has(self, name: str) -> bool:
        return self.path(name).exists()

    def load(self, name: str):
        return json.loads(self.path(name).read_text())

    def save(self, name: str, obj) -> Path:
        p = self.path(name)
        p.write_text(json.dumps(obj, indent=1, default=str))
        return p
