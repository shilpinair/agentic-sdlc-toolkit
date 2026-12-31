# Architecture diagram — Supplier Self-Service Onboarding Portal

Generated from the spec as a draft for the architecture gate.
Components appear only when the spec mentions them; a human
architect owns the final design.

```mermaid
flowchart LR
    Customer["Customer"] --> API["Web / API layer"]
    API --> Core["Supplier Self-Service Onboarding Portal"]
    Core --> DB[("Data store")]
    Core -->|verifies| Auth["Identity & authentication"]
    Core -->|validates| Files["File intake & validation"]
    Core -->|summarizes & recommends| Agent["AI agent / LLM service"]
    Core -->|approves exceptions| Reviewer["Human reviewer"]
    Core -->|records decisions| Audit["Audit log"]
    Core -->|notifies| Notify["Notification service"]
```
