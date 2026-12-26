---
name: ux-state-review
description: Follow one user action through time (before, running, just finished, result closed, reopened later, partial, failed) on every place that shows it, and find where the screen makes a person believe something untrue or miss what happened. Use on "rà sau khi xong", "rà sau khi bấm", "ux state review". Manual - for a plain "why does it show this?", answer, then offer this in one line. Not for hover, focus, clipping or contrast (detail-review), breaking the code path (build-review), looks (polish-pass) or mocks (mock-review).
argument-hint: "<action, e.g. checkout> [screenshots | running URL]"
---

# UX state review: what does the screen say now?

TRIAL v1, 2026-12-26. If three real runs give no finding the owner acts on, propose folding this into `detail-review`.

One action per run. Read-only: report, then stop. A finding names something a person would wrongly believe, wrongly do
or miss; anything else is taste, so leave it out. **When the request also asks why a screen looks like this,** answer that
first, in two or three sentences from code or data, then review only the pictured states and their neighbours.

## 1. Draw the timeline

Read the repo's `AGENTS.md`, `DESIGN.md` and the active spec for capture limits and owner decisions. In code, find what
drives each state and **every place that shows the action's result**: tile, sheet, page, menu bar, notification, email.
Make one table, states down, places across:

| State | Include |
| --- | --- |
| Before · Running · Just finished | always |
| **Result closed** (the person dismissed it and is back where they started) | always |
| Reopened later (new session, next day) | always |
| Nothing left · Partly done · Stopped · Failed | when the code can reach it |

Beside each state write the **truth**: what really happened, with amounts, from code, data or the owner. Each cell holds
its evidence (section 2), `nothing shown`, `no evidence`, or `out of scope` when the owner asked about particular
pictures. Before calling something missing, check the states before and after: it may have been said one screen earlier.

## 2. Evidence

Label every cell with the best kind available: `real` (the running app or a real screenshot), `render` (fixture data:
say which commit, and check that it passes the same inputs as the app), `code` (words and numbers only: it cannot
support a finding about what stands out). Captures go to `~/scratch/ux-state-review/<repo>-<YYYY-MM-DD>/`.

- The repo's limits win. Where launching or rendering is forbidden, do not ask to. Look for pictures the owner gave, CI
  render artifacts and saved captures. Web: headless and read-only, only against a URL that is already running. For a
  state only a submit reaches, use existing stories, fixtures, test snapshots or email templates first. Submit test data
  to a local app only when the owner says so for this run.
- **Never run an action that deletes, sends, pays or publishes just to reach a state, and never ask the owner to.** Finish
  with the evidence you have. Under `Not verified`, name at most three pictures worth taking the next time the action
  really happens.

## 3. Cold read

Knowing the code hides what is confusing. Give one fresh general subagent (not `read-only-reviewer`, whose job is to open
code) the pictures in order, copied to neutral names (`1.png`, `2.png`), who the user is and which button they pressed.
Tell it to open those files and nothing else, and to judge each picture before opening the next. Leave out the truth, the
code, your suspicions and the owner's complaint; say so in the report when a picture carries the owner's marks. Per
picture it answers: What just happened? What does each large number count? What is left, and why? What would you press
next? A wrong or unsure answer is a lead, not proof. No subagent or no picture: skip this and say so.

## 4. Five questions, for each state

1. **Outcome:** can the person tell that it finished, what it achieved, and what cannot be undone?
2. **Lead:** is the largest thing what they need now? Are its word, colour and time still true, or from the state before?
3. **Same story:** do all places agree on the number, its name and what it counts?
4. **What is left:** what, why it was left (not chosen, in use, failed), and whether anything needs doing. Include amounts
   shown outside the total. "Nothing needed" is an answer.
5. **Lasting:** does the outcome go before the person has seen it or still needs it? Going away after that is normal, not
   a finding.

## 5. Findings

At most five, one per cause however many places show it, ranked by harm, then by how often people reach the state:
**Misleads** (they believe something untrue), **Hides** (the truth is absent or buried where they look), **Unclear**
(they must work it out, but would get it right).

> **[Rank] State · place:** a person reads `<exact words>` and thinks <belief>. In fact <truth>. Evidence: <picture +
> its label, or `file:line`>. Smallest fix: <words or emphasis before a new element>. Decision: <id, or none found>.

Example (made up, a shop after payment):

> **[Misleads] Result closed · cart icon:** a person reads `3 items · Check out` and thinks the payment failed. In fact
> the order was paid and the cart shows items saved for later. Evidence: `1.png` (`real`). Smallest fix: `3 saved for
> later`. Decision: none found.

An owner decision is not a defect. Report it once, tagged `Owner decision: reconsider?`, only when the owner, a user or
the cold read misread a `real` picture. A choice the spec calls the agent's own is not an owner decision. A visual fault
or code bug gets one line under `Elsewhere`, naming the skill for it.

## 6. Report and stop

Lead with one sentence: what a person believes right after the action, against what is true. Then the timeline table,
the findings, what already works and must stay (one line), and `Not verified`: every `no evidence` cell and what `code`
cannot show. "No finding" is valid. The owner picks; a change of layout or flow then follows `rules/frontend.md`.

**Done when:** every cell is filled, every finding has all its fields, and nothing in the repo changed.
