---
paths:
  - ".github/workflows/**"
  - ".github/actions/**"
---

# GitHub Actions

## Scope

Follow repository CI and release policy. No Claude-on-GitHub workflows by default. Add workflows only for necessary GitHub execution with owner authorization.

## Safety

- Set top-level `permissions: {}` and grant each job only the permissions it needs.
- Set timeout-minutes on every job. Document why any job needs over 15 minutes.
- Pin third-party actions to full commit SHAs with version comments.
- Set checkout persist-credentials to false unless the job needs credentials for an authorized push.
- Scope secrets to the steps that need them through environment variables. Never print secrets or trace sensitive commands.
- Treat event payloads, PR content and issue text as untrusted. Pass through environment variables and quote shell expansions.
- Never run untrusted code with privileged credentials. Avoid pull_request_target, workflow_run, issue_comment and issues triggers that execute code or spend secrets. Exceptions require explicit owner approval, a documented trust boundary and an OWNER association check.

## Verification

- Before committing workflow changes, require actionlint exit 0.
- Flag .github changes as Risk in the PR. Use github-actions-hardening on public repositories before merge.
- Declare GitHub-only checks in the PR. After merge verify the relevant workflow run against the full merge SHA. Report pending, failed or unavailable verification accurately.
