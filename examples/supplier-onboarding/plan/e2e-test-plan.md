# E2E functional test plan — Supplier Self-Service Onboarding Portal

Scope: complete user journeys through the real system, in a
production-like environment with synthetic data.

## Journey 1: happy path

1. [REQ-001] The portal shall let a supplier create an account with email and password authentication
2. [REQ-002] The portal shall validate an uploaded price-list file against the published schema and report every error with row and column within 10 seconds
3. [REQ-003] The portal shall auto-certify a submission that passes 100% of schema and business-rule checks
4. [REQ-004] The portal shall route a failed submission to a human reviewer with an agent-generated summary of the top 5 blocking errors
5. [REQ-005] The portal shall keep an audit trail of every agent decision and human approval for 7 years
6. [REQ-006] The portal shall notify the supplier by email within 5 minutes of a certification decision

## Journey 2: failure and recovery

1. Submit invalid input at the first data-entry step
2. Verify a clear, actionable error and no partial state saved
3. Correct the input and complete the journey successfully
4. Verify the audit trail / history shows both attempts

## Acceptance criteria (from spec goals)

- [ ] Cut median onboarding time from 23 days to under 5 days
- [ ] Let suppliers self-certify clean submissions without manual review

## Standards

- [ ] Runs against a deployed build, not mocks
- [ ] Flaky-test quarantine process defined; no silent retries
