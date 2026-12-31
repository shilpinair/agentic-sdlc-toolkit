# Unit test plan — Supplier Self-Service Onboarding Portal

Scope: smallest testable units, in isolation, with external
dependencies mocked. Fast enough to run on every commit.

| Test case | Requirement | Focus |
|---|---|---|
| UT-REQ-001 | REQ-001 | Happy path: The portal shall let a supplier create an account with email and password authentication |
| UT-REQ-001-EDGE | REQ-001 | Boundary/invalid input rejected cleanly |
| UT-REQ-002 | REQ-002 | Happy path: The portal shall validate an uploaded price-list file against the published schema and report every error with row and column within 10 seconds |
| UT-REQ-002-EDGE | REQ-002 | Boundary/invalid input rejected cleanly |
| UT-REQ-003 | REQ-003 | Happy path: The portal shall auto-certify a submission that passes 100% of schema and business-rule checks |
| UT-REQ-003-EDGE | REQ-003 | Boundary/invalid input rejected cleanly |
| UT-REQ-004 | REQ-004 | Happy path: The portal shall route a failed submission to a human reviewer with an agent-generated summary of the top 5 blocking errors |
| UT-REQ-004-EDGE | REQ-004 | Boundary/invalid input rejected cleanly |
| UT-REQ-005 | REQ-005 | Happy path: The portal shall keep an audit trail of every agent decision and human approval for 7 years |
| UT-REQ-005-EDGE | REQ-005 | Boundary/invalid input rejected cleanly |
| UT-REQ-006 | REQ-006 | Happy path: The portal shall notify the supplier by email within 5 minutes of a certification decision |
| UT-REQ-006-EDGE | REQ-006 | Boundary/invalid input rejected cleanly |

## Standards

- [ ] Coverage gate enforced in CI (fail under the agreed threshold)
- [ ] No network, filesystem, or clock dependence; deterministic
- [ ] Each test names the requirement it verifies
