"""Observability: structured local events + aggregate report."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from agentic_sdlc.cli import main
from agentic_sdlc.observability import emit, read_events, summarize

from test_toolkit import GOOD_SPEC


class TestObservability(unittest.TestCase):
    def test_events_round_trip_and_tolerate_torn_lines(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "events.jsonl"
            emit(log, "check", passed=True, score=100, tier="standard",
                 failed_gates=[], duration_ms=12.0)
            emit(log, "approve", gate="spec", approver="Jane")
            with log.open("a") as fh:
                fh.write('{"event": "check", "passed": tru')  # torn write
            events = read_events(log)
            self.assertEqual(len(events), 2)
            summary = summarize(events)
            self.assertEqual(summary["checks"], 1)
            self.assertEqual(summary["check_pass_rate"], 1.0)
            self.assertEqual(summary["approvals"], 1)

    def test_cli_flow_emits_events_and_report_aggregates(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            spec_path = root / "spec.md"
            spec_path.write_text(GOOD_SPEC)
            plan, approvals, log = root / "plan", root / "approvals.json", root / "e.jsonl"
            main(["plan", str(spec_path), "--out", str(plan), "--log-file", str(log)])
            for gate in ["spec", "architecture", "security", "release"]:
                main(["approve", gate, "--by", "Jane", "--spec", str(spec_path),
                      "--approvals", str(approvals), "--log-file", str(log)])
            main(["provenance", "--agent", "Muse", "--model", "m",
                  "--prompt-version", "v1", "--cost-usd", "2.50",
                  "--spec", str(spec_path), "--approvals", str(approvals),
                  "--log-file", str(log)])
            self.assertEqual(main(["check", str(spec_path), "--plan", str(plan),
                                   "--approvals", str(approvals),
                                   "--log-file", str(log)]), 0)
            summary = summarize(read_events(log))
            self.assertEqual(summary["checks"], 1)
            self.assertEqual(summary["check_pass_rate"], 1.0)
            self.assertEqual(summary["approvals"], 4)
            self.assertEqual(summary["agent_cost_usd"], 2.5)
            self.assertEqual(main(["report", "--log-file", str(log), "--json"]), 0)

    def test_report_without_log_is_clean_error(self):
        self.assertEqual(main(["report"]), 2)


if __name__ == "__main__":
    unittest.main()
