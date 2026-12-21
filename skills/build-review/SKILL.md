---
name: build-review
description: Before the owner looks at a built feature, a fresh read-only agent tries to break it along real code paths (readiness, data safety, cancel, concurrency, dependencies saying no), for native, web or backend. Use when a feature changes or deletes user data, handles auth or money, runs external commands or parallel work, touches a system permission or changes how a task is reached; before a cut-over; or on "rà build", "phá thử", "nghiệm thu", "build review". Not for mocks (mock-review), diff bugs (code-reviewer agent) or the look.
argument-hint: "<feature or plan> [model] [effort]"
---

# Build review: can it be broken?

The builder already checks its own work (Verify in `rules/workflow.md`, data integrity in
`rules/frontend.md`). This covers what a builder does not see in its own code: one run of agent
`read-only-reviewer` with `effort: "xhigh"` passed at dispatch (the agent's own default is lower),
never the session that built; a model or effort the owner names wins.

Where the runtime has no agent `read-only-reviewer` (Codex and others load skills but not
`~/.claude/agents/`), start one fresh subagent at the highest reasoning setting on offer and paste
the Limits, Evidence and Report sections of `~/.claude/agents/read-only-reviewer.md` into its brief:
a sandboxed or remote subagent may not reach that file. If the caller cannot reach it either, the
brief says: change nothing, run nothing against real user data, cite `path:line`, and keep the three
classes below apart. Where no subagent can be started, a session that did not build the feature
reviews it itself under the same limits; the session that built asks for a fresh one.

Give it the spec with its acceptance criteria and the owner's decisions, the approach agreed in chat or plan mode with its
verification evidence, the diff range, the product and core paths, and how to run the repo's checks.
For existing code with no diff or agreed approach, give the code paths and say it is a review of the
current state.
Copy into the brief each row below that applies and the matching product bullet: the reviewer
follows the angles it is given and does not read this skill.

| Angle | Run when | Trace |
| ----- | -------- | ----- |
| Readiness | a spec or an agreed scope exists | Do the promised scope, the integration tasks, the verification evidence and the recorded approvals agree? What is unfinished? |
| Entry points | always | Each promised task, from a reachable control, route or endpoint to its outcome. Before a cut-over, the surface being removed too. |
| Safety | it changes data, spends money or runs something | A wrong target, a default or missing check that lets through what cannot be undone, stale consent, a partial failure, input it trusts. A "read-only" claim is checked against every write call found in the code, not a hand-written list. Where it deletes or moves files: a symlink or path that leaves the intended root, a file that changed between scan and delete, a trash fallback that deletes for good, a batch that stops halfway. |
| Lifecycle | long, repeated or parallel work | Cancel, retry, leaving and coming back, restart, two at once. |
| Platform | it depends on something outside the code | That thing refusing, changing or missing. |

Read each row in the product's own terms:

- **Native app:** a refused or revoked permission, sleep and wake, a relaunch mid-run, a second
  display.
- **Web:** who may call it, a double submit, a second tab, back and refresh, a slow or failed
  request, a small screen.
- **Backend:** authorisation per record, a retried or duplicated request, a half-applied write or
  migration, a missing secret, a quota, a third party that is down.

It reads code and runs the existing tests; it does not launch the app. So a finding is one of three
(evidence before conclusions): **confirmed** (trigger, `path:line`, wrong result), **hypothesis** (with the check that
settles it), or **cannot be checked here** (whatever only the running product shows).

What follows the report depends on who asked:

| Run as | Then |
| ------ | ---- |
| A gate inside a build the owner commanded | The builder fixes what is confirmed and in scope; a finding tagged "Owner decision: reconsider?" goes to the owner unfixed. Re-running the gate means the repo's checks plus one fresh reviewer briefed with the fix diff and the earlier findings only, not the whole feature again; up to the three rounds in `rules/workflow.md`. Then report hypotheses and what cannot be checked here first, and update the spec's `## Status` with the commit when a spec exists. |
| The owner asks for a review of existing code ("phá thử", "rà build") | Report only: confirmed first, then hypotheses and what cannot be checked here. Change nothing until the owner says which findings to fix. |
