"""Generate delivery artifacts from a parsed spec.

Everything generated here is a *draft for human review*: issues an agent or
engineer can pick up, a test plan traced to requirement IDs, and checklists
derived from the risks actually named in the spec.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .gates import GateResult, triggered_controls
from .spec import Spec


def issues_markdown(spec: Spec) -> str:
    lines = [f"# Implementation issues — {spec.title or 'Untitled'}", "",
             "Generated from the spec. One issue per requirement; each carries its",
             "requirement ID so work stays traceable back to the spec.", ""]
    for req in spec.requirements:
        lines += [f"## [{req.id}] {req.text}", "",
                  "- [ ] Design note reviewed (architecture gate)",
                  "- [ ] Implementation complete with unit tests",
                  f"- [ ] Test case TC-{req.id} passing (see test plan)",
                  "- [ ] Security checklist items for this requirement addressed",
                  "- [ ] Human review approved before merge", ""]
    return "\n".join(lines)


def issues_json(spec: Spec) -> str:
    return json.dumps(
        [{"id": r.id, "title": r.text, "labels": ["spec-driven", "needs-human-review"]}
         for r in spec.requirements], indent=2)


def test_plan_markdown(spec: Spec) -> str:
    lines = [f"# Test plan — {spec.title or 'Untitled'}", "",
             "Master plan. Detailed plans by level:", "",
             "- [Unit](unit-test-plan.md) — isolated units, mocked dependencies",
             "- [Integration](integration-test-plan.md) — component boundaries & failure modes",
             "- [E2E functional](e2e-test-plan.md) — complete user journeys",
             "- [Non-functional](nonfunctional-test-plan.md) — performance, security, reliability, observability",
             "",
             "| Test case | Requirement | Type | Expected result |",
             "|---|---|---|---|"]
    for req in spec.requirements:
        lines.append(f"| TC-{req.id} | {req.id} | functional | {req.text} |")
        lines.append(f"| TC-{req.id}-NEG | {req.id} | negative/edge | "
                     f"Invalid input for {req.id} is rejected with a clear error |")
    lines += ["", "## Non-functional checks", "",
              "- [ ] Performance: latency/throughput measured against spec metrics",
              "- [ ] Security: checklist in `security-checklist.md` fully addressed",
              "- [ ] Observability: logs, metrics, and alerts cover each requirement",
              "- [ ] Rollback: previous version restorable within the stated window", ""]
    return "\n".join(lines)


def security_checklist_markdown(spec: Spec) -> str:
    lines = [f"# Security checklist — {spec.title or 'Untitled'}", "",
             "Controls below are triggered by risk keywords found in the spec.",
             "Check each item or record a written exception with a human approver.", "",
             "## Baseline", "",
             "- [ ] Threat model reviewed (architecture gate)",
             "- [ ] Dependencies scanned for known vulnerabilities in CI",
             "- [ ] Secrets in a vault; none in code, logs, or prompts", ""]
    triggered = triggered_controls(spec)
    if triggered:
        lines += ["## Spec-triggered controls", ""]
        seen: set[str] = set()
        for keyword, controls in sorted(triggered.items()):
            for control in controls:
                if control not in seen:
                    seen.add(control)
                    lines.append(f"- [ ] {control}  _(trigger: “{keyword}”)_")
        lines.append("")
    return "\n".join(lines)


def release_checklist_markdown(spec: Spec) -> str:
    metrics = spec.bullets("success metrics") or ["(define success metrics in the spec)"]
    lines = [f"# Release readiness — {spec.title or 'Untitled'}", "",
             "- [ ] All quality gates pass (`sdlc check`)",
             "- [ ] Human approvals recorded for spec, architecture, security, release",
             "- [ ] Rollback plan tested, not just documented",
             "- [ ] Dashboards and alerts live before traffic ramps",
             "- [ ] Support/runbook updated", "",
             "## Success metrics to watch after launch", ""]
    lines += [f"- [ ] {m}" for m in metrics]
    lines.append("")
    return "\n".join(lines)


def traceability_csv(spec: Spec) -> str:
    rows = ["requirement_id,requirement,test_cases,issue"]
    for req in spec.requirements:
        text = req.text.replace('"', '""')
        rows.append(f'{req.id},"{text}","TC-{req.id};TC-{req.id}-NEG",[{req.id}]')
    return "\n".join(rows) + "\n"


def _mermaid_label(text: str, limit: int = 64) -> str:
    text = text.replace('"', "'").replace("[", "(").replace("]", ")")
    text = text.replace("{", "(").replace("}", ")").replace("|", "/")
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


# keyword in spec -> (node id, label, edge label from the core service)
_COMPONENT_RULES = [
    (("password", "login", "authentication"), "Auth", "Identity & authentication", "verifies"),
    (("upload", "file"), "Files", "File intake & validation", "validates"),
    (("llm", "agent"), "Agent", "AI agent / LLM service", "summarizes & recommends"),
    (("reviewer", "human review", "approval"), "Reviewer", "Human reviewer", "approves exceptions"),
    (("audit",), "Audit", "Audit log", "records decisions"),
    (("email", "notify", "notification"), "Notify", "Notification service", "notifies"),
    (("payment",), "Payments", "Payment provider", "charges"),
    (("search",), "Search", "Search index", "queries"),
]


def architecture_diagram_markdown(spec: Spec) -> str:
    """Mermaid architecture diagram inferred from what the spec mentions.

    A draft for the architecture gate: components appear only when the spec
    actually calls for them, mirroring the security-checklist triggers.
    """
    text = spec.full_text()
    title = _mermaid_label(spec.title or "System", 48)
    lines = [f"# Architecture diagram — {spec.title or 'Untitled'}", "",
             "Generated from the spec as a draft for the architecture gate.",
             "Components appear only when the spec mentions them; a human",
             "architect owns the final design.", "",
             "```mermaid", "flowchart LR",
             '    Customer["Customer"] --> API["Web / API layer"]',
             f'    API --> Core["{title}"]',
             '    Core --> DB[("Data store")]']
    for keywords, node, label, edge in _COMPONENT_RULES:
        if any(k in text for k in keywords):
            lines.append(f'    Core -->|{edge}| {node}["{label}"]')
    lines += ["```", ""]
    return "\n".join(lines)


def user_flow_diagram_markdown(spec: Spec) -> str:
    """Mermaid user-flow diagram: one step per requirement, in spec order."""
    lines = [f"# User flow — {spec.title or 'Untitled'}", "",
             "Generated from the spec: each step is a requirement, so the flow",
             "stays traceable. Reorder or branch it during design review.", "",
             "```mermaid", "flowchart TD",
             '    Start(["Start"])']
    previous = "Start"
    for req in spec.requirements:
        node = req.id.replace("-", "")
        label = _mermaid_label(f"{req.id}: {req.text}")
        lines.append(f'    {previous} --> {node}["{label}"]')
        previous = node
    metrics = spec.bullets("success metrics")
    if metrics:
        label = _mermaid_label("Success: " + metrics[0])
        lines.append(f'    {previous} --> Done{{"{label}"}}')
    else:
        lines.append(f'    {previous} --> Done(["Done"])')
    lines += ["```", ""]
    return "\n".join(lines)


def unit_test_plan_markdown(spec: Spec) -> str:
    lines = [f"# Unit test plan — {spec.title or 'Untitled'}", "",
             "Scope: smallest testable units, in isolation, with external",
             "dependencies mocked. Fast enough to run on every commit.", "",
             "| Test case | Requirement | Focus |",
             "|---|---|---|"]
    for req in spec.requirements:
        lines.append(f"| UT-{req.id} | {req.id} | Happy path: {req.text} |")
        lines.append(f"| UT-{req.id}-EDGE | {req.id} | Boundary/invalid input rejected cleanly |")
    lines += ["", "## Standards", "",
              "- [ ] Coverage gate enforced in CI (fail under the agreed threshold)",
              "- [ ] No network, filesystem, or clock dependence; deterministic",
              "- [ ] Each test names the requirement it verifies", ""]
    return "\n".join(lines)


def _inferred_components(spec: Spec) -> list[tuple[str, str]]:
    text = spec.full_text()
    return [(label, edge) for keywords, _node, label, edge in _COMPONENT_RULES
            if any(k in text for k in keywords)]


def integration_test_plan_markdown(spec: Spec) -> str:
    components = _inferred_components(spec) or [("Data store", "persists")]
    lines = [f"# Integration test plan — {spec.title or 'Untitled'}", "",
             "Scope: contracts and failure modes at each component boundary",
             "the spec implies. Real dependencies (or faithful fakes), no mocks",
             "of the boundary under test.", "",
             "| Test case | Boundary | Contract & failure mode |",
             "|---|---|---|"]
    for i, (label, edge) in enumerate(components, start=1):
        lines.append(f"| IT-{i:03d} | Core ↔ {label} | Happy-path contract ({edge}); "
                     f"timeout, retry, and partial-failure behavior verified |")
    lines += ["", "## Standards", "",
              "- [ ] Idempotency verified where retries are possible",
              "- [ ] Error responses carry actionable detail, no internal leakage",
              "- [ ] Test data is synthetic; no production or personal data", ""]
    return "\n".join(lines)


def e2e_test_plan_markdown(spec: Spec) -> str:
    goals = spec.bullets("goals")
    lines = [f"# E2E functional test plan — {spec.title or 'Untitled'}", "",
             "Scope: complete user journeys through the real system, in a",
             "production-like environment with synthetic data.", "",
             "## Journey 1: happy path", ""]
    lines += [f"{i}. [{req.id}] {req.text}" for i, req in enumerate(spec.requirements, 1)]
    lines += ["", "## Journey 2: failure and recovery", "",
              "1. Submit invalid input at the first data-entry step",
              "2. Verify a clear, actionable error and no partial state saved",
              "3. Correct the input and complete the journey successfully",
              "4. Verify the audit trail / history shows both attempts", "",
              "## Acceptance criteria (from spec goals)", ""]
    lines += [f"- [ ] {g}" for g in goals] or ["- [ ] (define goals in the spec)"]
    lines += ["", "## Standards", "",
              "- [ ] Runs against a deployed build, not mocks",
              "- [ ] Flaky-test quarantine process defined; no silent retries", ""]
    return "\n".join(lines)


def nonfunctional_test_plan_markdown(spec: Spec) -> str:
    metrics = spec.bullets("success metrics")
    triggered = triggered_controls(spec)
    lines = [f"# Non-functional test plan — {spec.title or 'Untitled'}", "",
             "Scope: performance, security, reliability, observability, and",
             "operability. Targets come from the spec where stated; anything",
             "marked TBD needs a human decision before the release gate.", "",
             "## Performance & scalability", ""]
    lines += [f"- [ ] Verify: {m}" for m in metrics] or \
             ["- [ ] TBD: define quantified performance targets in the spec"]
    lines += ["- [ ] Load test at expected peak + 2x headroom; report p50/p95/p99",
              "- [ ] Soak test for memory/resource leaks over a sustained window", "",
              "## Security", ""]
    if triggered:
        total = sum(len(c) for c in triggered.values())
        lines.append(f"- [ ] All {total} spec-triggered controls in "
                     "`security-checklist.md` verified by test, not just review")
    lines += ["- [ ] Dependency vulnerability scan clean in CI",
              "- [ ] AuthN/AuthZ negative tests on every protected operation", "",
              "## Reliability & recovery", "",
              "- [ ] Rollback to previous version tested within the stated window",
              "- [ ] Dependency-outage behavior verified (graceful degradation)",
              "- [ ] Backup restore drilled, not just configured", "",
              "## Observability & operability", "",
              "- [ ] Logs, metrics, and traces cover each requirement's outcome",
              "- [ ] Alerts fire on error-budget burn, tested with a synthetic fault",
              "- [ ] Runbook exercised by someone other than its author", "",
              "## Accessibility & usability", "",
              "- [ ] Keyboard-only completion of the primary journey",
              "- [ ] Screen-reader pass on primary screens; contrast checked", ""]
    return "\n".join(lines)


def _plan_artifacts_without_manifest(spec: Spec) -> dict[str, str]:
    return {
        "issues.md": issues_markdown(spec),
        "issues.json": issues_json(spec),
        "test-plan.md": test_plan_markdown(spec),
        "security-checklist.md": security_checklist_markdown(spec),
        "release-checklist.md": release_checklist_markdown(spec),
        "traceability.csv": traceability_csv(spec),
        "architecture.md": architecture_diagram_markdown(spec),
        "user-flow.md": user_flow_diagram_markdown(spec),
        "unit-test-plan.md": unit_test_plan_markdown(spec),
        "integration-test-plan.md": integration_test_plan_markdown(spec),
        "e2e-test-plan.md": e2e_test_plan_markdown(spec),
        "nonfunctional-test-plan.md": nonfunctional_test_plan_markdown(spec),
    }


def plan_artifacts(spec: Spec) -> dict[str, str]:
    """Filename -> content for everything `sdlc plan` writes.

    Includes manifest.json binding the artifacts to the exact spec hash,
    so drift between spec and plan is detectable in CI.
    """
    artifacts = _plan_artifacts_without_manifest(spec)
    manifest = {
        "spec_sha256": spec.source_hash,
        "artifacts": {name: hashlib.sha256(content.encode()).hexdigest()
                      for name, content in sorted(artifacts.items())},
    }
    artifacts["manifest.json"] = json.dumps(manifest, indent=2) + "\n"
    return artifacts


def check_artifact_drift(spec: Spec, plan_dir: Path) -> GateResult:
    """Fail if the plan on disk no longer matches the current spec."""
    expected = plan_artifacts(spec)
    problems = []
    for name, content in sorted(expected.items()):
        path = plan_dir / name
        if not path.exists():
            problems.append(f"{name} is missing — run `sdlc plan`")
        elif path.read_text() != content:
            problems.append(f"{name} is stale or hand-edited — regenerate with `sdlc plan`")
    if problems:
        return GateResult("Artifact freshness", False, problems)
    return GateResult("Artifact freshness", True,
                      [f"All {len(expected)} artifacts match spec {spec.source_hash[:12]}…"])
