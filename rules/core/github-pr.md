# GitHub pull requests

No CI on PRs (2026-11-30: owner decision); checks run locally and review is the built-in `/code-review`. Workflows a repo still keeps (deploy, release) follow `rules/github-actions.md`.

- Exception: the public `mxrsv/tinysift` repo runs CI on every PR (`ci.yml`, required check `ci-gate`); public-repo Actions minutes are free, so the 2026-11-30 billing reason does not apply (owner, 2026-12-04).

- Work on `<type>/<slug>` branches cut from the default branch (`feat/`, `fix/`, `docs/`, `chore/`, `ci/`).
- Commit messages and PR titles use Conventional Commits (`type(scope): summary`, imperative, under 72 chars).
- Push a side branch without asking, private or public repo (2026-12-01: owner decision, public added the same day). Push to main, force-push, open a PR and merge run on the owner's command with no second ask, never unasked (2026-12-02; `rules/core/owner-intent.md`). Personal internal repos listed in `CLAUDE.md` (## Approvals) push to `main` with no ask (2026-12-03).
- "push" means `git push` of the current branch only; a PR needs "tạo PR" or "open PR". "merge hết PR xanh" merges every open PR whose local checks pass and that hits no stop in `rules/core/owner-intent.md`, listing them one line each.
- Never force-push a branch with an open PR, and never bypass a failing hook with `--no-verify`.
- Before merging into the default branch on the remote, fetch and compare the primary checkout's local default branch with the remote one. Local commits not on the remote → stop and tell the owner; never land work on top of a remote that is behind the owner's machine. Why: 2026-12-03 a Map landed on spacevibe-deck's remote `main` while the local `main` held 149 unpushed commits, so it was written against 9-day-old code and the next pull conflicted.
- After a merge, bring the primary checkout up to date when it sits on the default branch and the update is a fast-forward that touches no file with uncommitted changes (`git pull --ff-only`; `--autostash` only after a dry three-way merge of the overlapping files shows no conflict). Otherwise leave it and report "local checkout N commits behind". Why: agents read the local checkout, not the remote, so an unpulled merge has no effect.
