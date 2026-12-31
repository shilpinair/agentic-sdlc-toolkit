# Security policy

## Reporting a vulnerability
Please report vulnerabilities privately via GitHub's "Report a vulnerability"
(Security tab) rather than opening a public issue. You should receive an
acknowledgement within a few days.

## Scope
This toolkit is a local CLI with zero runtime dependencies; it makes no
network calls and stores no credentials. The most relevant risks are
therefore in generated artifacts being trusted without human review — which
is why the toolkit enforces recorded human approvals — and in example code
being copied into production without hardening. Examples use synthetic data
only and are not production systems.

## Automated checks
- CodeQL static analysis on every push, PR, and weekly
- `pip-audit` dependency vulnerability audit in CI
- Dependabot alerts and version updates for pip and GitHub Actions
- Secret scanning and push protection (enabled in repository settings)
