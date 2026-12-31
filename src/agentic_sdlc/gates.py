"""Quality gates for an agentic, spec-based SDLC.

Design principles:
- Agents generate; deterministic gates verify; humans approve.
- A gate either passes with evidence or fails with an actionable reason.
- Risk keywords in the spec (auth, PII, payments, ...) automatically pull
  in the corresponding security controls -- the spec drives the checklist,
  not someone's memory.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
from datetime import datetime, timezone
from dataclasses import dataclass, field
from pathlib import Path

from .spec import Spec

VAGUE_TERMS = [
    "fast", "quickly", "easy", "easily", "seamless", "robust", "scalable",
    "user-friendly", "intuitive", "etc", "and so on", "as needed", "soon",
]

# keyword -> controls that must appear in the security checklist / be addressed
RISK_CONTROLS: dict[str, list[str]] = {
    "password": ["Hash credentials with a modern KDF (argon2/bcrypt)", "Rate-limit and lock out repeated auth failures"],
    "login": ["Session timeout and secure cookie flags", "Rate-limit and lock out repeated auth failures"],
    "authentication": ["Session timeout and secure cookie flags", "Audit-log authentication events"],
    "pii": ["Data-minimization review: collect only required fields", "Encryption at rest and in transit", "Retention and deletion policy documented"],
    "personal data": ["Data-minimization review: collect only required fields", "Retention and deletion policy documented"],
    "payment": ["PCI scope review; never store raw card numbers", "Idempotency keys on payment operations"],
    "upload": ["File-type allowlist and size limits", "Malware scanning of uploaded files"],
    "api key": ["Secrets stored in a vault, never in code or logs", "Key rotation plan"],
    "llm": ["Prompt-injection threat model", "Output validation before acting on model responses", "Eval set with regression gate in CI"],
    "agent": ["Human approval gate before irreversible agent actions", "Audit trail of agent decisions and tool calls"],
    "delete": ["Soft-delete or backup/restore path verified", "Authorization check on destructive operations"],
}

APPROVAL_GATES = ["spec", "architecture", "security", "release"]


@dataclass
class GateResult:
    name: str
    passed: bool
    details: list[str] = field(default_factory=list)


@dataclass
class GateReport:
    results: list[GateResult] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return all(r.passed for r in self.results)

    @property
    def score(self) -> int:
        if not self.results:
            return 0
        return round(100 * sum(r.passed for r in self.results) / len(self.results))

    def to_markdown(self) -> str:
        lines = [f"# Quality Gate Report", "", f"**Score: {self.score}/100** — "
                 f"{'ALL GATES PASSED' if self.passed else 'GATES FAILING'}", ""]
        for r in self.results:
            lines.append(f"## {'✅' if r.passed else '❌'} {r.name}")
            lines += [f"- {d}" for d in r.details] or ["- (no details)"]
            lines.append("")
        return "\n".join(lines)

    def to_json(self) -> str:
        return json.dumps(
            {"passed": self.passed, "score": self.score,
             "gates": [{"name": r.name, "passed": r.passed, "details": r.details}
                       for r in self.results]},
            indent=2)


def _has_number(text: str) -> bool:
    return bool(re.search(r"\d", text))


def check_spec_completeness(spec: Spec) -> GateResult:
    missing = spec.missing_sections()
    details = [f"Missing or empty section: ## {s.title()}" for s in missing]
    if not spec.requirements:
        details.append("No bulleted requirements found under ## Requirements")
    for rid in spec.duplicate_ids:
        details.append(f"Duplicate requirement ID {rid} — IDs must be unique and never reused")
    if not details:
        details.append(f"All required sections present; {len(spec.requirements)} requirements parsed")
    return GateResult("Spec completeness",
                      not missing and bool(spec.requirements) and not spec.duplicate_ids,
                      details)


def check_requirement_quality(spec: Spec) -> GateResult:
    details, ok = [], True
    for req in spec.requirements:
        lowered = req.text.lower()
        vague = [t for t in VAGUE_TERMS if re.search(rf"\b{re.escape(t)}\b", lowered)]
        if vague and not _has_number(req.text):
            ok = False
            details.append(f"{req.id}: vague term(s) {vague} with no measurable bound — quantify it")
        if len(req.text.split()) < 5:
            ok = False
            details.append(f"{req.id}: too short to be testable — state actor, action, and outcome")
    if ok and spec.requirements:
        details.append(f"All {len(spec.requirements)} requirements are specific and testable")
    return GateResult("Requirement quality", ok and bool(spec.requirements), details)


def check_metrics(spec: Spec) -> GateResult:
    metrics = spec.bullets("success metrics")
    quantified = [m for m in metrics if _has_number(m)]
    ok = bool(metrics) and len(quantified) == len(metrics)
    details = [f"Unquantified metric: {m!r} — add a number and a timeframe"
               for m in metrics if not _has_number(m)]
    if not metrics:
        details.append("No bulleted success metrics found")
    if ok:
        details.append(f"{len(metrics)} quantified success metrics")
    return GateResult("Success metrics", ok, details)


def triggered_controls(spec: Spec) -> dict[str, list[str]]:
    text = spec.full_text()
    return {kw: controls for kw, controls in RISK_CONTROLS.items()
            if re.search(rf"\b{re.escape(kw)}\b", text)}


def check_security_coverage(spec: Spec, checklist_text: str = "") -> GateResult:
    triggered = triggered_controls(spec)
    if not triggered:
        return GateResult("Security coverage", True,
                          ["No risk keywords detected in spec; baseline checklist applies"])
    details, ok = [], True
    for keyword, controls in sorted(triggered.items()):
        for control in controls:
            if checklist_text and control.lower() not in checklist_text.lower():
                ok = False
                details.append(f"Spec mentions '{keyword}' but checklist is missing: {control}")
            else:
                details.append(f"'{keyword}' → {control}")
    return GateResult("Security coverage", ok, details)


def check_traceability(spec: Spec, test_plan_text: str = "") -> GateResult:
    if not test_plan_text:
        return GateResult("Traceability", False,
                          ["No test plan found — run `sdlc plan` to generate one"])
    missing = [r.id for r in spec.requirements if r.id not in test_plan_text]
    details = [f"{rid} has no test case in the test plan" for rid in missing]
    if not missing:
        details.append(f"All {len(spec.requirements)} requirements traced to test cases")
    return GateResult("Traceability", not missing, details)


# --- Approvals & waivers -------------------------------------------------
# An approval is only meaningful if it is bound to the exact spec that was
# approved (SHA-256), expires, and — when SDLC_APPROVAL_KEY is configured —
# carries an HMAC signature that a local file edit cannot forge. In an
# enterprise deployment the key lives in a KMS/forge integration and the
# approver identity comes from SSO; the verification logic is identical.

APPROVAL_KEY_ENV = "SDLC_APPROVAL_KEY"
WAIVABLE_GATES = ["spec-completeness", "requirement-quality", "success-metrics",
                  "security-coverage", "traceability", "artifact-freshness"]


def _signing_key() -> bytes | None:
    key = os.environ.get(APPROVAL_KEY_ENV, "")
    return key.encode() if key else None


def sign_record(record: dict) -> dict:
    """Return a copy of the record with an HMAC signature, if a key is set."""
    key = _signing_key()
    record = {k: v for k, v in record.items() if k != "signature"}
    if key:
        payload = json.dumps(record, sort_keys=True).encode()
        record["signature"] = hmac.new(key, payload, hashlib.sha256).hexdigest()
    return record


def _verify_record(record: dict, spec: Spec, kind: str,
                   max_days: int | None = None) -> str | None:
    """Return a failure reason, or None if the record is valid for this spec."""
    if record.get("spec_sha256") != spec.source_hash:
        return (f"{kind} was recorded against a different spec version "
                f"(hash mismatch) — re-approve the current spec")
    expires = record.get("expires_at", "")
    try:
        expiry = datetime.fromisoformat(expires)
    except ValueError:
        return f"{kind} has no valid expiry — approvals and waivers must expire"
    if expiry < datetime.now(timezone.utc):
        return f"{kind} expired at {expires} — re-approve"
    if max_days is not None:
        try:
            issued = datetime.fromisoformat(record.get("at", ""))
            if (expiry - issued).days > max_days:
                return (f"{kind} validity exceeds policy maximum of {max_days} days "
                        f"for this risk tier")
        except ValueError:
            return f"{kind} has no valid issue date"
    key = _signing_key()
    signature = record.get("signature")
    if key and not signature:
        return f"{kind} is unsigned but {APPROVAL_KEY_ENV} is configured — refusing"
    if signature and not key:
        return f"{kind} is signed but {APPROVAL_KEY_ENV} is not configured to verify it"
    if key and signature:
        payload = json.dumps({k: v for k, v in record.items() if k != "signature"},
                             sort_keys=True).encode()
        expected = hmac.new(key, payload, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, signature):
            return f"{kind} signature verification failed — record may have been tampered with"
    return None


def load_approval_file(path: Path) -> tuple[dict, dict, list]:
    """Return (approvals, waivers, provenance). Legacy flat format accepted."""
    if not path.exists():
        return {}, {}, []
    data = json.loads(path.read_text())
    if "approvals" in data or "waivers" in data or "provenance" in data:
        return data.get("approvals", {}), data.get("waivers", {}), data.get("provenance", [])
    return data, {}, []


def load_approvals(path: Path) -> dict:
    return load_approval_file(path)[0]


def check_approvals(spec: Spec, approvals: dict,
                    required: list[str] | None = None,
                    max_days: int | None = None) -> GateResult:
    required = required or APPROVAL_GATES
    details, ok = [], True
    for gate in required:
        entry = approvals.get(gate)
        if not entry or not entry.get("approver"):
            ok = False
            details.append(f"{gate}: awaiting human approval — run `sdlc approve {gate} --by <name>`")
            continue
        problem = _verify_record(entry, spec, f"{gate} approval", max_days)
        if problem:
            ok = False
            details.append(problem)
        else:
            signed = " (signed)" if entry.get("signature") else ""
            details.append(f"{gate}: approved by {entry['approver']} at {entry.get('at', '?')}, "
                           f"bound to spec {spec.source_hash[:12]}…, "
                           f"expires {entry.get('expires_at', '?')}{signed}")
    return GateResult("Human approvals", ok, details)


def _gate_slug(name: str) -> str:
    return name.lower().replace(" ", "-")


def apply_waivers(spec: Spec, results: list[GateResult], waivers: dict,
                  max_days: int | None = None) -> list[GateResult]:
    """A valid waiver converts a failing gate to a pass, loudly.

    Waivers are hash-bound, expiring, reasoned, and signed under the same
    rules as approvals. Human approvals themselves cannot be waived.
    """
    out = []
    for result in results:
        slug = _gate_slug(result.name)
        waiver = waivers.get(slug)
        if result.passed or not waiver or slug not in WAIVABLE_GATES:
            out.append(result)
            continue
        problem = _verify_record(waiver, spec, f"{slug} waiver", max_days)
        if problem:
            out.append(GateResult(result.name, False,
                                  result.details + [f"Waiver rejected: {problem}"]))
        else:
            out.append(GateResult(result.name, True, result.details + [
                f"WAIVED by {waiver.get('approver', '?')} until {waiver.get('expires_at')}: "
                f"{waiver.get('reason', '(no reason recorded)')}"]))
    return out


def check_provenance(spec: Spec, provenance: list, required: bool) -> GateResult:
    """Agent provenance: which model/prompt/tools produced this work."""
    matching = [r for r in provenance if r.get("spec_sha256") == spec.source_hash]
    if not matching:
        if required:
            return GateResult("Agent provenance", False,
                              ["Policy requires agent provenance for this risk tier; "
                               "none recorded for the current spec — run `sdlc provenance`"])
        return GateResult("Agent provenance", True,
                          ["No agent provenance recorded (not required at this tier)"])
    details = []
    for r in matching:
        problem = None
        key = _signing_key()
        if key and not r.get("signature"):
            problem = "unsigned provenance record refused (key configured)"
        elif r.get("signature") and key:
            payload = json.dumps({k: v for k, v in r.items() if k != "signature"},
                                 sort_keys=True).encode()
            if not hmac.compare_digest(
                    hmac.new(key, payload, hashlib.sha256).hexdigest(), r["signature"]):
                problem = "provenance signature verification failed"
        if problem:
            return GateResult("Agent provenance", False, [problem])
        details.append(f"{r.get('agent', '?')} · model {r.get('model', '?')} · "
                       f"prompt {r.get('prompt_version', '?')} · "
                       f"tools {', '.join(r.get('tools', [])) or 'none'} · "
                       f"cost ${r.get('cost_usd', 0)}")
    return GateResult("Agent provenance", True, details)


def run_gates(spec: Spec, *, test_plan_text: str = "", checklist_text: str = "",
              approvals: dict | None = None, waivers: dict | None = None,
              provenance: list | None = None, policy=None,
              required_approvals: list[str] | None = None,
              extra_results: list[GateResult] | None = None) -> GateReport:
    from .policy import Policy
    from .semantic import check_semantic
    policy = policy or Policy()
    results = [
        check_spec_completeness(spec),
        check_requirement_quality(spec),
        check_metrics(spec),
        check_security_coverage(spec, checklist_text),
        check_traceability(spec, test_plan_text),
        check_semantic(spec, policy.semantic_mode),
        check_provenance(spec, provenance or [], policy.require_provenance),
        *(extra_results or []),
        check_approvals(spec, approvals or {},
                        required_approvals or policy.required_approvals,
                        policy.max_approval_days),
    ]
    return GateReport(results=apply_waivers(spec, results, waivers or {},
                                            policy.max_waiver_days))
