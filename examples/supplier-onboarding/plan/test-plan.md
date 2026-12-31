# Test plan — Supplier Self-Service Onboarding Portal

Master plan. Detailed plans by level:

- [Unit](unit-test-plan.md) — isolated units, mocked dependencies
- [Integration](integration-test-plan.md) — component boundaries & failure modes
- [E2E functional](e2e-test-plan.md) — complete user journeys
- [Non-functional](nonfunctional-test-plan.md) — performance, security, reliability, observability

| Test case | Requirement | Type | Expected result |
|---|---|---|---|
| TC-REQ-001 | REQ-001 | functional | The portal shall let a supplier create an account with email and password authentication |
| TC-REQ-001-NEG | REQ-001 | negative/edge | Invalid input for REQ-001 is rejected with a clear error |
| TC-REQ-002 | REQ-002 | functional | The portal shall validate an uploaded price-list file against the published schema and report every error with row and column within 10 seconds |
| TC-REQ-002-NEG | REQ-002 | negative/edge | Invalid input for REQ-002 is rejected with a clear error |
| TC-REQ-003 | REQ-003 | functional | The portal shall auto-certify a submission that passes 100% of schema and business-rule checks |
| TC-REQ-003-NEG | REQ-003 | negative/edge | Invalid input for REQ-003 is rejected with a clear error |
| TC-REQ-004 | REQ-004 | functional | The portal shall route a failed submission to a human reviewer with an agent-generated summary of the top 5 blocking errors |
| TC-REQ-004-NEG | REQ-004 | negative/edge | Invalid input for REQ-004 is rejected with a clear error |
| TC-REQ-005 | REQ-005 | functional | The portal shall keep an audit trail of every agent decision and human approval for 7 years |
| TC-REQ-005-NEG | REQ-005 | negative/edge | Invalid input for REQ-005 is rejected with a clear error |
| TC-REQ-006 | REQ-006 | functional | The portal shall notify the supplier by email within 5 minutes of a certification decision |
| TC-REQ-006-NEG | REQ-006 | negative/edge | Invalid input for REQ-006 is rejected with a clear error |

## Non-functional checks

- [ ] Performance: latency/throughput measured against spec metrics
- [ ] Security: checklist in `security-checklist.md` fully addressed
- [ ] Observability: logs, metrics, and alerts cover each requirement
- [ ] Rollback: previous version restorable within the stated window
