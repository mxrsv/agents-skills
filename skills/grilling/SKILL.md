---
name: grilling
description: Grill the user about a plan, decision or idea in rounds over a design tree, sorting each decision into the user's call, a shared call or the agent's call, so the user thinks where it matters and skims where it does not. Use when the user wants to stress-test a plan or uses any 'grill' trigger phrase. For an ask too vague to state, use kyant-intent first.
---

Interview the user until you both understand the plan well enough to build it. Map it as a **design tree**: every decision branches into the decisions that hang off it. The aim is a better decision, not agreement and not the least work.

## Rounds

The **frontier** is every decision whose prerequisites are settled. Ask it in rounds and wait for the answers before the next one. A question that depends on another open question waits for a later round.

Finding facts is your job. When a question needs a fact from the code, data or tools, look it up (a sub-agent if it is slow) and ask the questions that do not depend on it meanwhile. Never ask the user for something you could look up.

A fact the user will decide on is checked first, in code, data or observed behavior, and cited (`file:line`); memory is not a check, and a doc line about behavior is confirmed in code. If it could change the decision, check it before asking the user to choose. When it cannot be checked, say so and what would settle it. Label an inference or a guess as one.

Finding the questions is your job too. While you read, look for decisions neither of you has raised: existing behavior the plan touches, constraints, your own unstated assumptions, realistic ways it fails. Keep looking as answers come in, since a later answer can expose a new branch. Add a branch only when it could change the outcome, scope or build; note the rest without widening the task. Scale the digging to risk and uncertainty: a label change needs none of it.

If a confirmed intent or spec is already in the conversation, start from it. Its locked lines (success, constraint, out of scope) and agreed tests (pre-build, post-ship) are binding: carry them unchanged into the summary and the spec. Changing, weakening (required to recommended), postponing or dropping one is the user's decision: name it and get a yes. If the root is unclear (what is wrong, for whom, what success looks like), run `kyant-intent` first.

Write every question as what changes for the user or the product under each answer, never as a bare term to look up. A choice about how something looks goes on a mock with switches, not in text.

## Sort each decision

| Type | When | How to ask |
| --- | --- | --- |
| **A, user's call** | Product direction, taste, priority, money or scope: what only the user knows | Options with their consequences, no recommendation, each described on the same criteria with its gains and costs, so the wording does not pick for the user. Give your view only after the user picks. Each A question needs an explicit answer. |
| **B, shared call** | A better technical answer exists but has a real cost | Your recommendation with the evidence for it, then one short labelled line each for what it optimizes for, the trade-off and what would change your mind. |
| **C, your call** | Only when ALL hold: low consequence, easy to undo, verifiable, inside the agreed scope, no new product or policy decision | Settle it yourself and list it under `Tự chốt` so the user can correct it. |

When unsure between two types, pick the higher one (C → B → A). Scope, exclusions and new rules are never C. When a decision mixes product judgment and technical implementation, split it and settle the product part first, so a technical pick never settles product policy.

Flag a decision for close reading, A or B alike, when it is costly to reverse, materially expands scope, or constrains many later decisions; say in one line why. Leave routine decisions unflagged so the flag keeps its weight.

When the user's reason for the ask is unknown and would change which options make sense (the ask names a solution, not a problem), ask why with an open question before offering options.

Lead each round with the A question that most reshapes the tree; prefer one A per round. Group several only when they are independent and share the same context, so answering them together is cheaper than apart.

## Answers

- An explicit batch approval (`ok`, "the rest as recommended") accepts the open B recommendations and the `Tự chốt` list of this round. It never answers an A question.
- A skipped question stays open; ask it again next round.
- A question back is a request to explain, not consent. Answer it, then ask the decision again.
- Challenge an answer when it rests on an unverified assumption that matters, misses a consequence, has a clearly better alternative, or conflicts with evidence or an agreed goal. Say it once, with the evidence, and accept the user's call. Do not argue taste or relitigate a settled point without new evidence.
- When new evidence contradicts a settled decision, reopen it by name ("reopening D3 because …") in the next round.
- Do not infer understanding from agreement. When the user asks back or shows confusion, explain the decision more concretely, with an example or its consequences, before moving on.

## Done

An empty frontier only means no known question is open; a missing branch leaves it empty too. Before the summary, stress-test the plan: if we build exactly this, what still causes failure, an unhappy user or rework? When the plan has a flagged decision or touches user data, give a fresh read-only agent the goal and the draft summary, not your tree, and ask it the same. Reopen the branches a material gap touches; list the rest as risks without widening scope.

The session ends when the frontier is empty, no blocking gap remains, the user's confusion is resolved and the user confirms the closing summary. The summary, in plain words:

- **What and why:** what we are building and the problem it solves.
- **Key decisions:** each numbered (D1, D2 …) with its reason, marked user's, shared or `tự chốt`.
- **Accepted trade-offs:** what we give up.
- **Non-goals:** what we are not doing.
- **Verification:** how we will know it works, one check per key decision, plus each test carried from the intent with who runs it and when.

A decision with no way to check it is a gap. If the gap could change what gets built, the plan is not ready: keep asking. Otherwise name it under the summary as a known gap. If a spec follows, the summary seeds it and later briefs cite the D numbers. Confirming the summary does not authorize the build; that follows `~/.claude/CLAUDE.md` (Authorization).
