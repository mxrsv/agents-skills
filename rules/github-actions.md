---
paths:
  - ".github/workflows/**"
  - ".github/actions/**"
---

# GitHub Actions workflows

Tier: lint for syntax and expressions (`actionlint` exit 0 before commit); the rest is doc only, deeper audit with skill `github-actions-hardening`.

## Scope

- No PR CI and no Claude-on-GitHub workflows (2026-11-30: owner decision; review is the built-in `/code-review`, see `rules/core/github-pr.md`). Add a workflow only for work that must run on GitHub, such as a deploy hook or a release, and only on the owner's yes.

## Every workflow

- Top-level `permissions: {}`, then grant each job only what it uses; the default token is read/write on most repos, so an omitted block hands every step write access.
- Every job sets `timeout-minutes` (≤ 15 unless it needs more, with the reason in a comment); a hung job otherwise burns 6 hours of minutes.
- Pin third-party actions to a full commit SHA with the version as a comment (`@<sha> # v4.2.1`); a tag can be moved to malicious code after review.
- `actions/checkout` sets `persist-credentials: false` unless a later step in that job pushes.
- Secrets reach steps through `env:`, never inline in `run:`, so they are masked and not echoed by `set -x`.

## Untrusted input

- Never interpolate PR, issue or comment text (`title`, `body`, `head_ref`, `comment.body`) into `run:`; pass it through `env:` and quote `"$VAR"`, since `${{ }}` is pasted into the shell before it runs.
- No `pull_request_target`, `workflow_run`, `issue_comment` or `issues` triggers that run code or spend secrets; on a public repo a stranger can fire them. Exception only with the owner's yes, recorded in a comment, gated on `author_association == 'OWNER'`.

## Changing workflows

- A change under `.github/` is flagged as **Risk** in the PR body and, on a public repo, gets a `github-actions-hardening` pass before merge.
- A workflow that only runs on GitHub is verified after merge with `gh run list --workflow <file>` on the full merge SHA, and the PR says so.
