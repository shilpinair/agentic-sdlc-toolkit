# Contributing

This project practices what it preaches: agents generate, gates verify,
humans approve.

## Workflow

1. **Start from an issue.** Use the "Spec requirement" issue template so the
   work traces to a requirement ID (`REQ-xxx`) in a spec.
2. **Open a pull request** using the PR template: link the requirement,
   attach gate evidence, and disclose what an AI agent generated versus what
   a human verified.
3. **CI must be green.** The `Quality gates` workflow installs the package,
   runs the unit tests, and dogfoods the toolkit against the example project
   on every push and pull request.
4. **Human review.** The code owner reviews every PR. Agent-generated code
   gets the same scrutiny as human-written code — arguably more: check the
   tests actually assert the requirement, not just the implementation.
5. **Merge** only after CI passes, review comments are resolved, and the
   owner approves. Squash-merge keeps history readable.

## Review checklist (for reviewers)

- [ ] PR links a requirement ID and the change matches its intent
- [ ] New behavior has tests, including a negative/edge case
- [ ] Gate report attached or CI `Quality gates` job green
- [ ] Security checklist items addressed, or a human-approved exception noted
- [ ] Agent involvement disclosed honestly in the PR description
- [ ] No secrets, personal data, or proprietary material in code, tests, or examples

## Running tests locally

```bash
python -m unittest discover -s tests -v
```
