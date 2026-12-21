---
name: second-opinion
description: Have a model from another vendor challenge a proposal before the owner decides, then show the owner only what changed and what still differs. Use on "hỏi ý Gemini", "hỏi Codex", "phản biện đề xuất này", "cho model khác soi", "second opinion". Manual, not run unasked. Not for code review (code-reviewer agent), a mock (mock-review) or a built feature (build-review).
argument-hint: "[what to challenge] [model or vendor]"
---

# Second opinion

TRIAL v1, 2026-12-21. When the first three real runs change no outcome between them, the skill has hit its delete point (section 5).

Models from one vendor share blind spots. The owner used to carry replies between two threads by hand and referee
them. Here the two models argue it out, and the owner sees only the result and what is still in dispute.

## 1. Brief the reviewer

The subject is one proposal or decision that waits for the owner. The reviewer knows only the brief, so it carries:

- The owner's ask or the locked intent, in the owner's words, and the proposal word for word.
- Paths to the files it rests on. The reviewer reads the files, never your summary of them.
- What you checked, marked as checked, and the owner's decisions that are in no file (freezes, exclusions, earlier picks).
- What to return: wrong facts, the weakest assumption, a missing option, what breaks in practice, its own pick.
  Numbered, with a word cap, each point ending `checked: <file:line>` or `opinion`.
- Read-only: it changes no file, messages no thread, starts no subagent and decides nothing for the owner.
- No secrets or private material, in the brief or in the files it points to.

## 2. Send it to another vendor

Call `orchestrator_capabilities`, then `delegate_task` with role `review`: a fresh reviewer for each proposal, never
one reused from an earlier proposal, on a model of a different family from the one you run on. Among those the owner's
named model wins. A provider that only resells your own family does not count. The owner names your own family, or the
runtime has no other-vendor model → say so and stop; never fall back to your own vendor. Follow the task's `next`.

## 3. Answer every point

- Open each `checked` claim yourself. Accept the point and change the proposal, or reject it with evidence.
- One rebuttal at most: send your rejections to the same reviewer (`t3_thread_send` on its thread, which starts a new
  task there), follow that task's `next`, then read the reply. Then stop, whatever is left.
- You are the defendant and the reporter. No point is dropped silently or softened in the retelling.

## 4. Report

- **Changed:** what the review made you change, one line each.
- **Still differs:** each remaining objection in the reviewer's own words, quoted, then your reason. A reversible
  technical one you decide, and say so in one line. The owner decides the rest: anything hard to undo or touching
  data, consent, security or a contract, and every product one (who it is for, what users get or lose, release, money,
  anything public). Put it as what the user would see either way, and recommend.
- **Not checked:** what neither of you verified.

End with the revised proposal and a link to the reviewer's thread. Then stop: the owner decides.

## 5. Trial log

After the report, append one entry to `~/scratch/second-opinion-trial.md` (create it when missing):
`YYYY-MM-DD · <repo> · <subject> · <reviewer model> · accepted <n>, rejected <n> · outcome changed: <what> | no`.
The outcome changed only when the review changed the pick, the scope, a fact told to the owner or a risk. A wording
fix is `no`. Correct an earlier entry when the owner later says otherwise. When the first three entries all say `no`,
tell the owner, right after the third and before any later run, that the skill has hit its delete point. Do not delete
it yourself.

## Done when

Every reviewer point is answered. What still differs is quoted. The log line is written.
