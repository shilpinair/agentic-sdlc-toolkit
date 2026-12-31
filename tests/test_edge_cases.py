"""Edge cases and failure modes: malformed input should fail cleanly,
with an actionable message -- never a traceback, never a silent pass."""

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from agentic_sdlc.cli import main
from agentic_sdlc.gates import (
    check_metrics,
    check_security_coverage,
    check_traceability,
    run_gates,
)
from agentic_sdlc.generate import plan_artifacts
from agentic_sdlc.spec import parse_spec

from test_toolkit import GOOD_SPEC


def run_cli(argv):
    """Run the CLI capturing stdout/stderr; returns (exit_code, out, err)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


class TestMalformedSpecs(unittest.TestCase):
    def test_empty_spec_fails_cleanly(self):
        report = run_gates(parse_spec(""))
        self.assertFalse(report.passed)
        # Only the security gate passes, vacuously: no spec, no risk keywords.
        # Completeness/quality/metrics/traceability/approvals all fail.
        self.assertLessEqual(report.score, 40)  # only vacuous gates pass

    def test_spec_with_no_headings(self):
        spec = parse_spec("Just a paragraph about a great idea.\nNo structure at all.")
        self.assertEqual(spec.requirements, [])
        self.assertTrue(spec.missing_sections())

    def test_requirements_must_be_bullets(self):
        spec = parse_spec(GOOD_SPEC.replace(
            "- The portal shall validate", "The portal shall validate"))
        self.assertEqual(len(spec.requirements), 1)  # only the bulleted one counts

    def test_crlf_and_unicode_survive_parsing(self):
        spec = parse_spec(GOOD_SPEC.replace("\n", "\r\n").replace(
            "Ops managers", "Ops managers — café owners ☕"))
        self.assertEqual(len(spec.requirements), 2)
        self.assertIn("café", spec.section("customer"))

    def test_duplicate_section_last_one_wins(self):
        spec = parse_spec(GOOD_SPEC + "\n## Risks\n- A completely different risk\n")
        self.assertIn("different risk", spec.section("risks"))

    def test_heading_case_and_level_variants(self):
        spec = parse_spec(GOOD_SPEC.replace("## Requirements", "### REQUIREMENTS"))
        self.assertEqual(len(spec.requirements), 2)


class TestGateFailureModes(unittest.TestCase):
    def test_unquantified_metric_fails(self):
        spec = parse_spec(GOOD_SPEC.replace(
            "- Median onboarding under 5 days within 90 days",
            "- Onboarding gets much better soon"))
        result = check_metrics(spec)
        self.assertFalse(result.passed)
        self.assertIn("Unquantified", result.details[0])

    def test_vague_but_quantified_requirement_passes(self):
        # "fast" is fine when bounded by a number.
        spec = parse_spec(GOOD_SPEC.replace(
            "validate an uploaded file against the schema within 10 seconds",
            "respond fast, within 200 ms at p95"))
        report = run_gates(spec, test_plan_text=plan_artifacts(spec)["test-plan.md"],
                           checklist_text=plan_artifacts(spec)["security-checklist.md"],
                           approvals=__import__("test_toolkit").approvals_for(spec))
        self.assertTrue(report.passed, report.to_markdown())

    def test_security_gate_fails_when_checklist_missing_control(self):
        spec = parse_spec(GOOD_SPEC)  # mentions upload + PII
        result = check_security_coverage(spec, checklist_text="# Empty checklist\n")
        self.assertFalse(result.passed)
        self.assertTrue(any("missing" in d for d in result.details))

    def test_traceability_fails_when_requirement_untested(self):
        spec = parse_spec(GOOD_SPEC)
        result = check_traceability(spec, test_plan_text="TC-REQ-001 only\n")
        self.assertFalse(result.passed)
        self.assertIn("REQ-002", result.details[0])

    def test_report_json_is_machine_readable(self):
        payload = json.loads(run_gates(parse_spec(GOOD_SPEC)).to_json())
        self.assertIn("score", payload)
        self.assertEqual(len(payload["gates"]), 8)


class TestDiagrams(unittest.TestCase):
    def test_architecture_diagram_infers_components_from_spec(self):
        from test_toolkit import EXAMPLE
        artifacts = plan_artifacts(parse_spec(EXAMPLE.read_text()))
        arch = artifacts["architecture.md"]
        self.assertIn("```mermaid", arch)
        self.assertIn("flowchart LR", arch)
        # The example spec mentions passwords, uploads, an LLM agent,
        # a human reviewer, an audit trail, and email notifications.
        for component in ["Identity & authentication", "File intake & validation",
                          "AI agent / LLM service", "Human reviewer",
                          "Audit log", "Notification service"]:
            self.assertIn(component, arch)
        self.assertNotIn("Payment provider", arch)  # never mentioned, never drawn

    def test_user_flow_has_one_step_per_requirement(self):
        spec = parse_spec(GOOD_SPEC)
        flow = plan_artifacts(spec)["user-flow.md"]
        self.assertIn("flowchart TD", flow)
        for req in spec.requirements:
            self.assertIn(req.id, flow)
        self.assertIn("Success:", flow)  # ends at the success metric

    def test_diagram_labels_are_mermaid_safe(self):
        spec = parse_spec(GOOD_SPEC.replace(
            "validate an uploaded file against the schema within 10 seconds",
            'handle "quoted" [bracketed] {braced} input within 10 seconds'))
        flow = plan_artifacts(spec)["user-flow.md"]
        self.assertNotIn("[bracketed]", flow)
        self.assertNotIn("{braced}", flow)


class TestTestPlansByLevel(unittest.TestCase):
    def setUp(self):
        from test_toolkit import EXAMPLE
        self.artifacts = plan_artifacts(parse_spec(EXAMPLE.read_text()))

    def test_unit_plan_covers_each_requirement(self):
        plan = self.artifacts["unit-test-plan.md"]
        for i in range(1, 7):
            self.assertIn(f"UT-REQ-{i:03d}", plan)
            self.assertIn(f"UT-REQ-{i:03d}-EDGE", plan)

    def test_integration_plan_covers_inferred_boundaries(self):
        plan = self.artifacts["integration-test-plan.md"]
        for boundary in ["Identity & authentication", "AI agent / LLM service",
                         "Human reviewer", "Notification service"]:
            self.assertIn(boundary, plan)
        self.assertIn("Idempotency", plan)

    def test_e2e_plan_has_happy_and_recovery_journeys(self):
        plan = self.artifacts["e2e-test-plan.md"]
        self.assertIn("Journey 1: happy path", plan)
        self.assertIn("Journey 2: failure and recovery", plan)
        self.assertIn("REQ-006", plan)

    def test_nonfunctional_plan_uses_spec_metrics_and_controls(self):
        plan = self.artifacts["nonfunctional-test-plan.md"]
        self.assertIn("under 5 days", plan)          # metric from the spec
        self.assertIn("18 spec-triggered controls", plan)
        for section in ["Performance", "Security", "Reliability",
                        "Observability", "Accessibility"]:
            self.assertIn(section, plan)

    def test_master_plan_links_all_levels(self):
        master = self.artifacts["test-plan.md"]
        for link in ["unit-test-plan.md", "integration-test-plan.md",
                     "e2e-test-plan.md", "nonfunctional-test-plan.md"]:
            self.assertIn(link, master)


class TestCliFailureModes(unittest.TestCase):
    def test_missing_spec_file_is_a_clean_error(self):
        code, _, err = run_cli(["check", "/nonexistent/spec.md"])
        self.assertEqual(code, 2)
        self.assertIn("not found", err.lower())
        self.assertNotIn("Traceback", err)

    def test_non_utf8_spec_is_a_clean_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "spec.md"
            bad.write_bytes(b"# Title\n\xff\xfe not utf-8")
            code, _, err = run_cli(["plan", str(bad), "--out", str(Path(tmp) / "p")])
            self.assertEqual(code, 2)
            self.assertNotIn("Traceback", err)

    def test_malformed_approvals_json_is_a_clean_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "spec.md").write_text(GOOD_SPEC)
            (root / "approvals.json").write_text("{not json")
            code, _, err = run_cli(["check", str(root / "spec.md"),
                                    "--approvals", str(root / "approvals.json")])
            self.assertEqual(code, 2)
            self.assertIn("approvals", err.lower())

    def test_init_refuses_to_overwrite_without_force(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = str(Path(tmp) / "proj")
            self.assertEqual(run_cli(["init", target])[0], 0)
            self.assertEqual(run_cli(["init", target])[0], 1)
            self.assertEqual(run_cli(["init", target, "--force"])[0], 0)

    def test_check_json_flag_emits_parseable_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "spec.md").write_text(GOOD_SPEC)
            code, out, _ = run_cli(["check", str(root / "spec.md"), "--json",
                                    "--plan", str(root / "nope"),
                                    "--approvals", str(root / "nope.json")])
            self.assertEqual(code, 1)  # gates fail, but output is valid JSON
            self.assertFalse(json.loads(out)["passed"])

    def test_require_subset_of_approvals(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "spec.md").write_text(GOOD_SPEC)
            run_cli(["plan", str(root / "spec.md"), "--out", str(root / "plan")])
            approvals = root / "approvals.json"
            run_cli(["approve", "spec", "--by", "Jane", "--spec", str(root / "spec.md"),
                     "--approvals", str(approvals)])
            code, _, _ = run_cli(["check", str(root / "spec.md"), "--plan", str(root / "plan"),
                                  "--approvals", str(approvals), "--require", "spec"])
            self.assertEqual(code, 0)


if __name__ == "__main__":
    unittest.main()
