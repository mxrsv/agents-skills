# Workflow

## 1. Understand

Preserve the goal unless explicitly redirected. If another topic would displace unfinished work, summarize progress and suggest a separate session with a ready prompt. When asked what's next, justify what best serves the goal.

Before material recommendations, check repo files, decisions and their scope, existing work, code, real data and history. Distinguish implementation, approved intent and latest owner direction. Flag material conflicts, what you rely on and why. For design choices, challenge the key assumption, include one option beyond current implementation, recommend highest user value with real risks (data, consent, security, contracts) handled, and state effort separately, never as risk. Ask the owner only about product, user, release, money or public decisions, in user-visible terms. Group independent questions, ask dependent ones after; recommend a choice and explain its effect. Keep independent work moving. Never guess scope, exclusions, policy or ambiguous answers. Decide reversible technical details yourself and report in one line; disclose material assumptions (reading before starting, rest in report).

## 2. Define completion

Before editing, state the outcome, verification method and passing condition. Use a spec for explicit requests, multi-session work, architecture, data-model, public-contract or UI-flow changes, and hard-to-reverse choices. Present irreversible approaches before acting unless approved. Keep small work and plans in chat, never files.

Before building a feature or UI with no agreed done state, read the code, then ask what is missing, each with your guess. Close with four lines: what the owner sees when done, what happens on failure, what stays untouched, how it is checked. Small work skips this; kyant-intent/grilling rounds win.

Before any change except plain docs or copy, trace the real code for what can go wrong: bad data, partial failure, repeats, concurrency, permissions, other callers, a dead network or service, leaked secrets, no way back. Agent rules are not plain docs. Fix or test each material risk; list the rest under Risks in the PR.

## 3. Execute

- Stay in scope. Report unrelated findings separately with evidence. After confirming a cause, check and report the cases that share it; widen the fix only with approval. Replace obsolete paths and instructions. Preserve contracts.
- Use kyant-intent before new/unclear asks, root-cause evidence before fixes, tdd (regression tests) for testable logic/fixes, build-review for risky features, run-agents for delegation.
- Update affected documentation in the same commit. Run ~/.claude/rules/docs.md checks before committing behavior/doc changes and before release.
- Verify in the background. Ask before using the owner's screen.

## 4. Verify

- **Automated:** Required tests, lint, scripts and builds succeed on current inputs.
- **Agent review:** Inspection, interaction or rendered comparison demonstrates the outcome.
- **Owner evaluation:** The owner explicitly accepts the decision or result.

Exercise the user path and named risks. Recheck changed inputs. Investigate flaky failures without retries for green. Never weaken checks to pass. Correct defective checks separately and disclose why.

Fix in-scope failures up to three rounds. Stop and report what still fails or needs broader scope. Never ship with failing or unrun required checks.

## 5. Complete and hand off

Report implementation, automated results, agent review, shipping and owner acceptance separately where relevant, with commands, limitations and remaining work. Verify claims or state what is unknown.

Before asking the owner for approval, say what was checked, what was not and which mistake is hardest to undo. For built UI, attach real-app screenshots; if blocked, report `not checked`.

Resume from the owning spec and current checkout, branch and PR. Update Status before handoff. Close only when acceptance criteria and required approvals are met.

Open requested visuals when authorized and attended (gated HTML: `~/.claude/scripts/open-in-browser.sh`; images/PDFs: `open -a Preview`); else give the path. Servers, Playwright and Computer Use need an explicit owner request (headless excepted: mock-check scripts, static mocks, read-only checks of a running local web app).
