---
name: mock-review
description: Review an HTML mock before code, by an agent that did not draw it — does each element have a job, does the flow dead-end, are bad-data states covered, are the app's blocks reused, which lines did the owner approve. Use on "rà mock", "review mock", "mock này có gì thừa" or a second look at a mock; run unasked when a mock changes an existing task flow. Not for the built app (build-review) or the look (kyant-ui-rules).
argument-hint: "<mock.html> [model]"
---

# Mock review: what is decided here?

## Preparation

Apply `~/.claude/rules/frontend.md` for scope and direction. Read project instructions and spec. For a first frame, identify users, job, priorities, reference details and concrete avoids. Use the project's palette, type scale and shared controls. If none exist, propose a palette, type roles, wireframe and control specimen for approval before drawing a new system.

Use `~/.claude/templates/mock-shell.html` with its data-mock-shell marker. Include the same instruction in delegated briefs. Use independent data and decision axes. Declare assumptions and notShown items. Cover all states for one or two screens, layout-changing states and paths for an area, or a page per layout type with a state map for the whole app.

For refinements capture Before using real app settings and extract real tokens and assets. Use the repository mock kit when present. Label stand-ins. For redesigns start from product facts, declare replaces, departsFrom and map, preserve inventory and compare Before and After at 1:1 in matching conditions. For new screens provide siblings and covers. Show the recommended preset with its trade-off, then remove rejected options after selection and recheck the final version.

## Gates around the review

Each step must pass before the next. Record failures and respect the review limit in frontend.md. Do not present a failed mock as ready.

When the owner asks for a review of a mock that cannot pass step 1 or 2 (a Stitch export, a standalone file without the shell, a machine where the check cannot run), record each step's result and run step 3 as report-only. That mock is never stamped, gated or shown as ready.

1. **Layout.** Run `node ~/.claude/scripts/layout-check.mjs <mock.html>` across compact data cases. Require exit 0. A model verdict or a stamp alone cannot prove this. It runs Playwright headless, which `rules/workflow.md` allows for the mock checks, taken from the mock's repo or `PLAYWRIGHT_DIR`; exit 2 means not checked, never passed.
2. **Check.** `bash ~/.claude/scripts/check-mock-shell.sh <mock.html>`. For a redesign (`replaces` set) it also runs
   `mock-inventory.mjs check`, which needs the old screen's inventory, captured once from the running app with the
   repo's Before steps: `node ~/.claude/scripts/mock-inventory.mjs old --url <app> --steps <before-steps.mjs> --out <mockdir>/inventory-old.json`.
3. **Review** independently (below). The same reviewer then applies kyant-ui-rules on the final render; with no render it reads the source and lists what only a render shows (contrast, overflow) under "cannot be checked here". Require evidence from both before stamping. Blocking findings fixed → back to 1.
4. **Stamp.** `bash ~/.claude/scripts/mock-stamp.sh <mock.html>` snapshots the reviewed page, `src/` and `shots/` into
   `reviews/<hash>/`. Any later edit makes `--check` fail until the mock is reviewed and stamped again.
5. **Gate.** `node ~/.claude/scripts/mock-gate.mjs <mock.html> --spec <spec.md>`: Gemini compares the mock per screen ×
   theme × size with the Before captures (redesign) or with `siblings/` captures of `MOCK.siblings` (new screen, whose
   `MOCK.covers` must map every spec requirement and state) and writes `gate.json`. "worse" or "differs" → fix its
   evidence, then 1 again (a review round).
6. **Show.** `~/.claude/scripts/open-in-browser.sh <mock.html>` opens it only after all preceding checks pass for this exact file.

A mock is where a decision is cheapest to change. Agent `read-only-reviewer` reviews it, never the
session that drew it; a model the owner names wins. It reports; it changes nothing. Where the
runtime has no such agent (Codex and others do not load `~/.claude/agents/`), start one fresh
subagent and paste the Limits, Evidence and Report sections of
`~/.claude/agents/read-only-reviewer.md` into its brief: a sandboxed or remote subagent may not
reach that file.

Give it the mock, the spec with the owner's confirmed decisions, the app's design doc and
shared blocks, what the engine can actually do, real sample data, and the owner's taste in three to
seven lines. Copy into the brief each row below that applies: the reviewer follows the angles it is
given and does not read this skill.

| Angle | Run when | Ask |
| ----- | -------- | --- |
| Job and flow | always | Walk entry, task, outcome and recovery: dead ends, extra steps, first open. |
| Lean | always | What has no job, or repeats its neighbour? |
| Bad data | always | Empty, loading, error, long text: drawn, or declared in `notShown` with the intended behaviour? |
| Consistency | always | Which blocks, words and meanings does the app already have, and where does the mock invent a second one? |
| Inventory | the mock replaces an existing screen | Read the `mock-inventory.mjs` result (shell check above), then check what it cannot see: behaviours without a control (drag, keyboard, hover, menus) from the old screen's code, and that each `replaces.kept` "→ where" is true. Anything in neither list, or dropped without the owner's OK, is BLOCKING. |
| Decisions | always | Which lines are confirmed owner decisions, and which are inference? |
| Numbers | a figure is shown | Meaning, source and direction against the real samples; without samples, unverified (data requirements in `rules/frontend.md`). |
| Safety | an action changes or runs something | Targets, defaults, consent and recovery, against what the engine can do. |
| Progress | long or live work | How progress, cancel and refresh rate show; what will need measuring. |
| Platform | it depends on something outside the screen | What it needs (a permission, a login, a network, a screen size) and what shows without it; which checks remain for the build. |

Each finding names the element and the state.

The session that owns the mock places each finding: a real trade-off becomes a switch in the mock's
top bar, an undrawn state goes to `notShown` with the intended behaviour, an inferred line goes to the
spec's "Inferred, not decided" list.
