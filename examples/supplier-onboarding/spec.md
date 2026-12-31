# Supplier Self-Service Onboarding Portal

_Synthetic example project. Any resemblance to a real system is illustrative only._

## Problem
New suppliers wait a median of 23 days to complete onboarding because document
exchange happens over email and validation is manual. 40% of submissions bounce
at least once for missing or malformed data.

## Customer
Operations managers at mid-size food-service suppliers who onboard 5–50 new
trading partners per quarter, and the internal onboarding team that reviews them.

## Goals
- Cut median onboarding time from 23 days to under 5 days
- Let suppliers self-certify clean submissions without manual review

## Non-Goals
- Replacing the existing billing system
- Onboarding suppliers outside North America in this release

## Requirements
- REQ-001: The portal shall let a supplier create an account with email and password authentication
- REQ-002: The portal shall validate an uploaded price-list file against the published schema and report every error with row and column within 10 seconds
- REQ-003: The portal shall auto-certify a submission that passes 100% of schema and business-rule checks
- REQ-004: The portal shall route a failed submission to a human reviewer with an agent-generated summary of the top 5 blocking errors
- REQ-005: The portal shall keep an audit trail of every agent decision and human approval for 7 years
- REQ-006: The portal shall notify the supplier by email within 5 minutes of a certification decision

## Success Metrics
- Median onboarding time drops to under 5 days within 90 days of launch
- At least 70% of submissions auto-certify with zero manual touches within 6 months
- Supplier satisfaction score reaches 4.5 out of 5 within 2 quarters

## Risks
- Suppliers upload files containing personal data (PII) beyond what onboarding needs
- The LLM summary agent misstates a blocking error and misleads a reviewer
- Schema changes break previously certified suppliers

## Open Questions
- Which identity provider owns supplier login? Owner: platform team, due before architecture gate
