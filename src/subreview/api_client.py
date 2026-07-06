"""Claude API client for skill execution.

Each skill call = Messages API request with the SKILL.md body as system prompt
and the JSON payload as the user message. Responses must be JSON conforming
to the findings schema; validated with jsonschema. Per-variable payloads are
chunked to stay within context.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import jsonschema

from .config import MAX_VARS_PER_CALL, Config

JSON_RX = re.compile(r"\{.*\}", re.DOTALL)


class SkillRunError(RuntimeError):
    pass


def _load_schema(cfg: Config):
    return json.loads((cfg.skills_dir() / "shared" / "findings_schema.json").read_text())


def _skill_system_prompt(cfg: Config, skill_name: str) -> str:
    body = (cfg.skills_dir() / skill_name / "SKILL.md").read_text()
    return (
        body
        + "\n\n---\nYou are running in Mode A (payload provided). "
        "Respond with ONLY the JSON object — no markdown fences, no commentary."
    )


def _parse_json_response(text: str) -> dict:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(json)?\s*|\s*```$", "", text, flags=re.DOTALL)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        m = JSON_RX.search(text)
        if not m:
            raise SkillRunError(f"No JSON in model response: {text[:300]}")
        return json.loads(m.group(0))


# Payload array keys that should be chunked (first present wins).
_CHUNK_KEYS = ["variables", "ct_usages", "domains", "links", "representations",
               "planned_collections", "mappings", "claims", "leaves", "delivered_sections"]


def _chunks(payload: dict) -> list[dict]:
    """Split payloads with a large primary array; pass others whole."""
    key = next((k for k in _CHUNK_KEYS if payload.get(k)), None)
    if not key or len(payload[key]) <= MAX_VARS_PER_CALL:
        return [payload]
    items = payload[key]
    out = []
    for i in range(0, len(items), MAX_VARS_PER_CALL):
        c = dict(payload)
        c[key] = items[i : i + MAX_VARS_PER_CALL]
        out.append(c)
    return out


class ClaudeSkillClient:
    def __init__(self, cfg: Config):
        self.cfg = cfg
        import anthropic

        kwargs = {}
        if cfg.api_key:
            kwargs["api_key"] = cfg.api_key
        if cfg.base_url:
            kwargs["base_url"] = cfg.base_url
        self.client = anthropic.Anthropic(**kwargs)
        self.findings_schema = _load_schema(cfg)

    def _call(self, system: str, payload: dict) -> dict:
        resp = self.client.messages.create(
            model=self.cfg.model,
            max_tokens=self.cfg.max_tokens,
            system=system,
            messages=[{"role": "user", "content": json.dumps(payload, ensure_ascii=False)}],
        )
        return _parse_json_response("".join(b.text for b in resp.content if b.type == "text"))

    def run_skill(self, skill_name: str, payload: dict, log_dir: Path | None = None) -> dict:
        """Run a findings-producing skill. Returns merged {findings: [...]}."""
        system = _skill_system_prompt(self.cfg, skill_name)
        merged = {"findings": []}
        for idx, chunk in enumerate(_chunks(payload)):
            result = self._call(system, chunk)
            jsonschema.validate(result, self.findings_schema)
            for f in result["findings"]:
                f["skill_name"] = skill_name
            merged["findings"].extend(result["findings"])
            if log_dir:
                log_dir.mkdir(parents=True, exist_ok=True)
                (log_dir / f"{skill_name}_chunk{idx:02d}_input.json").write_text(json.dumps(chunk, indent=1))
                (log_dir / f"{skill_name}_chunk{idx:02d}_output.json").write_text(json.dumps(result, indent=1))
        # de-duplicate finding_ids across chunks
        for n, f in enumerate(merged["findings"], start=1):
            prefix = f["finding_id"].rsplit("-", 1)[0] if "-" in f["finding_id"] else skill_name.upper()
            f["finding_id"] = f"{prefix}-{n:03d}"
        return merged

    def run_bundler(self, findings: list[dict], submission_id: str, log_dir: Path | None = None) -> dict:
        system = _skill_system_prompt(self.cfg, "submission-issue-bundler")
        payload = {
            "submission_id": submission_id,
            "regulator": self.cfg.regulator,
            "findings": findings,
            "risk_config": {
                "Formula bug": "high",
                "Unreflected amendment": "high",
                "Endpoint definition mismatch": "high",
                "Population mismatch": "medium",
                "Method discrepancy": "medium",
                "Origin mismatch": "medium",
                "Label mismatch": "low",
            },
        }
        result = self._call(system, payload)
        if log_dir:
            log_dir.mkdir(parents=True, exist_ok=True)
            (log_dir / "submission-issue-bundler_input.json").write_text(json.dumps(payload, indent=1))
            (log_dir / "submission-issue-bundler_output.json").write_text(json.dumps(result, indent=1))
        return result
