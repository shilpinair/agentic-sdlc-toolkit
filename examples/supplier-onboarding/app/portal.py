"""Reference implementation of the supplier-onboarding spec.

Deliberately small and dependency-free: this is the *sample product code*
that went through the toolkit's process (spec -> plan -> code -> tests ->
gates -> human approval), not a production system. Each method maps to a
requirement ID in ../spec.md.
"""

from __future__ import annotations

import csv
import hashlib
import hmac
import io
import re
import secrets
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone

REQUIRED_COLUMNS = ["sku", "product_name", "price", "unit"]
VALID_UNITS = {"each", "case", "kg", "lb", "liter"}
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@dataclass
class ValidationError:
    row: int
    column: str
    message: str

    def __str__(self) -> str:
        return f"row {self.row}, column '{self.column}': {self.message}"


@dataclass
class Submission:
    supplier_email: str
    status: str  # "certified" | "needs_review"
    errors: list[ValidationError] = field(default_factory=list)
    reviewer_summary: str = ""
    decided_at: str = ""


class SupplierPortal:
    """In-memory portal implementing REQ-001 .. REQ-006 from the spec."""

    def __init__(self) -> None:
        self._accounts: dict[str, dict] = {}
        self.audit_trail: list[dict] = []      # REQ-005
        self.outbox: list[dict] = []           # REQ-006 (simulated email)
        self.review_queue: list[Submission] = []  # REQ-004

    # REQ-001: account creation with email + password authentication
    def create_account(self, email: str, password: str) -> None:
        if not EMAIL_RE.match(email):
            raise ValueError(f"invalid email address: {email!r}")
        if len(password) < 12:
            raise ValueError("password must be at least 12 characters")
        if email in self._accounts:
            raise ValueError(f"account already exists for {email}")
        salt = secrets.token_bytes(16)
        digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 200_000)
        self._accounts[email] = {"salt": salt.hex(), "hash": digest.hex()}
        self._audit("account_created", email)

    def authenticate(self, email: str, password: str) -> bool:
        account = self._accounts.get(email)
        if not account:
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode(), bytes.fromhex(account["salt"]), 200_000)
        return hmac.compare_digest(digest.hex(), account["hash"])

    # REQ-002: validate an uploaded price list, reporting every error
    def validate_price_list(self, csv_text: str) -> list[ValidationError]:
        reader = csv.DictReader(io.StringIO(csv_text))
        errors: list[ValidationError] = []
        if reader.fieldnames is None:
            return [ValidationError(0, "<file>", "file is empty or has no header row")]
        for column in REQUIRED_COLUMNS:
            if column not in reader.fieldnames:
                errors.append(ValidationError(0, column, "required column is missing"))
        if errors:
            return errors

        seen_skus: set[str] = set()
        for row_number, row in enumerate(reader, start=2):  # header is row 1
            sku = (row.get("sku") or "").strip()
            if not sku:
                errors.append(ValidationError(row_number, "sku", "sku is empty"))
            elif sku in seen_skus:
                errors.append(ValidationError(row_number, "sku", f"duplicate sku {sku!r}"))
            seen_skus.add(sku)
            if not (row.get("product_name") or "").strip():
                errors.append(ValidationError(row_number, "product_name", "product_name is empty"))
            price_raw = (row.get("price") or "").strip()
            try:
                if float(price_raw) <= 0:
                    errors.append(ValidationError(row_number, "price", "price must be greater than 0"))
            except ValueError:
                errors.append(ValidationError(row_number, "price", f"price {price_raw!r} is not a number"))
            unit = (row.get("unit") or "").strip().lower()
            if unit not in VALID_UNITS:
                errors.append(ValidationError(
                    row_number, "unit", f"unit {unit!r} not in {sorted(VALID_UNITS)}"))
        return errors

    # REQ-003 + REQ-004: auto-certify clean submissions; route failures
    # to a human reviewer with a summary of the top blocking errors.
    def submit_price_list(self, email: str, csv_text: str) -> Submission:
        if email not in self._accounts:
            raise ValueError(f"no account for {email}; create one first")
        errors = self.validate_price_list(csv_text)
        if not errors:
            submission = Submission(email, "certified", decided_at=_now())
            self._audit("auto_certified", email)
        else:
            top = Counter(e.column for e in errors).most_common(5)
            summary = ("Top blocking errors: " +
                       "; ".join(f"{col} ({n} error{'s' if n != 1 else ''})"
                                 for col, n in top) +
                       f". First: {errors[0]}")
            submission = Submission(email, "needs_review", errors,
                                    reviewer_summary=summary, decided_at=_now())
            self.review_queue.append(submission)
            self._audit("routed_to_reviewer", email, detail=summary)
        self._notify(email, submission)  # REQ-006
        return submission

    # REQ-005: audit trail of every decision
    def _audit(self, event: str, email: str, detail: str = "") -> None:
        self.audit_trail.append(
            {"event": event, "supplier": email, "at": _now(), "detail": detail})

    # REQ-006: notify the supplier of the decision (simulated outbox)
    def _notify(self, email: str, submission: Submission) -> None:
        if submission.status == "certified":
            body = "Your price list passed all checks and is certified. Welcome aboard!"
        else:
            body = (f"Your price list needs review: {len(submission.errors)} "
                    f"issue(s) found. {submission.reviewer_summary}")
        self.outbox.append({"to": email, "subject": "Onboarding decision",
                            "body": body, "at": _now()})
