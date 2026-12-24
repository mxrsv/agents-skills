# {{Title: the outcome, not the task}}

Started: {{YYYY-MM-DD}} · Owner: {{owner}} · Repos: {{repo → checkout path, one per repo}}

{{Copy to docs/specs/YYYY-MM-DD-<slug>.md. English body and headings. Delete a section that does not apply instead of leaving it empty. Update in place; never append a second account of a changed decision.}}

## Goal

{{One paragraph: what is true when this is done, and for whom.}}

- Demand evidence: {{Why we believe someone needs this. "None yet, the owner's own need" is a valid answer.}}
- Pre-build test: {{Only when one was agreed: what is tried, by whom, and the result that stops or changes the build. Before implementation, record the test result here, or the owner's explicit decision to defer or skip it.}}
- Post-ship check: {{Only when a keep/change/stop decision follows the ship: what to look at, the threshold and the review date. No telemetry → name the real feedback to look for.}}

{{Omit each item when it does not apply.}}

## Scope

- {{What this spec covers.}}

## Out of scope

- {{What it does not cover. Check each line against Decisions: a line that narrows a decision needs the owner's explicit yes.}}

## Decisions

| ID | Owner's decision (confirmed, in English) | Requirement | Acceptance check |
| --- | --- | --- | --- |
| {{D1}} | {{"exact words or the chosen option"}} | {{what the build must do}} | {{AC number}} |

{{Every decision the owner settled gets a row. A decision with no row is a defect.}}

## Inferred, not decided

| Line | Source |
| --- | --- |
| {{sentence with no owner decision behind it}} | {{mock / app convention / agent's choice}} |

{{Does not block the build. Ask in one batch only the lines that touch data deletion, money or a hard-to-reverse contract.}}

## Behavior and error cases

- Entry and first open: {{Where the user comes from, what they see first, and what happens when a prerequisite is missing (permission, sign-in, setup).}}
- Steps and exit: {{The main steps. After the main action, what the user sees and can do next, including after the last item.}}
- Cancel and recovery: {{Cancel, back, undo and wrong input; empty, loading, failure and worst-case data.}}
- Touches existing features: {{Controls or paths elsewhere that move, change or go away.}}
- Risks: {{What can go wrong, found in the real code (`path:line`), each with its handling, its test, or "accepted" and why. No generic list.}}

{{Not a UI: replace these lines with who calls it, the result they rely on, and what happens on a repeat or a failure midway.}}

## Acceptance criteria

1. {{A runnable check: test, typecheck, build exit code, a flow walk, or screenshot beside the mock. "Make it like X" → side-by-side with X per surface.}}

## Constraints

- {{Performance, platform, compatibility or contract limits.}}

## Open questions

- {{Unresolved, with the recommended answer. Remove when settled and move the answer to Decisions.}}

## Build order

1. {{A step that runs and can be checked on its own. Verify: command or flow walk → passing result.}}

{{3 to 5 steps, hardest assumption first. Mark steps that can run in parallel. Seed from the grilling summary; whoever writes the spec fills this. A one-step task omits this section.}}

## Status

- Next: {{exactly one action; name the Build order step it advances when the spec has one}}
- Issues: {{build order step → Linear issue ID. Who holds it and whether it is done live only in Linear. A repo without a Linear project lists Done and Remaining here instead.}}
- Checkout / branch / PR: {{…}}
- Checks run: {{command → result @ commit or working tree}}
- Blockers: {{none / …}}

{{Update at every handoff, `Next:` first. At freeze: add the completion date and the implementation commits or PR links.}}

/goal {{one condition built from the acceptance criteria}}
