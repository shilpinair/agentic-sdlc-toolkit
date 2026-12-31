"""P0 enterprise hardening: approvals that can't be forged or outlive the
spec, stable requirement IDs, artifact-drift detection, expiring waivers."""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from agentic_sdlc.cli import main
from agentic_sdlc.gates import run_gates, sign_record
from agentic_sdlc.generate import check_artifact_drift, plan_artifacts
from agentic_sdlc.spec import parse_spec

from test_toolkit import GOOD_SPEC, approvals_for


def report_for(spec_text=GOOD_SPEC, approvals=None, waivers=None):
    spec = parse_spec(spec_text)
    artifacts = plan_artifacts(spec)
    return run_gates(spec, test_plan_text=artifacts["test-plan.md"],
                     checklist_text=artifacts["security-checklist.md"],
                     approvals=approvals if approvals is not None else approvals_for(spec),
                     waivers=waivers)


class TestApprovalBinding(unittest.TestCase):
    def test_spec_edit_invalidates_approval(self):
        spec = parse_spec(GOOD_SPEC)
        approvals = approvals_for(spec)
        edited = GOOD_SPEC.replace("under 5 days", "under 3 days")
        report = report_for(edited, approvals=approvals)
        self.assertFalse(report.passed)
        details = " ".join(d for r in report.results for d in r.details)
        self.assertIn("hash mismatch", details)

    def test_expired_approval_fails(self):
        spec = parse_spec(GOOD_SPEC)
        approvals = approvals_for(spec)
        approvals["security"]["expires_at"] = "2020-01-01T00:00:00+00:00"
        report = report_for(approvals=approvals)
        self.assertFalse(report.passed)
        self.assertIn("expired", " ".join(d for r in report.results for d in r.details))

    def test_signed_approval_verifies_and_tampering_fails(self):
        spec = parse_spec(GOOD_SPEC)
        with mock.patch.dict(os.environ, {"SDLC_APPROVAL_KEY": "test-key"}):
            approvals = {g: sign_record(rec) for g, rec in approvals_for(spec).items()}
            self.assertTrue(report_for(approvals=approvals).passed)
            approvals["release"]["approver"] = "Mallory"  # forge after signing
            report = report_for(approvals=approvals)
            self.assertFalse(report.passed)
            self.assertIn("signature verification failed",
                          " ".join(d for r in report.results for d in r.details))

    def test_unsigned_approval_refused_when_key_configured(self):
        with mock.patch.dict(os.environ, {"SDLC_APPROVAL_KEY": "test-key"}):
            report = report_for()  # approvals_for produces unsigned records
            self.assertFalse(report.passed)
            self.assertIn("unsigned", " ".join(d for r in report.results for d in r.details))


class TestStableIds(unittest.TestCase):
    def test_inserting_requirement_does_not_renumber_others(self):
        numbered = GOOD_SPEC.replace(
            "- The portal shall validate", "- REQ-010: The portal shall validate").replace(
            "- The portal shall email", "- REQ-020: The portal shall email")
        before = [r.id for r in parse_spec(numbered).requirements]
        inserted = numbered.replace(
            "- REQ-020:", "- REQ-015: The portal shall log every decision within 1 second\n"
                          "- REQ-020:")
        after = [r.id for r in parse_spec(inserted).requirements]
        self.assertEqual(before, ["REQ-010", "REQ-020"])
        self.assertEqual(after, ["REQ-010", "REQ-015", "REQ-020"])

    def test_duplicate_ids_fail_completeness_gate(self):
        dup = GOOD_SPEC.replace("- The portal shall validate",
                                "- REQ-001: The portal shall validate").replace(
                                "- The portal shall email",
                                "- REQ-001: The portal shall email")
        report = report_for(dup)
        self.assertFalse(report.passed)
        self.assertIn("Duplicate requirement ID",
                      " ".join(d for r in report.results for d in r.details))


class TestArtifactDrift(unittest.TestCase):
    def test_fresh_plan_passes_and_stale_plan_fails(self):
        spec = parse_spec(GOOD_SPEC)
        with tempfile.TemporaryDirectory() as tmp:
            plan = Path(tmp)
            for name, content in plan_artifacts(spec).items():
                (plan / name).write_text(content)
            self.assertTrue(check_artifact_drift(spec, plan).passed)
            (plan / "test-plan.md").write_text("hand-edited, trust me")
            result = check_artifact_drift(spec, plan)
            self.assertFalse(result.passed)
            self.assertIn("stale or hand-edited", result.details[0])
            (plan / "manifest.json").unlink()
            self.assertFalse(check_artifact_drift(spec, plan).passed)


class TestWaivers(unittest.TestCase):
    VAGUE = GOOD_SPEC.replace("validate an uploaded file against the schema within 10 seconds",
                              "be fast and seamless for everyone involved")

    def waiver_for(self, spec_text, **overrides):
        spec = parse_spec(spec_text)
        from datetime import datetime, timedelta, timezone
        now = datetime.now(timezone.utc)
        waiver = {"approver": "Jane", "at": now.isoformat(timespec="seconds"),
                  "expires_at": (now + timedelta(days=7)).isoformat(timespec="seconds"),
                  "spec_sha256": spec.source_hash,
                  "reason": "Legacy wording; rewrite scheduled next sprint"}
        waiver.update(overrides)
        return {"requirement-quality": waiver}

    def test_valid_waiver_passes_loudly(self):
        spec = parse_spec(self.VAGUE)
        report = report_for(self.VAGUE, approvals=approvals_for(spec),
                            waivers=self.waiver_for(self.VAGUE))
        self.assertTrue(report.passed, report.to_markdown())
        self.assertIn("WAIVED by Jane", report.to_markdown())

    def test_expired_waiver_is_rejected(self):
        spec = parse_spec(self.VAGUE)
        report = report_for(self.VAGUE, approvals=approvals_for(spec),
                            waivers=self.waiver_for(
                                self.VAGUE, expires_at="2020-01-01T00:00:00+00:00"))
        self.assertFalse(report.passed)
        self.assertIn("Waiver rejected", report.to_markdown())

    def test_human_approvals_cannot_be_waived(self):
        spec = parse_spec(GOOD_SPEC)
        waiver = self.waiver_for(GOOD_SPEC)["requirement-quality"]
        report = report_for(approvals={}, waivers={"human-approvals": waiver})
        self.assertFalse(report.passed)


class TestCliEnterpriseFlow(unittest.TestCase):
    def test_approve_then_edit_spec_breaks_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            spec_path = root / "spec.md"
            spec_path.write_text(GOOD_SPEC)
            plan, approvals = root / "plan", root / "approvals.json"
            self.assertEqual(main(["plan", str(spec_path), "--out", str(plan)]), 0)
            for gate in ["spec", "architecture", "security", "release"]:
                self.assertEqual(main(["approve", gate, "--by", "Jane",
                                       "--spec", str(spec_path),
                                       "--approvals", str(approvals)]), 0)
            check = ["check", str(spec_path), "--plan", str(plan),
                     "--approvals", str(approvals)]
            self.assertEqual(main(check), 0)
            spec_path.write_text(GOOD_SPEC.replace("5 days", "3 days"))
            self.assertEqual(main(check), 1)  # approvals + artifacts now stale


if __name__ == "__main__":
    unittest.main()
