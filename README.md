# Agentic SDLC Toolkit

[![Quality gates](https://github.com/shilpinair/agentic-sdlc-toolkit/actions/workflows/quality-gates.yml/badge.svg)](https://github.com/shilpinair/agentic-sdlc-toolkit/actions/workflows/quality-gates.yml)

**Agents generate. Gates verify. Humans approve.**

A spec-based software delivery toolkit for teams adopting AI agents in their
SDLC. You write one Markdown spec (PRFAQ-style); the toolkit generates the
delivery artifacts — implementation issues, traced test plans by level
(unit, integration, E2E functional, non-functional), a security
checklist derived from the risks your spec actually names, architecture and
user-flow diagrams (Mermaid, rendered natively by GitHub), and a release
checklist — and then enforces deterministic quality gates in CI, including
recorded human approvals at the spec, architecture, security, and release
checkpoints. Risk-tier policy-as-code, signed agent provenance, an advisory
semantic checker measured against a labeled eval set, and opt-in local
observability are built in — the governance layer most "AI SDLC" tools skip.

No LLM API key required: the gates are deterministic on purpose. Agents are
great at drafting; they should not be the ones grading their own homework.

## Why

Most "AI SDLC" failures aren't model failures — they're process failures:
vague requirements an agent happily builds the wrong thing from, security
controls nobody remembered to ask for, and no human checkpoint before an
irreversible action. This toolkit encodes the operating model that prevents
those:

1. **Spec first.** Problem, customer, goals, non-goals, numbered
   requirements, quantified success metrics, risks. The gate rejects vague,
   unmeasurable requirements ("fast", "seamless", "scalable") before any
   code is written.
2. **The spec drives the checklist.** Mention passwords, uploads, PII,
   payments, or an LLM agent in your spec and the corresponding security
   controls are pulled into the checklist automatically — and the gate fails
   if they're missing.
3. **Traceability by construction.** Every requirement gets an ID
   (`REQ-001`), an issue, and functional + negative test cases. The gate
   fails if any requirement has no test.
4. **Humans approve the irreversible.** Spec, architecture, security, and
   release approvals are recorded, bound to the exact spec hash, expiring,
   and optionally HMAC-signed — and CI enforces them. An agent can prepare
   everything; it cannot approve itself. Stricter risk tiers demand more:
   shorter approval validity, mandatory agent provenance, no waivers.

```mermaid
flowchart LR
    A[PRFAQ / Spec<br/>human + agent] --> B[sdlc plan<br/>issues · test plans · diagrams · checklists]
    B --> C[Implementation<br/>human or agent]
    C --> D[sdlc check<br/>deterministic gates in CI]
    D -->|fail| A
    D -->|pass| E[Human approval<br/>spec · architecture · security · release]
    E --> F[Release + metric watch]
```

## Quickstart

```bash
pip install .            # or: PYTHONPATH=src python -m agentic_sdlc.cli ...

sdlc init my-project                 # scaffold spec.md + approvals.json
# author my-project/spec.md (see templates/prfaq.md)
sdlc plan my-project/spec.md --out my-project/plan
sdlc check my-project/spec.md --plan my-project/plan \
     --approvals my-project/approvals.json   # exit 1 until gates pass
sdlc approve spec --by "Your Name" --spec my-project/spec.md --approvals my-project/approvals.json
sdlc approve architecture --by "Your Name" --spec my-project/spec.md --approvals my-project/approvals.json
sdlc approve security --by "Your Name" --spec my-project/spec.md --approvals my-project/approvals.json
sdlc approve release --by "Your Name" --spec my-project/spec.md --approvals my-project/approvals.json
sdlc provenance --agent "coding-agent" --model "<model>" --prompt-version v1 \
     --tools "editor,tests" --spec my-project/spec.md --approvals my-project/approvals.json
sdlc check my-project/spec.md --plan my-project/plan \
     --approvals my-project/approvals.json --tier standard --log-file events.jsonl
sdlc report --log-file events.jsonl   # pass rate, failing gates, agent cost
```

## Worked example

[`examples/supplier-onboarding/`](examples/supplier-onboarding/) contains a
complete synthetic project that went through the whole loop: a spec for a
supplier self-service onboarding portal, the generated plan artifacts, a
**working reference implementation** of all 6 requirements
(`app/portal.py` — account auth, price-list validation, auto-certification,
reviewer routing with error summaries, audit trail, notifications),
requirement-by-requirement tests, its own
[`policy.json`](examples/supplier-onboarding/policy.json), an agent
provenance record, and a
[gate report](examples/supplier-onboarding/gate-report.md) scoring **100/100** across all 9 gates
— 3 quantified success metrics and 18 security controls auto-triggered by
the spec's mention of passwords, file uploads, PII, and an LLM summary agent.

Run the sample product yourself:

```bash
python examples/supplier-onboarding/app/demo.py
# clean@supplier.example -> CERTIFIED
# messy@supplier.example -> NEEDS_REVIEW (6 errors, each with row + column)
```

## Quality gates

| Gate | What it enforces |
|---|---|
| Spec completeness | Problem, customer, goals, non-goals, requirements, metrics, risks all present |
| Requirement quality | No vague terms without a measurable bound; every requirement testable |
| Success metrics | Every metric quantified with a number and timeframe |
| Security coverage | Risk keywords in the spec pull in their controls; missing controls fail |
| Traceability | Every `REQ-xxx` appears in the test plan |
| Artifact freshness | Generated plan still matches the current spec (manifest hashes) |
| Semantic review | Requirement smells: missing actor/modal, passive voice, untestable verbs, compound requirements (advisory or blocking by tier) |
| Agent provenance | Which agent/model/prompt/tools produced the work, hash-bound and signed; mandatory at high/critical tiers |
| Human approvals | Spec / architecture / security / release approved by a named human, bound to the spec hash, unexpired, signed when a key is configured |

**Policy-as-code & risk tiers.** `sdlc check --tier low|standard|high|critical`
(built-in tiers, or `--policy policy.json` — see
[`templates/policy.json`](templates/policy.json)) controls required
approvals, maximum approval/waiver validity, whether agent provenance is
mandatory, and whether semantic review is advisory or blocking. A microsite
and a payments service should not face identical gates; critical tier allows
no waivers at all.

**Agent provenance.** `sdlc provenance --agent … --model … --prompt-version …
--tools … --cost-usd …` records which agent produced the work, bound to the
spec hash and signed under the same rules as approvals. Mandatory at high
and critical tiers.

**Semantic review.** Beyond structural gates, an advisory checker flags
requirement smells — missing actor/modal, passive voice, untestable verbs,
compound requirements, ambiguous pronouns. Its quality is measured against a
labeled eval set ([`evals/spec_quality.jsonl`](evals/spec_quality.jsonl),
`python evals/run_eval.py`); a rule that lowers F1 does not ship. The eval
set is small and hand-labeled — a regression guard, not a generalization claim.

Approvals and waivers are **hash-bound and expiring**: edit the spec after
approval and the approval stops counting. Set `SDLC_APPROVAL_KEY` (in
production, from your KMS/forge integration) and records are HMAC-signed —
unsigned or tampered records are refused. Requirement IDs are author-assigned
and stable: inserting a requirement never renumbers the others, and duplicate
IDs fail the completeness gate. A failing gate can be waived only with a
reasoned, expiring, hash-bound waiver (`sdlc waive`) that shows up loudly in
the report; human approvals themselves cannot be waived.

`sdlc check --json` emits machine-readable output for CI dashboards, and
[`.github/workflows/quality-gates.yml`](.github/workflows/quality-gates.yml)
shows the gates running on every push and pull request.

## Observability

Opt-in, local, structured. Pass `--log-file events.jsonl` (or set
`SDLC_LOG_FILE`) to `plan` / `check` / `approve` / `waive` / `provenance`
and each action appends one JSON event — timestamp, spec hash, tier,
outcome, failed gates, duration. No network calls, no phone-home telemetry;
the log is yours, ingestible by any pipeline or `jq`. Aggregate it with:

```bash
sdlc report --log-file events.jsonl
# Gate checks: 128 (pass rate 0.92, mean score 94.1, mean duration 31 ms)
# Approvals: 40 · Waivers: 3 · Agent cost: $112.40 · Most-failing gates: …
```

## Templates

- [`templates/prfaq.md`](templates/prfaq.md) — working-backwards PRFAQ, including where agents may act autonomously
- [`templates/adr.md`](templates/adr.md) — architecture decision record tied to requirement IDs
- [`templates/agent-task.md`](templates/agent-task.md) — brief for delegating one requirement to an agent, with approval and rollback boundaries
- [`templates/policy.json`](templates/policy.json) — risk-tier policy-as-code (low / standard / high / critical)
- GitHub issue and pull-request templates that carry requirement IDs and gate evidence

## Design principles

- **Deterministic gates, probabilistic generators.** Verification should be
  reproducible; generation can be creative.
- **The spec is the contract.** Issues, tests, and checklists are derived
  from it, so changing the spec visibly changes the plan.
- **Approval is a recorded act, not a vibe.** Named human, timestamp,
  spec-hash binding, expiry, optional signature.
- **Governance proportional to risk.** Policy tiers, not one-size-fits-all gates.
- **Observability without surveillance.** Local structured events; no
  phone-home telemetry.
- **Zero dependencies.** Python 3.10+ standard library only.

## Testing

62 tests, 95% line coverage, enforced in CI across Python 3.10–3.13:

```bash
python -m unittest discover -s tests -v
coverage run --source=src/agentic_sdlc -m unittest discover -s tests
coverage report --fail-under=95
```

Beyond the happy path, the suite covers failure modes: vague specs failing
gates, missing approvals blocking release, security checklists missing a
spec-triggered control, malformed/empty/non-UTF8 specs, approvals
invalidated by a spec edit, tampered signatures, expired waivers, artifact
drift, risk-tier policy enforcement, provenance requirements, semantic-eval
regression (F1 on the labeled set), and observability event/report
round-trips. CLI errors exit cleanly with an actionable message instead of
a traceback. CI also dogfoods the toolkit against the worked example and
runs the semantic eval on every push and PR.
Security testing runs in a separate workflow: CodeQL static analysis and a
`pip-audit` dependency audit on every push, PR, and weekly, with Dependabot
watching pip and GitHub Actions versions (see [SECURITY.md](SECURITY.md)).

## Roadmap

- [ ] Optional LLM-as-judge semantic gate, calibrated against the eval set
- [ ] Jira/Linear issue export alongside GitHub
- [ ] Portfolio dashboard across repos (built on the event log)
- [ ] Policy packs (SOC 2, HIPAA, PCI) as additional control libraries
- [ ] Forge-native approvals (GitHub/GitLab SSO identity instead of local records)

## Background

Built from two decades of shipping developer-productivity, quality-automation,
and AI platforms at enterprise scale — and from the conviction that agentic
SDLC adoption succeeds when the operating model, not just the model, is
designed. All examples use synthetic data.

## License

MIT — see [LICENSE](LICENSE).
