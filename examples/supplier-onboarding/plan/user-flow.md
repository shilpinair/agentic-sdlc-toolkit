# User flow — Supplier Self-Service Onboarding Portal

Generated from the spec: each step is a requirement, so the flow
stays traceable. Reorder or branch it during design review.

```mermaid
flowchart TD
    Start(["Start"])
    Start --> REQ001["REQ-001: The portal shall let a supplier create an account with…"]
    REQ001 --> REQ002["REQ-002: The portal shall validate an uploaded price-list file…"]
    REQ002 --> REQ003["REQ-003: The portal shall auto-certify a submission that passes…"]
    REQ003 --> REQ004["REQ-004: The portal shall route a failed submission to a human…"]
    REQ004 --> REQ005["REQ-005: The portal shall keep an audit trail of every agent de…"]
    REQ005 --> REQ006["REQ-006: The portal shall notify the supplier by email within 5…"]
    REQ006 --> Done{"Success: Median onboarding time drops to under 5 days within 90…"}
```
