"""The sample product, tested requirement by requirement.

Each test names the spec requirement (REQ-xxx in
examples/supplier-onboarding/spec.md) it verifies -- the traceability the
toolkit's test plan demands, demonstrated on real code.
"""

import importlib.util
import sys
import unittest
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "examples" / "supplier-onboarding" / "app"
spec = importlib.util.spec_from_file_location("portal", APP / "portal.py")
portal_module = importlib.util.module_from_spec(spec)
sys.modules["portal"] = portal_module  # dataclasses resolve types via sys.modules
spec.loader.exec_module(portal_module)
SupplierPortal = portal_module.SupplierPortal

CLEAN = (APP / "sample_clean.csv").read_text()
DIRTY = (APP / "sample_dirty.csv").read_text()
PASSWORD = "correct-horse-battery-staple"


class TestSampleProduct(unittest.TestCase):
    def setUp(self):
        self.portal = SupplierPortal()
        self.portal.create_account("ops@supplier.example", PASSWORD)

    def test_req001_account_and_authentication(self):
        self.assertTrue(self.portal.authenticate("ops@supplier.example", PASSWORD))
        self.assertFalse(self.portal.authenticate("ops@supplier.example", "wrong-password!"))
        with self.assertRaises(ValueError):
            self.portal.create_account("not-an-email", PASSWORD)
        with self.assertRaises(ValueError):
            self.portal.create_account("short@supplier.example", "short")
        # Passwords are hashed, never stored in plain text.
        stored = str(self.portal._accounts)
        self.assertNotIn(PASSWORD, stored)

    def test_req002_validation_reports_every_error_with_row_and_column(self):
        errors = self.portal.validate_price_list(DIRTY)
        self.assertEqual(len(errors), 6)
        locations = {(e.row, e.column) for e in errors}
        self.assertIn((3, "sku"), locations)       # duplicate
        self.assertIn((3, "price"), locations)     # not a number
        self.assertIn((4, "price"), locations)     # negative
        self.assertIn((5, "product_name"), locations)
        self.assertEqual(self.portal.validate_price_list(CLEAN), [])
        missing = self.portal.validate_price_list("sku,price\nA,1\n")
        self.assertTrue(any("missing" in e.message for e in missing))

    def test_req003_clean_submission_auto_certifies(self):
        result = self.portal.submit_price_list("ops@supplier.example", CLEAN)
        self.assertEqual(result.status, "certified")
        self.assertEqual(self.portal.review_queue, [])

    def test_req004_dirty_submission_routes_to_reviewer_with_summary(self):
        result = self.portal.submit_price_list("ops@supplier.example", DIRTY)
        self.assertEqual(result.status, "needs_review")
        self.assertEqual(len(self.portal.review_queue), 1)
        self.assertIn("Top blocking errors", result.reviewer_summary)

    def test_req005_audit_trail_records_decisions(self):
        self.portal.submit_price_list("ops@supplier.example", CLEAN)
        self.portal.submit_price_list("ops@supplier.example", DIRTY)
        events = [e["event"] for e in self.portal.audit_trail]
        self.assertEqual(events, ["account_created", "auto_certified",
                                  "routed_to_reviewer"])

    def test_req006_supplier_notified_of_each_decision(self):
        self.portal.submit_price_list("ops@supplier.example", CLEAN)
        self.portal.submit_price_list("ops@supplier.example", DIRTY)
        self.assertEqual(len(self.portal.outbox), 2)
        self.assertIn("certified", self.portal.outbox[0]["body"])
        self.assertIn("needs review", self.portal.outbox[1]["body"])

    def test_submission_requires_account(self):
        with self.assertRaises(ValueError):
            self.portal.submit_price_list("ghost@supplier.example", CLEAN)


if __name__ == "__main__":
    unittest.main()
