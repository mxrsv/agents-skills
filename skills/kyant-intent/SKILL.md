---
name: kyant-intent
description: Before a spec or code for a new feature or an unclear ask — the owner states the problem in their own words, the agent locks the intent, then explores beyond the ask (unproven assumption, smaller way, different way, unasked need, fit with existing features) and presents at most three proposals, each with its evidence, its assumption and the cheapest test before the build. Use on a new feature, a change however small to a default, a safety step, what gets removed or what a plan includes, an ask missing who/why/success/constraint, or "/kyant-intent", "phỏng vấn tôi", "interview me". Not for clear tasks (bug fix, review, rename), information requests, or unattended runs.
---

# Kyant Intent

A short ask goes in; a confirmed intent and a chosen direction come out. The owner says what is wrong before seeing
any solution from the agent. That order is the point: a solution shown first becomes the frame the owner chooses inside.

## 1. Read

Read the code, `PRODUCT.md`, `DESIGN.md` and the specs that touch the ask. Never ask what they already answer.
Do not turn what you read into options yet.

A fact the owner will decide on is checked first, in code, data or observed behavior, and cited (`file:line`); memory is not a check, and a doc line about behavior is confirmed in code. If it could change the decision, check it before asking the owner to choose. When it cannot be checked, say so and what would settle it. Label an inference or a guess as one. This covers the lines of the Lock too.

## 2. Ask

- **First round, open and without a guess:** what is wrong today, for whom, and what is true when it is solved.
  Group the independent questions in one message. No options, no solutions, no hint of what the code makes easy.
- **Later rounds, only when an answer could change the direction.** A follow-up may carry your guess about the
  *intent* ("I think the pain is X, because …"), never a solution.
- **Dig** when an answer sounds like what one is supposed to say ("scalable", "like other apps do"): "If you did not
  have to justify this to anyone, what would you want?"
- **Stop** when you could predict the owner's reaction to your next three questions. After two rounds without
  that, say what is still unknown and ask whether to continue or go on with it stated.

## 3. Lock

Restate in the owner's words, for a yes:

```
- Problem:      <what is wrong today, for whom>
- Outcome:      <what is true when it is solved>
- Success:      <the real-world check, not a proxy>
- Constraint:   <the binding limit>
- Out of scope: <what we are not doing>
```

"Sounds good" or silence is not a yes. Fold corrections in and restate.

## 4. Explore

Think through all five; write down only what is worth the owner's attention.

When the change is large for the product or its outcome is uncertain, also run a fresh read-only sub-agent in parallel.
Judge that by what the user meets, not by the code it takes: a new screen, flow or stored data, but also a changed
default, a removed safety step, what gets deleted, or what a plan includes. Give it the locked intent, `PRODUCT.md` and
the binding constraints, never your own ideas or conclusions. It explores freely from the user's need first, and may
challenge how the problem is framed; only then does it run the five questions as a check for what it missed. It reads
code only to check a finished idea's feasibility, so the current code does not narrow what it imagines. Merge both
lists and judge each idea on its evidence whatever its source.

1. Which assumption behind the stated problem has no evidence, and what if it is wrong?
2. Is there a smaller way to the same outcome, including not building?
3. Is there a different way altogether, including one the current code would not make easy? Name where the code, not the problem, is narrowing the options.
4. What does the outcome need that the owner did not ask for, and what happens just before, after or between repeated uses that would make it worth more?
5. How does it fit the features that exist: what does it join, duplicate or move?

## 5. Propose

At most three, the ask as stated always among them (this step's own limit, also where a general two-option limit applies). For each:

- **Solves:** how it reaches the locked outcome.
- **Evidence:** what supports it. "None, the owner's own read" is a valid answer; never invent one.
- **Assumes:** what must be true for it to work.
- **Pre-build test:** the least work that would show the assumption wrong before the build.
- **Post-ship check:** what would show, after shipping, that the problem is actually solved.

Then one line: what was ruled out and why. Recommend one.

- No new idea is forced: when the ask as stated is the best answer, say so.
- A proposal that widens the ask is not permission to build it. Scope is what the owner picks.
- Adjacent opportunities that do not answer the locked outcome go under `Later`, outside the proposals and outside scope: one line each with the user value and its evidence (`hypothesis` when there is none). Omit the section when there are none.

## 6. Decide and hand off

The owner picks, or names something else. When material design decisions remain, carry the locked intent, the chosen
direction, its evidence, assumptions and open questions into `grilling`. Otherwise go to the spec. The Pre-build test of the
picked proposal runs before the build: say who runs it and when. Only the owner can move, weaken or drop it or a locked line.
Either way Evidence, Pre-build test and Post-ship check go to the template's fields of those names (Evidence to Demand evidence), and `Later` items stay out of scope unless the
owner picks them. Whether work starts follows `~/.claude/CLAUDE.md` (Authorization).
