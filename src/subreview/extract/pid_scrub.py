"""Deterministic patient-ID pseudonymization.

Every string matching a configured PID pattern is replaced with a stable
token SUBJ-XXXXXX derived from HMAC-SHA256(salt, id). The same ID always maps
to the same token within a salt, so cross-document references still line up,
but the real ID never leaves the machine.
"""

from __future__ import annotations

import hashlib
import hmac
import re


class PidScrubber:
    def __init__(self, patterns: list[str], salt: str):
        self._regexes = [re.compile(p) for p in patterns]
        self._salt = salt.encode()
        self.seen: dict[str, str] = {}  # real -> token (kept in memory only)

    def token(self, real_id: str) -> str:
        if real_id not in self.seen:
            digest = hmac.new(self._salt, real_id.encode(), hashlib.sha256).hexdigest()
            self.seen[real_id] = f"SUBJ-{digest[:6].upper()}"
        return self.seen[real_id]

    def scrub(self, text: str) -> str:
        if not text:
            return text
        for rx in self._regexes:
            text = rx.sub(lambda m: self.token(m.group(0)), text)
        return text

    def scrub_obj(self, obj):
        """Recursively scrub all strings in dicts/lists."""
        if isinstance(obj, str):
            return self.scrub(obj)
        if isinstance(obj, list):
            return [self.scrub_obj(x) for x in obj]
        if isinstance(obj, dict):
            return {k: self.scrub_obj(v) for k, v in obj.items()}
        return obj
