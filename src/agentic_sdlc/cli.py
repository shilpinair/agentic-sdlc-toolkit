"""Command-line interface: `sdlc init|plan|check|approve|waive`.

Typical flow (agents generate, gates verify, humans approve):

    sdlc init my-project            # scaffold a spec + templates
    # ... author spec.md (human + agent) ...
    sdlc plan spec.md --out plan/   # issues, test plan, checklists
    sdlc check spec.md --plan plan/ # quality gates; exit 1 on failure
    sdlc approve spec --by "Jane"   # record a human approval gate
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .gates import (APPROVAL_GATES, WAIVABLE_GATES, load_approval_file,
                    run_gates, sign_record)
from .generate import check_artifact_drift, plan_artifacts
from .observability import emit, log_path, read_events, summarize, summary_markdown
from .policy import load_policy
from .spec import parse_spec

SPEC_TEMPLATE = """# <Project name>

## Problem
What customer problem are we solving, and what evidence says it matters?

## Customer
Who is this for? Name the persona and their current workaround.

## Goals
- Outcome 1
- Outcome 2

## Non-Goals
- Explicitly out of scope for this release

## Requirements
<!-- Assign each requirement a stable ID; never renumber or reuse IDs. -->
- REQ-001: The system shall <actor> <action> <measurable outcome>
- REQ-002: The system shall reject invalid input with a clear error within 1 second

## Success Metrics
- Adoption reaches 100 weekly active users within 60 days of launch
- p95 latency stays under 500 ms at 100 requests per second

## Risks
- Biggest technical, security, and delivery risks, with mitigations

