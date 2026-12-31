"""Run the sample product end to end: two suppliers, one clean, one messy.

    python examples/supplier-onboarding/app/demo.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from portal import SupplierPortal

portal = SupplierPortal()
here = Path(__file__).parent

for email, filename in [("clean@supplier.example", "sample_clean.csv"),
                        ("messy@supplier.example", "sample_dirty.csv")]:
    portal.create_account(email, "correct-horse-battery-staple")
    result = portal.submit_price_list(email, (here / filename).read_text())
    print(f"\n{email} -> {result.status.upper()}")
    for error in result.errors:
        print(f"  {error}")
    if result.reviewer_summary:
        print(f"  reviewer summary: {result.reviewer_summary}")

print("\n--- notifications sent ---")
for mail in portal.outbox:
    print(f"to {mail['to']}: {mail['body']}")
print("\n--- audit trail ---")
for entry in portal.audit_trail:
    print(f"{entry['at']}  {entry['event']:20s}  {entry['supplier']}")
