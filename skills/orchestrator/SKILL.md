---
name: orchestrator
description: Tell the owner the next action in a product repo — draft a release Objective's exit criteria, walk the priority ladder over the repo, Linear, open threads and PRs, and end with three short Vietnamese blocks (✅ done · 🔴 next · ⏸ paused). Use when the owner asks "làm gì tiếp", "việc tiếp theo", "what's next", "/orchestrator", "0.17 gồm gì" (any version) or for release readiness. Manual in v1, not run unasked. Not for shaping a feature (kyant-intent, grilling). Never dispatches agents, merges or ships.
---

# orchestrator — the owner always knows the next action

TRIAL v1, 2026-12-20 → TinySift 0.17 release or 2027-01-17, whichever comes first. The owner rejects a 🔴 proposal 3 times → stop and review this skill with the owner. A skipped block is not a rejection.

## Levels

- **Objective**: what a release does for users. The owner's call. If none, build it from small questions:
  1. Settle what can be verified yourself (regressions, overdue release, open issues, PRODUCT.md); don't ask the owner about it.
  2. Ask 3–4 small questions, each answerable in a few words, only on judgement and decisions (who the release serves, what to show users, a date). Add a recommendation only when evidence supports it; for what only the owner knows (user requests, plans, constraints), ask plainly.
  3. Combine the answers into one sentence; the owner confirms or edits it.

  Challenge the owner's Objective with evidence when it conflicts with PRODUCT.md or real data; never change it yourself.
- **Task**: project priority, from the ladder (§3).
- **Step**: inside a task, from the spec's build order and `Next:` line; whether a step is taken or done comes from Linear. If missing, infer from spec and git and say so.

## 1. Check context (read-only, just do it)

Before proposing, re-verify every fact the proposal rests on: PR merged? Feature switch on in the release build? Old decision still matches PRODUCT.md? Read open threads (`t3_thread_list`) and open PRs, not only the repo. Scan at task end or when asked; mid-task read only `Next:`.

- Repo with a Linear project (listed in `~/.claude/linear-projects.json`): run `~/.claude/scripts/task-claim check` and `linear issue query --team MXR --project "<name>"` before proposing. The spec gives order and decisions, Linear gives holder and progress. Report every mismatch and UNKNOWN that touches the proposal; never read UNKNOWN as free.
- Another issue, thread or PR already owns the task → report its status with its link; don't propose redoing it.
- Two sessions on one scope with different conclusions → rung 2.

Don't: say a feature reaches users because its PR merged; check that its switch is on in the release build.

## 2. Exit criteria for an Objective

Draft from two directions:

| Direction | Sources | Finds |
| --- | --- | --- |
| Current product | last release tag vs default branch, spec Status, switches | regressions, half-built work on the default branch, user-visible changes |
| User journey | PRODUCT.md (Users, Purpose) + the Objective; walk each journey step through code paths | steps the user cannot complete that nobody raised |

Sort into **Blocker** (no release without it) · **Target** (deferrable with a stated reason) · **Deferred**. An issue still in Verify whose code ships in this release is a Blocker: the owner has not tried it yet.

- Report every regression and every half-built item. No cap.
- New-need gaps: at most 3, ranked by how much they block the Objective. Each cites where in the journey the user gets stuck (code path or screen). No evidence → rung 7. Name the gap and why; don't design the fix. An approved gap goes through kyant-intent and grilling.
- Gap discovery happens once, while drafting. After the owner approves, scope freezes: new findings go to Deferred unless rung 1.
- Store the Objective, exit criteria and freeze date in the repo's release spec, `docs/specs/YYYY-MM-DD-release-<version>.md`. Every session, in any worktree, reads the approved copy on the default branch; don't re-derive it.

Don't: count `feat` commits as user-visible features.

## 3. Priority ladder

Walk top-down and propose the highest:

1. Broken for users: data loss, crash, security, regression in a released version.
2. Owner decision blocking agents or PRs.
3. Nearly done: open PR, built and awaiting merge or acceptance. Finish before starting.
4. Blockers of the current Objective.
5. Targets of the Objective.
6. Debt slowing this Objective.
7. New ideas → Deferred, not done.

Tie-break: unblocks more work, then smaller.

Release overdue = the Releases criteria in `~/.claude/CLAUDE.md` are met. Then a readiness check comes right after rungs 1 and 2, never above them. It is a check, not "release now". Record its result (date, checked commit, Blockers found) in the release spec. Re-run it only when a commit after the checked one changes what ships (code, assets, release config); commits that only touch specs or readiness notes don't count. Otherwise propose the top open Blocker it found; with none left, keep walking the ladder.

## 4. Output (chat, Vietnamese)

- ✅ Vừa xong: one line of numbers.
- 🔴 Tiếp theo: one action, with its issue ID when it has one + one-line why.
- ⏸ Đang dừng: paused work and where it resumes.

Details live in the spec; explain only when asked. Propose one action; don't hand over a list to sort.

## 5. Approvals by impact

| Action | Who |
| --- | --- |
| Read-only checks | Agent just does it |
| Objective, priority change, exit criteria, adding a gap to scope | Owner |
| Edit outside locked scope | Ask first |
| Publish a release | Explicit authorization (preparing ≠ publishing) |

One ask per scope; never bundle.

## 6. Trial log

Before proposing, read `~/scratch/orchestrator-trial.md`:

- Fill the reaction of earlier lines the owner answered in this session: ✓ accepted, ✗ rejected (the owner said the proposal was wrong), – skipped.
- 3 ✗ lines → don't propose; tell the owner the trial hit its review point.
- 10 lines with a reaction → tell the owner to grade them for v2.

After each 🔴, append one line:

`YYYY-MM-DD · <repo> · <proposal> · <rung + one-line reason> · <owner reaction if known>`

Pass: the owner rates 8 of 10 proposals right → consider v2 (dispatch). The owner grades; checks can't.

## Done when

The three blocks are shown; every fact behind 🔴 was re-checked this session; exit criteria list every regression found; the log line is written.
