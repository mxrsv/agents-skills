# Workflow

## Staying on the goal

- Goal = session title, else the first prompt. A request off that goal while the goal still has agent work left → say in one line what is done / left, propose a new session (a short title plus a ready-to-paste first prompt carrying the context it needs) and wait. When the goal is done or only waits on the owner, take the new request here after one line naming what the goal still waits on. Never work on side fixes or ideas unasked, just name them. Why: drift leaves the first goal unfinished; a goal that only waits on the owner cannot be left unfinished (owner, 2026-12-03).
- Fix, refactor, rule: replace, don't stack; delete the old path/line. Compat only for a named contract (public API, CLI, config, data, live prod); unsure → ask.

## When to write a spec

- Write a spec only when one of these holds:
  - the request has several readings that lead to materially different, hard-to-reverse outcomes (otherwise pick the likeliest and state it);
  - it changes the architecture, the data model or an existing public contract (API, CLI), or changes or removes an existing UI flow (adding a new flow does not count);
  - the work spans several sessions;
  - the user explicitly asks.
- No plan files. The approach lives in plan mode or the chat; present it before editing when it is hard to undo.
- No mandatory interview before a spec: these thresholds and Clarify before building decide, and they override any skill or plugin that forces brainstorming or plan mode on its own.
- On a bug, use skill `diagnosing-bugs` before fixing (not `systematic-debugging`), scale the investigation to the bug, then add a regression test when one fits.

## Clarify before building

The one pre-build step; it replaces the old intent, interview, grill and brainstorm skills (owner decision 2026-12-03). Why: the owner's time is the scarce resource, and owner and agent must understand each other before code exists.

- Look facts up first: read the repo, specs and settled decisions, with a sub-agent when large. Never ask the owner what code or docs answer.
- Clear task: say in one line the outcome and the pass/fail check, then act within the owner's command.
- Ask only while a choice that changes the result stays open and only the owner can settle it (scope, an exclusion, taste, priority, money, a hard-to-undo option). Hitting the spec threshold alone is not a reason to ask. A cheap, reversible choice is settled by the agent and listed under `Tự chốt`; scope, an exclusion or a new rule never is.
- One round by default, two at most: up to 3 independent questions in one `AskUserQuestion` call (no dialog: one numbered batch where `ok` takes every ➡️). Recommendation first; each option says what changes for the user or the product in plain words, with any term explained inline. A question that depends on another open one waits for the next round.
- Beside the questions, restate in 3–4 plain lines: outcome, for whom, done = which check, what is not done. A root that is itself a guess is asked alone first; correcting it voids the answers that depended on it.
- The owner asks "là sao", leaves a question blank or writes an unclear Other → explain more simply; nothing downstream of it proceeds. A buzzword answer ("scalable", "clean") → ask "if you didn't have to justify it, what would you want?".
- Still blocked after two rounds → name the blocker and stop. Unattended run → record the blocker and stop only the dependent part.
- A new idea rather than a task → first challenge the assumption that decides its value for the user: where it is ordinary, who already does it, one stronger direction, research when it helps; ask one question first if missing context would change the verdict. Then clarify as above.
- "phỏng vấn tôi" / "interview me" → rounds of multiple-choice questions until a spec can be written, with no round cap; "grill" on an existing decision → stress-test it the same way. Only on the owner's request.
- How something looks or where it sits is decided on a mock with switches (`rules/frontend.md`), not in text.
- Confirmed answers go into the spec's `## Decisions` as one clear English line each, the agent's restatement of the intent, not a quote (`rules/core/communication.md`); `Tự chốt` into `## Inferred, not decided`; small work keeps them in chat. No separate ledger file.
- Confirming the intent is not a go: build only when the owner's command already covers it (`rules/core/owner-intent.md`); otherwise stop after the restate or the spec.

## Done check

- Before the first edit, state the pass/fail check that shows the task is done, plus the gates it triggers: skill `build-review` (risky features), `mock-review` (flow-changing mocks), and for UI the worst-case break-test and the owner-runtime screenshot in `rules/frontend.md`.
- The check is a test, typecheck, build exit code, or a screenshot beside the mock. Work with no such check (UI direction, copy, marketing) uses a side-by-side against a named reference, then the owner's eye; with no reference yet, ask for one.
- Docs follow code in the same commit: deleting, moving or renaming a file, or changing behavior, CLI output, data keys or release steps, updates the living docs that describe it (`rules/core/docs.md`). Fix the sentence, not just the link. Before committing such a change, run `bash ~/.claude/scripts/docs-anchors.sh <repo>` and fix any dead link it adds. Before a release, run skill `docs-drift` (read-only) and fix what it finds. Why: code-only commits left docs wrong for weeks.
- The agent verifies its own work the way a user would (drive the app, call the endpoint, run the CLI; a repo `verify` skill says how). Never hand the owner a check the agent can run itself.
- Verify in the background (headless browser, simulator without the live panel); a check that needs the owner's screen → say so and ask first.
- Keep the tree stable while a long check runs; if covered files change, rerun.
- Flaky test → find the cause, never skip, add sleeps or retry for green; no cause found → report the check as blocked.
- Never edit the checks that judge the task (tests, `verify`, E2E specs) to make them pass; a wrong check is fixed in its own change, named to the owner.
- A check still failing after three fix rounds → stop and report what was tried and the remaining failure.
- Report "done / fixed / passing" only after the check ran, with its command and output. Once it passes, stop and report; name further improvements in one line instead of doing them.

## Safety

- Hard-to-reverse actions (delete, DB reset, migrate, material data-loss, security or ops risk): check the evidence supports that specific action, make it reversible first where cheap (backup, Trash instead of `rm`, branch), and state the recovery plan. An owner command naming the action and target is the approval (`rules/core/owner-intent.md`); otherwise present the approach and get approval before acting. Deploying a commanded task whose check passed needs no ask (continuous shipping, `rules/core/owner-intent.md`); a deploy that also deletes data, resets a DB or migrates is gated by that part.
- Before the first edit, check the working directory is the repo the task is about, and run `git status --porcelain`. Work on the current checkout and branch, leave changes outside the task untouched, and do not create a worktree just because the checkout is dirty.
- Before killing or restarting an app or process, name it and check no other session or pane depends on it.

## Handoff and references

- Resume from the spec (requirements, decisions, `## Status`), then inspect the checkout, branch and PR before editing. At handoff, update `## Status`: done, remaining, branch/PR, checks run, blockers.
- A merge is not acceptance: mark a task complete only when acceptance criteria and approvals are met. Merge and deploy run with no ask once the commanded task's check passes; releases are batched and run on the owner's go after the agent suggests one (`rules/core/owner-intent.md`).
- A reference that fits more than one thing ("yesterday's video", "the landing page"): list the candidates with a recommended pick. Act on it if local and reversible; wait if outward-facing or costly (pushing a side branch is not; see `github-pr.md`).
- Before saying a step, setting, tool or credential works, confirm it from the machine or repo; before saying something does not exist, search every repo that could hold it (`find ~ -maxdepth 4 -name .git`). Name what could not be confirmed.
