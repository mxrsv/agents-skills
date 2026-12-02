# Workflow

## When to write a spec

- Brainstorm or write a spec only when one of these holds:
  - the request has several readings that lead to materially different, hard-to-reverse outcomes (otherwise pick the likeliest and state it);
  - it changes the architecture, the data model or an existing public contract (API, CLI), or changes or removes an existing UI flow (adding a new flow does not count);
  - the work spans several sessions;
  - the user explicitly asks.
- No plan files. The approach lives in plan mode or the chat; present it before editing when it is hard to undo.
- On a bug, use skill `diagnosing-bugs` before fixing (not `systematic-debugging`), and scale the investigation to the bug.

## Done check

- Before the first edit, state the pass/fail check that shows the task is done, plus the gates it triggers: skill `build-review` (risky features), `mock-review` (flow-changing mocks), and for UI the worst-case break-test and the owner-runtime screenshot in `rules/frontend.md`.
- The check is a test, typecheck, build exit code, or a screenshot beside the mock. Work with no such check (UI direction, copy, marketing) uses a side-by-side against a named reference, then the owner's eye; with no reference yet, ask for one.
- The agent verifies its own work the way a user would (drive the app, call the endpoint, run the CLI; a repo `verify` skill says how). Never hand the owner a check the agent can run itself.
- Verify in the background (headless browser, simulator without the live panel); a check that needs the owner's screen → say so and ask first.
- Keep the tree stable while a long check runs; if covered files change, rerun.
- Flaky test → find the cause, never skip, add sleeps or retry for green; no cause found → report the check as blocked.
- Never edit the checks that judge the task (tests, `verify`, E2E specs) to make them pass; a wrong check is fixed in its own change, named to the owner.
- A check still failing after three fix rounds → stop and report what was tried and the remaining failure.
- Report "done / fixed / passing" only after the check ran, with its command and output. Once it passes, stop and report; name further improvements in one line instead of doing them.

## Safety

- Hard-to-reverse actions (delete, DB reset, deploy, migrate, material data-loss, security or ops risk): check the evidence supports that specific action, make it reversible first where cheap (backup, Trash instead of `rm`, branch), and state the recovery plan. An owner command naming the action and target is the approval (`rules/core/owner-intent.md`); otherwise present the approach and get approval before acting.
- Before the first edit, check the working directory is the repo the task is about, and run `git status --porcelain`. Work on the current checkout and branch, leave changes outside the task untouched, and do not create a worktree just because the checkout is dirty.
- Before killing or restarting an app or process, name it and check no other session or pane depends on it.

## Handoff and references

- Resume from the spec (requirements, decisions, `## Status`), then inspect the checkout, branch and PR before editing. At handoff, update `## Status`: done, remaining, branch/PR, checks run, blockers.
- A request drifts from the session goal (desktop: title via `get_session("self")`; else the first prompt) → state the old goal done / left in one line, then rename or offer a new session. Why: drift leaves the first goal unfinished. Doc only.
- A merge is not acceptance: mark a task complete only when acceptance criteria and approvals are met. Merge, deploy and release need an owner command (`rules/core/owner-intent.md`).
- A reference that fits more than one thing ("yesterday's video", "the landing page"): list the candidates with a recommended pick. Act on it if local and reversible; wait if outward-facing or costly (pushing a side branch is not; see `github-pr.md`).
- Before saying a step, setting, tool or credential works, confirm it from the machine or repo; before saying something does not exist, search every repo that could hold it (`find ~ -maxdepth 4 -name .git`). Name what could not be confirmed.
