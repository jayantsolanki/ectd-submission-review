"""subreview CLI.

  subreview extract --package P [--docs D] [--force-reread]
  subreview payload --package P --check adam|sdtm|xdoc [--out FILE]
  subreview run     --package P [--checks adam,sdtm,xdoc|all] [--model M]
                    [--docs D] [--force-reread] [--mock] [--no-bundle]
                    [--submission-id ID] [--out DIR]
  subreview report  --run RUNDIR    (rebuild Excel from findings.json)
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

from .cache import ExtractionCache, fingerprint
from .config import Config
from .extract.runner import extract_package
from .payloads import BUILDERS, DEFAULT_CHECKS


def _build_payload(check, cache, sid, regulator, links=None):
    """Call a builder, passing the links file only to the hyperlink builder."""
    _, builder = BUILDERS[check]
    if check == "hyperlink":
        return builder(cache, sid, regulator, links_file=links)
    return builder(cache, sid, regulator)


def _payload_size(payload) -> int:
    for k in ("variables", "ct_usages", "domains", "links", "analyses", "planned_collections", "artifacts"):
        if payload.get(k) is not None:
            return len(payload[k])
    return 0


def _cfg(args) -> Config:
    cfg = Config()
    if getattr(args, "model", None):
        cfg.model = args.model
    if getattr(args, "regulator", None):
        cfg.regulator = args.regulator
    return cfg


def cmd_extract(args):
    cfg = _cfg(args)
    cache = extract_package(Path(args.package), cfg, force=args.force_reread,
                            docs_path=Path(args.docs) if args.docs else None)
    print(f"[extract] cache: {cache.dir}")


def cmd_payload(args):
    cfg = _cfg(args)
    cache = extract_package(Path(args.package), cfg, force=False,
                            docs_path=Path(args.docs) if args.docs else None, verbose=False)
    skill_name, _ = BUILDERS[args.check]
    sid = args.submission_id or Path(args.package).name
    payload = _build_payload(args.check, cache, sid, cfg.regulator, links=getattr(args, "links", None))
    out = Path(args.out) if args.out else cache.dir / f"payload_{args.check}.json"
    out.write_text(json.dumps(payload, indent=1))
    n = _payload_size(payload)
    print(f"[payload] {skill_name}: {n} items -> {out}")


def cmd_run(args):
    cfg = _cfg(args)
    package = Path(args.package)
    sid = args.submission_id or package.name
    # expand any "all" token within a comma list, preserving order and de-duping
    raw = [c.strip() for c in (args.checks or "all").split(",")]
    checks, seen = [], set()
    for c in raw:
        for x in (DEFAULT_CHECKS if c == "all" else [c]):
            if x not in seen:
                seen.add(x)
                checks.append(x)

    cache = extract_package(package, cfg, force=args.force_reread,
                            docs_path=Path(args.docs) if args.docs else None)

    out_root = Path(args.out) if args.out else Config.repo_root() / "runs"
    run_dir = out_root / f"{sid}_{datetime.now():%Y%m%d_%H%M%S}"
    log_dir = run_dir / "io"
    run_dir.mkdir(parents=True, exist_ok=True)

    client = None
    if not args.mock:
        from .api_client import ClaudeSkillClient
        if not cfg.api_key:
            sys.exit("ANTHROPIC_API_KEY not set. Use --mock for a dry pipeline test.")
        client = ClaudeSkillClient(cfg)

    all_findings = []
    for check in checks:
        skill_name, _ = BUILDERS[check]
        try:
            payload = _build_payload(check, cache, sid, cfg.regulator, links=getattr(args, "links", None))
        except FileNotFoundError as e:
            print(f"[run] skip {check}: {e}")
            continue
        n = _payload_size(payload)
        print(f"[run] {skill_name}: {n} items -> model={'MOCK' if args.mock else cfg.model}")
        if args.mock:
            from .mock import mock_findings
            result = mock_findings(skill_name, payload)
            log_dir.mkdir(parents=True, exist_ok=True)
            (log_dir / f"{skill_name}_input.json").write_text(json.dumps(payload, indent=1))
        else:
            result = client.run_skill(skill_name, payload, log_dir=log_dir)
        print(f"[run]   {len(result['findings'])} advisory findings")
        all_findings.extend(result["findings"])

    (run_dir / "findings.json").write_text(json.dumps(all_findings, indent=1))

    if all_findings and not args.no_bundle:
        if args.mock:
            from .mock import mock_bundles
            bundles = mock_bundles(all_findings)
        else:
            bundles = client.run_bundler(all_findings, sid, log_dir=log_dir)
        (run_dir / "bundles.json").write_text(json.dumps(bundles, indent=1))

    manifest = {
        "submission_id": sid,
        "package": str(package),
        "fingerprint": fingerprint(package),
        "model": "MOCK" if args.mock else cfg.model,
        "regulator": cfg.regulator,
        "checks": checks,
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "mock": bool(args.mock),
        "subreview_version": __import__("subreview").__version__,
    }
    (run_dir / "manifest.json").write_text(json.dumps(manifest, indent=1))

    from .report_xlsx import write_report
    xlsx = write_report(run_dir)
    print(f"[run] report: {xlsx}")
    print(f"[run] audit trail: {run_dir}")


def cmd_report(args):
    from .report_xlsx import write_report
    print(write_report(Path(args.run)))


def main(argv=None):
    p = argparse.ArgumentParser(prog="subreview", description="Agentic semantic review of M5 submission packages")
    sub = p.add_subparsers(dest="cmd", required=True)

    def common(sp, docs=True):
        sp.add_argument("--package", required=True)
        sp.add_argument("--regulator", default=None)
        sp.add_argument("--submission-id", default=None)
        if docs:
            sp.add_argument("--docs", default=None, help="optional side folder with SAP/CSR etc.")

    sp = sub.add_parser("extract")
    common(sp)
    sp.add_argument("--force-reread", action="store_true")
    sp.set_defaults(func=cmd_extract)

    sp = sub.add_parser("payload")
    common(sp)
    sp.add_argument("--check", required=True, choices=list(BUILDERS))
    sp.add_argument("--links", default=None, help="external link-checker output (JSON/CSV) for hyperlink check")
    sp.add_argument("--out", default=None)
    sp.set_defaults(func=cmd_payload)

    sp = sub.add_parser("run")
    common(sp)
    sp.add_argument("--checks", default="all", help="comma list of checks, or 'all'. hyperlink is opt-in (not in 'all')")
    sp.add_argument("--links", default=None, help="external link-checker output (JSON/CSV) for hyperlink check")
    sp.add_argument("--model", default=None)
    sp.add_argument("--force-reread", action="store_true")
    sp.add_argument("--mock", action="store_true", help="no API calls; synthetic findings for pipeline testing")
    sp.add_argument("--no-bundle", action="store_true")
    sp.add_argument("--out", default=None)
    sp.set_defaults(func=cmd_run)

    sp = sub.add_parser("report")
    sp.add_argument("--run", required=True)
    sp.set_defaults(func=cmd_report)

    args = p.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
