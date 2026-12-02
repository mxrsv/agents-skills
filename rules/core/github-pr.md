# GitHub pull requests

No CI on PRs (2026-11-30: owner decision); checks run locally and review is the built-in `/code-review`. Workflows a repo still keeps (deploy, release) follow `rules/github-actions.md`.

- Work on `<type>/<slug>` branches cut from the default branch (`feat/`, `fix/`, `docs/`, `chore/`, `ci/`).
- Commit messages and PR titles use Conventional Commits (`type(scope): summary`, imperative, under 72 chars).
- Push a side branch without asking, private or public repo (2026-12-01: owner decision, public added the same day). Push to main, force-push, open a PR and merge run on the owner's command with no second ask, never unasked (2026-12-02; `rules/core/owner-intent.md`).
- "push" means `git push` of the current branch only; a PR needs "tạo PR" or "open PR". "merge hết PR xanh" merges every open PR whose local checks pass and that hits no stop in `rules/core/owner-intent.md`, listing them one line each.
- Never force-push a branch with an open PR, and never bypass a failing hook with `--no-verify`.
