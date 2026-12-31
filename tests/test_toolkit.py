import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from agentic_sdlc.cli import main
from agentic_sdlc.gates import run_gates, triggered_controls
from agentic_sdlc.generate import plan_artifacts
from agentic_sdlc.spec import parse_spec

EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "supplier-onboarding" / "spec.md"


def approvals_for(spec, gates=("spec", "architecture", "security", "release")):
    """Valid hash-bound, unexpired, policy-compliant approvals."""
    from datetime import datetime, timedelta, timezone
    now = datetime.now(timezone.utc)
    return {g: {"approver": "Jane", "at": now.isoformat(timespec="seconds"),
                "expires_at": (now + timedelta(days=7)).isoformat(timespec="seconds"),
                "spec_sha256": spec.source_hash} for g in gates}

GOOD_SPEC = """# Demo

## Problem
Manual review takes 23 days.

## Customer
Ops managers onboarding suppliers.

## Goals
- Cut onboarding to under 5 days

## Non-Goals
- Billing changes

## Requirements
- The portal shall validate an uploaded file against the schema within 10 seconds
- The portal shall email the supplier a decision within 5 minutes

## Success Metrics
- Median onboarding under 5 days within 90 days

## Risks
- Uploaded files may contain PII
"""

BAD_SPEC = """# Vague

## Problem
Things are slow.

## Requirements
- Make it fast and seamless
- Be scalable
"""


class TestParsing(unittest.TestCase):
    def test_example_spec_parses(self):
        spec = parse_spec(EXAMPLE.read_text())
        self.assertEqual(spec.title, "Supplier Self-Service Onboarding Portal")
        self.assertEqual(len(spec.requirements), 6)
        self.assertEqual(spec.requirements[0].id, "REQ-001")
        self.assertEqual(spec.missing_sections(), [])

    def test_explicit_requirement_ids_are_preserved(self):
        spec = parse_spec(GOOD_SPEC.replace("- The portal shall validate",
                                           "- REQ-099: The portal shall validate"))
        self.assertEqual(spec.requirements[0].id, "REQ-099")  # stable, never renumbered
        self.assertNotIn("REQ-099", spec.requirements[0].text)
        self.assertEqual(spec.requirements[1].id, "REQ-001")  # unnumbered gets next free ID


class TestGates(unittest.TestCase):
    def test_good_spec_passes_with_plan_and_approvals(self):
        spec = parse_spec(GOOD_SPEC)
        artifacts = plan_artifacts(spec)
        approvals = approvals_for(spec)
        report = run_gates(spec, test_plan_text=artifacts["test-plan.md"],
                           checklist_text=artifacts["security-checklist.md"],
                           approvals=approvals)
        self.assertTrue(report.passed, report.to_markdown())
        self.assertEqual(report.score, 100)

    def test_vague_spec_fails(self):
        report = run_gates(parse_spec(BAD_SPEC))
        self.assertFalse(report.passed)
        names = {r.name: r.passed for r in report.results}
        self.assertFalse(names["Spec completeness"])
        self.assertFalse(names["Requirement quality"])
        self.assertFalse(names["Human approvals"])

    def test_risk_keywords_trigger_controls(self):
        spec = parse_spec(EXAMPLE.read_text())
        triggered = triggered_controls(spec)
        for keyword in ["password", "upload", "pii", "llm", "agent"]:
            self.assertIn(keyword, triggered)

    def test_missing_approval_blocks_release(self):
        spec = parse_spec(GOOD_SPEC)
        artifacts = plan_artifacts(spec)
        report = run_gates(spec, test_plan_text=artifacts["test-plan.md"],
                           checklist_text=artifacts["security-checklist.md"],
                           approvals=approvals_for(spec, gates=("spec",)))
        self.assertFalse(report.passed)


class TestGeneration(unittest.TestCase):
    def test_plan_artifacts_cover_every_requirement(self):
        spec = parse_spec(EXAMPLE.read_text())
        artifacts = plan_artifacts(spec)
        self.assertEqual(set(artifacts), {"issues.md", "issues.json", "test-plan.md",
                                          "security-checklist.md", "release-checklist.md",
                                          "traceability.csv", "architecture.md",
                                          "user-flow.md", "unit-test-plan.md",
                                          "integration-test-plan.md", "e2e-test-plan.md",
                                          "nonfunctional-test-plan.md", "manifest.json"})
        issues = json.loads(artifacts["issues.json"])
        self.assertEqual(len(issues), len(spec.requirements))
        for req in spec.requirements:
            self.assertIn(req.id, artifacts["test-plan.md"])
            self.assertIn(req.id, artifacts["traceability.csv"])


class TestCli(unittest.TestCase):
    def test_end_to_end_flow(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(main(["init", str(root / "proj")]), 0)
            spec_path = root / "proj" / "spec.md"
            spec_path.write_text(GOOD_SPEC)
            plan = root / "plan"
            approvals = root / "proj" / "approvals.json"
            self.assertEqual(main(["plan", str(spec_path), "--out", str(plan)]), 0)
            # Gates fail before human approvals are recorded.
            self.assertEqual(main(["check", str(spec_path), "--plan", str(plan),
                                   "--approvals", str(approvals)]), 1)
            for gate in ["spec", "architecture", "security", "release"]:
                self.assertEqual(main(["approve", gate, "--by", "Jane",
                                       "--spec", str(spec_path),
                                       "--approvals", str(approvals)]), 0)
            self.assertEqual(main(["check", str(spec_path), "--plan", str(plan),
                                   "--approvals", str(approvals)]), 0)


if __name__ == "__main__":
    unittest.main()
