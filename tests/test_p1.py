"""P1-lite: policy-as-code risk tiers, agent provenance, semantic eval."""

import json
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from agentic_sdlc.cli import main
from agentic_sdlc.gates import run_gates
from agentic_sdlc.generate import plan_artifacts
from agentic_sdlc.policy import load_policy
from agentic_sdlc.semantic import requirement_smells
from agentic_sdlc.spec import Requirement, parse_spec

from test_toolkit import GOOD_SPEC, approvals_for

ROOT = Path(__file__).resolve().parents[1]


def report(spec_text=GOOD_SPEC, tier="standard", approvals=None, waivers=None,
           provenance=None):
    spec = parse_spec(spec_text)
    artifacts = plan_artifacts(spec)
    return run_gates(spec, test_plan_text=artifacts["test-plan.md"],
                     checklist_text=artifacts["security-checklist.md"],
                     approvals=approvals if approvals is not None else approvals_for(spec),
                     waivers=waivers, provenance=provenance,
                     policy=load_policy(None, tier))


class TestPolicyTiers(unittest.TestCase):
    def test_low_tier_needs_only_two_approvals(self):
        spec = parse_spec(GOOD_SPEC)
        result = report(tier="low", approvals=approvals_for(spec, gates=("spec", "release")))
        self.assertTrue(result.passed, result.to_markdown())

    def test_approval_duration_capped_by_tier(self):
        spec = parse_spec(GOOD_SPEC)
        approvals = approvals_for(spec)  # 7-day validity
        now = datetime.now(timezone.utc)
        approvals["security"]["expires_at"] = (
            now + timedelta(days=60)).isoformat(timespec="seconds")
        result = report(tier="high", approvals=approvals,
                        provenance=[{"agent": "a", "model": "m", "prompt_version": "1",
                                     "tools": [], "cost_usd": 0,
                                     "spec_sha256": spec.source_hash}])
        self.assertFalse(result.passed)
        self.assertIn("exceeds policy maximum", result.to_markdown())

    def test_critical_tier_allows_no_waivers(self):
        vague = GOOD_SPEC.replace(
            "validate an uploaded file against the schema within 10 seconds",
            "be fast and seamless for everyone involved")
        spec = parse_spec(vague)
        now = datetime.now(timezone.utc)
        waiver = {"requirement-quality": {
            "approver": "Jane", "at": now.isoformat(timespec="seconds"),
            "expires_at": (now + timedelta(days=7)).isoformat(timespec="seconds"),
            "spec_sha256": spec.source_hash, "reason": "legacy"}}
        result = report(vague, tier="critical", approvals=approvals_for(spec),
                        waivers=waiver,
                        provenance=[{"agent": "a", "model": "m", "prompt_version": "1",
                                     "tools": [], "cost_usd": 0,
                                     "spec_sha256": spec.source_hash}])
        self.assertFalse(result.passed)
        self.assertIn("Waiver rejected", result.to_markdown())

    def test_unknown_tier_is_an_error(self):
        with self.assertRaises(ValueError):
            load_policy(None, "extreme")


class TestProvenance(unittest.TestCase):
    def test_high_tier_requires_provenance(self):
        result = report(tier="high")
        self.assertFalse(result.passed)
        self.assertIn("requires agent provenance", result.to_markdown())

    def test_provenance_cli_records_and_gate_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            spec_path = root / "spec.md"
            spec_path.write_text(GOOD_SPEC)
            plan, approvals = root / "plan", root / "approvals.json"
            self.assertEqual(main(["plan", str(spec_path), "--out", str(plan)]), 0)
            for gate in ["spec", "architecture", "security", "release"]:
                main(["approve", gate, "--by", "Jane", "--spec", str(spec_path),
                      "--approvals", str(approvals), "--expires-days", "7"])
            self.assertEqual(main(["provenance", "--agent", "Muse",
                                   "--model", "test-model", "--prompt-version", "v3",
                                   "--tools", "editor,tests", "--cost-usd", "1.25",
                                   "--spec", str(spec_path),
                                   "--approvals", str(approvals)]), 0)
            self.assertEqual(main(["check", str(spec_path), "--plan", str(plan),
                                   "--approvals", str(approvals), "--tier", "high"]), 0)
            data = json.loads(approvals.read_text())
            self.assertEqual(data["provenance"][0]["model"], "test-model")
            self.assertEqual(data["provenance"][0]["tools"], ["editor", "tests"])


class TestSemanticEval(unittest.TestCase):
    def test_eval_dataset_f1(self):
        rows = [json.loads(line) for line in
                (ROOT / "evals" / "spec_quality.jsonl").read_text().splitlines() if line]
        tp = fp = fn = 0
        for row in rows:
            flagged = bool(requirement_smells(Requirement("REQ-000", row["text"])))
            tp += flagged and row["smell"]
            fp += flagged and not row["smell"]
            fn += row["smell"] and not flagged
        precision = tp / (tp + fp) if tp + fp else 1.0
        recall = tp / (tp + fn) if tp + fn else 1.0
        f1 = 2 * precision * recall / (precision + recall)
        self.assertGreaterEqual(f1, 0.85, f"P={precision:.2f} R={recall:.2f}")

    def test_semantic_advisory_vs_blocking(self):
        smelly = GOOD_SPEC.replace(
            "The portal shall validate an uploaded file against the schema within 10 seconds",
            "The portal shall manage uploads appropriately")
        spec = parse_spec(smelly)
        advisory = report(smelly, tier="standard", approvals=approvals_for(spec))
        self.assertTrue(advisory.passed, advisory.to_markdown())
        self.assertIn("advisory", advisory.to_markdown().lower())
        blocking = report(smelly, tier="high", approvals=approvals_for(spec),
                          provenance=[{"agent": "a", "model": "m", "prompt_version": "1",
                                       "tools": [], "cost_usd": 0,
                                       "spec_sha256": spec.source_hash}])
        self.assertFalse(blocking.passed)


if __name__ == "__main__":
    unittest.main()
