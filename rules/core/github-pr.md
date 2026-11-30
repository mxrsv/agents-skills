# GitHub pull requests

Tier: doc only. No CI on PRs (2026-11-30: owner decision); checks run locally and review is the built-in `/code-review`. Any workflow a repo still keeps (deploy, release) follows `rules/github-actions.md`.

## Branch and commit

- Work on `<type>/<slug>` branches cut from the default branch (`feat/`, `fix/`, `docs/`, `chore/`, `ci/`); one PR per branch, one concern per PR, so a revert takes one PR, not half of two.
- Commit messages and PR titles use Conventional Commits (`type(scope): summary`, imperative, under 72 chars); the squash commit inherits the PR title, so the title is what `git log` keeps.
- Each commit ends with the `Verified:` trailer from `workflow.md`.

## Opening a PR

- Push and open the PR only on the owner's yes (`CLAUDE.md`); open it as draft until the local checks in `workflow.md` and the review below are done, then mark it ready.
- PR body, in this order, nothing else: **What** (1–3 lines), **Why** (the problem or the owner decision), **Spec** (link to `docs/specs/...` when one exists), **Verified** (commands run with their result), **Screenshot** (UI changes, beside the mock), **Risk** (data, auth, migration, workflow changes; omit when none). Reviewers read the body before the diff; a missing Verified line means the reviewer has to re-run everything.
- Over ~500 changed lines (lockfiles and generated files excluded) → split, or say in **Why** why it cannot be split.
- Link issues with `Closes #<n>` only when the PR fully closes them; otherwise `Refs #<n>`, so merging does not close unfinished work.

## Checks and review

- Nothing on GitHub gates the PR, so the **Verified** line is the gate: run the repo's checks locally per `workflow.md` and paste their result; a failing check is fixed on the branch, never skipped or bypassed with `--no-verify`.
- Before asking to merge, run `/code-review <PR#>` on the pushed head (default level; `max`/`ultra` only when the owner asks) and again after any fix push; findings come back in chat, posted to the PR with `--comment` only on request (`rules/core/docs.md`).
- Fix each finding with a commit or answer it with a one-line reason; a finding judged wrong is said so, not dropped silently.

## Merge

- Merge only on the owner's yes (`CLAUDE.md`), with squash when the repo allows it, `--match-head-commit <sha>` and `--delete-branch` (skill `tidy-git` has the exact conditions); never force-push a branch with an open PR, since it detaches review comments from the code.
- A PR is not done at merge: acceptance and approvals per `workflow.md` § Resume and handoff.
