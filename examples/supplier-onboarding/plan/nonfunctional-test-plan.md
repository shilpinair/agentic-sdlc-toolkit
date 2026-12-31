# Non-functional test plan — Supplier Self-Service Onboarding Portal

Scope: performance, security, reliability, observability, and
operability. Targets come from the spec where stated; anything
marked TBD needs a human decision before the release gate.

## Performance & scalability

- [ ] Verify: Median onboarding time drops to under 5 days within 90 days of launch
- [ ] Verify: At least 70% of submissions auto-certify with zero manual touches within 6 months
- [ ] Verify: Supplier satisfaction score reaches 4.5 out of 5 within 2 quarters
- [ ] Load test at expected peak + 2x headroom; report p50/p95/p99
- [ ] Soak test for memory/resource leaks over a sustained window

## Security

- [ ] All 18 spec-triggered controls in `security-checklist.md` verified by test, not just review
- [ ] Dependency vulnerability scan clean in CI
- [ ] AuthN/AuthZ negative tests on every protected operation

## Reliability & recovery

- [ ] Rollback to previous version tested within the stated window
- [ ] Dependency-outage behavior verified (graceful degradation)
- [ ] Backup restore drilled, not just configured

## Observability & operability

- [ ] Logs, metrics, and traces cover each requirement's outcome
- [ ] Alerts fire on error-budget burn, tested with a synthetic fault
- [ ] Runbook exercised by someone other than its author

## Accessibility & usability

- [ ] Keyboard-only completion of the primary journey
- [ ] Screen-reader pass on primary screens; contrast checked
