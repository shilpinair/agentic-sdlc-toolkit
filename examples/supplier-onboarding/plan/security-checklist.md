# Security checklist — Supplier Self-Service Onboarding Portal

Controls below are triggered by risk keywords found in the spec.
Check each item or record a written exception with a human approver.

## Baseline

- [ ] Threat model reviewed (architecture gate)
- [ ] Dependencies scanned for known vulnerabilities in CI
- [ ] Secrets in a vault; none in code, logs, or prompts

## Spec-triggered controls

- [ ] Human approval gate before irreversible agent actions  _(trigger: “agent”)_
- [ ] Audit trail of agent decisions and tool calls  _(trigger: “agent”)_
- [ ] Session timeout and secure cookie flags  _(trigger: “authentication”)_
- [ ] Audit-log authentication events  _(trigger: “authentication”)_
- [ ] Prompt-injection threat model  _(trigger: “llm”)_
- [ ] Output validation before acting on model responses  _(trigger: “llm”)_
- [ ] Eval set with regression gate in CI  _(trigger: “llm”)_
- [ ] Rate-limit and lock out repeated auth failures  _(trigger: “login”)_
- [ ] Hash credentials with a modern KDF (argon2/bcrypt)  _(trigger: “password”)_
- [ ] Data-minimization review: collect only required fields  _(trigger: “personal data”)_
- [ ] Retention and deletion policy documented  _(trigger: “personal data”)_
- [ ] Encryption at rest and in transit  _(trigger: “pii”)_
- [ ] File-type allowlist and size limits  _(trigger: “upload”)_
- [ ] Malware scanning of uploaded files  _(trigger: “upload”)_
