"""Local observability: structured events, aggregate report.

Every meaningful action (plan, check, approve, waive, provenance) can emit
one JSON line to a local event log: timestamp, event type, spec hash, tier,
outcome, duration. No network calls, no telemetry phone-home — the log is
yours, in a format any log pipeline (or `jq`) can ingest. `sdlc report`
aggregates it into the numbers a platform team actually asks for: gate
pass rate, most-failing gates, waiver count, agent cost.
"""

from __future__ import annotations

import json
import os
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

LOG_ENV = "SDLC_LOG_FILE"


def log_path(explicit: str | None = None) -> Path | None:
    chosen = explicit or os.environ.get(LOG_ENV, "")
    return Path(chosen) if chosen else None


def emit(path: Path | None, event: str, **fields) -> None:
    if path is None:
        return
    record = {"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "event": event, **fields}
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as fh:
        fh.write(json.dumps(record, sort_keys=True) + "\n")


def read_events(path: Path) -> list[dict]:
    if not path.exists():
        return []
    events = []
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            events.append(json.loads(line))
        except json.JSONDecodeError:
            continue  # tolerate a torn last line; observability must not crash
    return events


def summarize(events: list[dict]) -> dict:
    checks = [e for e in events if e.get("event") == "check"]
    passed = [e for e in checks if e.get("passed")]
    failing_gates: Counter = Counter()
    for e in checks:
        for gate in e.get("failed_gates", []):
            failing_gates[gate] += 1
    scores = [e["score"] for e in checks if isinstance(e.get("score"), (int, float))]
    durations = [e["duration_ms"] for e in checks
                 if isinstance(e.get("duration_ms"), (int, float))]
    provenance = [e for e in events if e.get("event") == "provenance"]
    return {
        "events": len(events),
        "checks": len(checks),
        "check_pass_rate": round(len(passed) / len(checks), 3) if checks else None,
        "mean_score": round(sum(scores) / len(scores), 1) if scores else None,
        "mean_check_duration_ms": round(sum(durations) / len(durations), 1)
                                  if durations else None,
        "most_failing_gates": failing_gates.most_common(5),
        "approvals": sum(1 for e in events if e.get("event") == "approve"),
        "waivers": sum(1 for e in events if e.get("event") == "waive"),
        "provenance_records": len(provenance),
        "agent_cost_usd": round(sum(e.get("cost_usd", 0) for e in provenance), 4),
        "tiers": dict(Counter(e.get("tier", "standard") for e in checks)),
    }


def summary_markdown(summary: dict) -> str:
    lines = ["# SDLC observability report", "",
             f"- Events recorded: {summary['events']}",
             f"- Gate checks: {summary['checks']} "
             f"(pass rate {summary['check_pass_rate']}, mean score {summary['mean_score']}, "
             f"mean duration {summary['mean_check_duration_ms']} ms)",
             f"- Approvals: {summary['approvals']} · Waivers: {summary['waivers']}",
             f"- Agent provenance records: {summary['provenance_records']} "
             f"(total recorded cost ${summary['agent_cost_usd']})",
             f"- Checks by tier: {summary['tiers']}", ""]
    if summary["most_failing_gates"]:
        lines.append("## Most-failing gates")
        lines += [f"- {gate}: {count} failure(s)"
                  for gate, count in summary["most_failing_gates"]]
        lines.append("")
    return "\n".join(lines)
