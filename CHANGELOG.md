# Changelog

## 0.3.0

- Policy-as-code risk tiers (`low` / `standard` / `high` / `critical`)
  controlling required approvals, approval/waiver validity caps, provenance
  requirements, and semantic-review strictness; critical tier allows no waivers.
- Agent provenance records (`sdlc provenance`): agent, model, prompt version,
  tools, cost — hash-bound and signed under the same rules as approvals.
- Advisory semantic requirement checker with a labeled eval set
  (`evals/spec_quality.jsonl`) and F1 regression runner in CI.
- Opt-in local observability: structured JSONL events (`--log-file` /
  `SDLC_LOG_FILE`) and `sdlc report` aggregate. No network telemetry.

## 0.2.0

- Hash-bound, expiring human approvals with optional HMAC signing
  (`SDLC_APPROVAL_KEY`); unsigned/tampered records refused when a key is set.
- Stable author-assigned requirement IDs; duplicate IDs fail the gate.
- Artifact-drift detection via spec-hash manifest.
- Reasoned, expiring, hash-bound waivers (human approvals cannot be waived).

## 0.1.0

- Spec parser, plan generator (issues, test plans by level, security and
  release checklists, architecture/user-flow diagrams, traceability),
  deterministic quality gates, human approval checkpoints, worked example
  with a runnable reference implementation.
