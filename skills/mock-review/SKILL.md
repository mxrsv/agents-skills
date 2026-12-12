---
name: mock-review
description: Review an HTML mock before code, by an agent that did not draw it — does each element have a job, does the flow dead-end, are bad-data states covered, are the app's blocks reused, which lines did the owner approve. Use on "rà mock", "review mock", "mock này có gì thừa" or a second look at a mock; run unasked when a mock changes an existing task flow. Not for the built app (build-review) or the look (kyant-ui-rules).
argument-hint: "<mock.html> [model]"
---

# Mock review: what is decided here?

## Gates around the review

Each step must pass before the next; each prints why it fails.

1. **Check.** `bash ~/.claude/scripts/check-mock-shell.sh <mock.html>`. For a redesign (`replaces` set) it also runs
   `mock-inventory.mjs check`, which needs the old screen's inventory, captured once from the running app with the
   repo's Before steps: `node ~/.claude/scripts/mock-inventory.mjs old --url <app> --steps <before-steps.mjs> --out <mockdir>/inventory-old.json`.
2. **Review** (below). Blocking findings fixed → back to 1.
3. **Stamp.** `bash ~/.claude/scripts/mock-stamp.sh <mock.html>` snapshots the reviewed page, `src/` and `shots/` into
   `reviews/<hash>/`. Any later edit makes `--check` fail until the mock is reviewed and stamped again.
4. **Gate.** `node ~/.claude/scripts/mock-gate.mjs <mock.html> --spec <spec.md>`: Gemini compares the mock per screen ×
   theme × size with the Before captures (redesign) or with `siblings/` captures of `MOCK.siblings` (new screen, whose
   `MOCK.covers` must map every spec requirement and state) and writes `gate.json`. "worse" or "differs" → fix its
   evidence, then 1 again (a review round).
5. **Show.** `~/.claude/scripts/open-in-browser.sh <mock.html>` opens it only when 1, 3 and 4 hold for this exact file.

A mock is where a decision is cheapest to change. Agent `read-only-reviewer` reviews it, never the
session that drew it; a model the owner names wins. It reports; it changes nothing.

Give it the mock, the spec with the owner's quoted decisions, the app's design doc and
shared blocks, what the engine can actually do, real sample data, and the owner's taste in three to
seven lines.

| Angle | Run when | Ask |
| ----- | -------- | --- |
| Job and flow | always | Walk entry, task, outcome and recovery: dead ends, extra steps, first open. |
| Lean | always | What has no job, or repeats its neighbour? |
| Bad data | always | Empty, loading, error, long text: drawn, or declared in `notShown` with the intended behaviour? |
| Consistency | always | Which blocks, words and meanings does the app already have, and where does the mock invent a second one? |
| Inventory | the mock replaces an existing screen | Read the `mock-inventory.mjs` result (step 1 below), then check what it cannot see: behaviours without a control (drag, keyboard, hover, menus) from the old screen's code, and that each `replaces.kept` "→ where" is true. Anything in neither list, or dropped without the owner's OK, is BLOCKING. |
| Decisions | always | Which lines are the owner's quoted approvals, and which are inference? |
| Numbers | a figure is shown | Meaning, source and direction against the real samples; without samples, unverified ("a number shown is a number delivered" in `rules/frontend.md`). |
| Safety | an action changes or runs something | Targets, defaults, consent and recovery, against what the engine can do. |
| Progress | long or live work | How progress, cancel and refresh rate show; what will need measuring. |
| Platform | it depends on something outside the screen | What it needs (a permission, a login, a network, a screen size) and what shows without it; which checks remain for the build. |

Each finding names the element and the state.

The session that owns the mock places each finding: a real trade-off becomes a switch in the mock's
top bar, an undrawn state goes to `notShown` with the intended behaviour, an inferred line goes to the
spec's "Inferred, not decided" list.