## Open Questions
- Decisions still needed, with an owner and a date
"""


def _read(path: Path) -> str:
    return path.read_text() if path.exists() else ""


def cmd_init(args: argparse.Namespace) -> int:
    root = Path(args.directory)
    root.mkdir(parents=True, exist_ok=True)
    spec_path = root / "spec.md"
    if spec_path.exists() and not args.force:
        print(f"{spec_path} already exists (use --force to overwrite)")
        return 1
    spec_path.write_text(SPEC_TEMPLATE)
    (root / "approvals.json").write_text('{"approvals": {}, "waivers": {}}\n')
    print(f"Scaffolded {spec_path} and {root / 'approvals.json'}")
    print("Next: author the spec, then run `sdlc plan spec.md --out plan/`")
    return 0


def cmd_plan(args: argparse.Namespace) -> int:
    spec = parse_spec(Path(args.spec).read_text())
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    artifacts = plan_artifacts(spec)
    for name, content in artifacts.items():
        (out / name).write_text(content)
        print(f"wrote {out / name}")
    emit(log_path(args.log_file), "plan", spec_sha256=spec.source_hash,
         artifacts=len(artifacts), requirements=len(spec.requirements))
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    started = time.perf_counter()
    spec = parse_spec(Path(args.spec).read_text())
    plan = Path(args.plan)
    approvals, waivers, provenance = load_approval_file(Path(args.approvals))
    report = run_gates(
        spec,
        test_plan_text=_read(plan / "test-plan.md"),
        checklist_text=_read(plan / "security-checklist.md"),
        approvals=approvals,
        waivers=waivers,
        provenance=provenance,
        policy=load_policy(Path(args.policy) if args.policy else None, args.tier),
        required_approvals=args.require or None,
        extra_results=[check_artifact_drift(spec, plan)],
    )
    emit(log_path(args.log_file), "check", spec_sha256=spec.source_hash,
         tier=args.tier, passed=report.passed, score=report.score,
         failed_gates=[r.name for r in report.results if not r.passed],
         duration_ms=round((time.perf_counter() - started) * 1000, 1))
    print(report.to_json() if args.json else report.to_markdown())
    if args.report:
        Path(args.report).write_text(report.to_markdown())
    return 0 if report.passed else 1


def _record(args: argparse.Namespace, kind: str) -> dict:
    spec = parse_spec(Path(args.spec).read_text())
    now = datetime.now(timezone.utc)
    record = {
        "approver": args.by,
        "at": now.isoformat(timespec="seconds"),
        "expires_at": (now + timedelta(days=args.expires_days)).isoformat(timespec="seconds"),
        "spec_sha256": spec.source_hash,
        "note": getattr(args, "note", "") or "",
    }
    if kind == "waiver":
        record["reason"] = args.reason
    return sign_record(record)


def _save(path: Path, approvals: dict, waivers: dict, provenance: list) -> None:
    path.write_text(json.dumps({"approvals": approvals, "waivers": waivers,
                                "provenance": provenance}, indent=2) + "\n")


def cmd_approve(args: argparse.Namespace) -> int:
    path = Path(args.approvals)
    approvals, waivers, provenance = load_approval_file(path)
    approvals[args.gate] = _record(args, "approval")
    _save(path, approvals, waivers, provenance)
    signed = " (signed)" if approvals[args.gate].get("signature") else ""
    emit(log_path(args.log_file), "approve", gate=args.gate, approver=args.by,
         spec_sha256=approvals[args.gate]["spec_sha256"])
    print(f"Recorded human approval: {args.gate} by {args.by}{signed}, "
          f"bound to spec {approvals[args.gate]['spec_sha256'][:12]}…, "
          f"expires {approvals[args.gate]['expires_at']}")
    return 0


def cmd_waive(args: argparse.Namespace) -> int:
    path = Path(args.approvals)
    approvals, waivers, provenance = load_approval_file(path)
    waivers[args.gate] = _record(args, "waiver")
    _save(path, approvals, waivers, provenance)
    emit(log_path(args.log_file), "waive", gate=args.gate, approver=args.by,
         spec_sha256=waivers[args.gate]["spec_sha256"], reason=args.reason)
    print(f"Recorded waiver: {args.gate} by {args.by} until "
          f"{waivers[args.gate]['expires_at']} — {args.reason}")
    return 0


def cmd_provenance(args: argparse.Namespace) -> int:
    path = Path(args.approvals)
    approvals, waivers, provenance = load_approval_file(path)
    spec = parse_spec(Path(args.spec).read_text())
    record = sign_record({
        "agent": args.agent,
        "model": args.model,
        "prompt_version": args.prompt_version,
        "tools": [tool.strip() for tool in args.tools.split(",") if tool.strip()],
        "cost_usd": args.cost_usd,
        "requirement": args.requirement or "",
        "spec_sha256": spec.source_hash,
        "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    })
    provenance.append(record)
    _save(path, approvals, waivers, provenance)
    emit(log_path(args.log_file), "provenance", agent=args.agent, model=args.model,
         prompt_version=args.prompt_version, cost_usd=args.cost_usd,
         spec_sha256=spec.source_hash)
    print(f"Recorded agent provenance: {args.agent} · {args.model} · "
          f"prompt {args.prompt_version} · bound to spec {spec.source_hash[:12]}…")
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    path = log_path(args.log_file)
    if path is None:
        print("error: no log file configured (pass --log-file or set SDLC_LOG_FILE)",
              file=sys.stderr)
        return 2
    summary = summarize(read_events(path))
    print(json.dumps(summary, indent=2) if args.json else summary_markdown(summary))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="sdlc", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("init", help="Scaffold a new spec-driven project")
    p.add_argument("directory")
    p.add_argument("--force", action="store_true")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("plan", help="Generate issues, test plan, and checklists from a spec")
    p.add_argument("spec")
    p.add_argument("--out", default="plan")
    p.add_argument("--log-file", help="Append structured events to this JSONL file")
    p.set_defaults(func=cmd_plan)

    p = sub.add_parser("check", help="Run quality gates (exit 1 on failure; CI-friendly)")
    p.add_argument("spec")
    p.add_argument("--plan", default="plan")
    p.add_argument("--approvals", default="approvals.json")
    p.add_argument("--require", nargs="*", choices=APPROVAL_GATES,
                   help="Approval gates to require (default: all)")
    p.add_argument("--policy", help="Policy-as-code JSON file (default: built-in tiers)")
    p.add_argument("--tier", default="standard",
                   choices=["low", "standard", "high", "critical"])
    p.add_argument("--json", action="store_true")
    p.add_argument("--log-file", help="Append structured events to this JSONL file")
    p.add_argument("--report", help="Also write the Markdown report to this path")
    p.set_defaults(func=cmd_check)

    p = sub.add_parser("approve", help="Record a human approval, bound to the spec hash")
    p.add_argument("gate", choices=APPROVAL_GATES)
    p.add_argument("--by", required=True, help="Approver name (a human, not an agent)")
    p.add_argument("--spec", default="spec.md", help="Spec being approved (hash-bound)")
    p.add_argument("--expires-days", type=int, default=30)
    p.add_argument("--note", default="")
    p.add_argument("--approvals", default="approvals.json")
    p.add_argument("--log-file", help="Append structured events to this JSONL file")
    p.set_defaults(func=cmd_approve)

    p = sub.add_parser("waive", help="Waive a quality gate: reasoned, expiring, hash-bound")
    p.add_argument("gate", choices=WAIVABLE_GATES)
    p.add_argument("--by", required=True, help="Waiver approver (a human, not an agent)")
    p.add_argument("--reason", required=True)
    p.add_argument("--spec", default="spec.md")
    p.add_argument("--expires-days", type=int, default=30)
    p.add_argument("--approvals", default="approvals.json")
    p.add_argument("--log-file", help="Append structured events to this JSONL file")
    p.set_defaults(func=cmd_waive)

    p = sub.add_parser("provenance", help="Record agent provenance for this spec")
    p.add_argument("--agent", required=True)
    p.add_argument("--model", required=True)
    p.add_argument("--prompt-version", required=True)
    p.add_argument("--tools", default="", help="Comma-separated tool names")
    p.add_argument("--cost-usd", type=float, default=0.0)
    p.add_argument("--requirement", default="")
    p.add_argument("--spec", default="spec.md")
    p.add_argument("--approvals", default="approvals.json")
    p.add_argument("--log-file", help="Append structured events to this JSONL file")
    p.set_defaults(func=cmd_provenance)

    p = sub.add_parser("report", help="Aggregate the structured event log")
    p.add_argument("--log-file", help="JSONL event log to summarize")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_report)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except FileNotFoundError as exc:
        print(f"error: file not found: {exc.filename}", file=sys.stderr)
        return 2
    except UnicodeDecodeError:
        print("error: input file is not valid UTF-8 text", file=sys.stderr)
        return 2
    except json.JSONDecodeError as exc:
        print(f"error: approvals file is not valid JSON ({exc.msg} at line {exc.lineno})",
              file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
