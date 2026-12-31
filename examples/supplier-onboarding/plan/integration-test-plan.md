# Integration test plan — Supplier Self-Service Onboarding Portal

Scope: contracts and failure modes at each component boundary
the spec implies. Real dependencies (or faithful fakes), no mocks
of the boundary under test.

| Test case | Boundary | Contract & failure mode |
|---|---|---|
| IT-001 | Core ↔ Identity & authentication | Happy-path contract (verifies); timeout, retry, and partial-failure behavior verified |
| IT-002 | Core ↔ File intake & validation | Happy-path contract (validates); timeout, retry, and partial-failure behavior verified |
| IT-003 | Core ↔ AI agent / LLM service | Happy-path contract (summarizes & recommends); timeout, retry, and partial-failure behavior verified |
| IT-004 | Core ↔ Human reviewer | Happy-path contract (approves exceptions); timeout, retry, and partial-failure behavior verified |
| IT-005 | Core ↔ Audit log | Happy-path contract (records decisions); timeout, retry, and partial-failure behavior verified |
| IT-006 | Core ↔ Notification service | Happy-path contract (notifies); timeout, retry, and partial-failure behavior verified |

## Standards

- [ ] Idempotency verified where retries are possible
- [ ] Error responses carry actionable detail, no internal leakage
- [ ] Test data is synthetic; no production or personal data
