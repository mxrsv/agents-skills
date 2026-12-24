# Workflow

## 1. Understand

Preserve the goal unless explicitly redirected. If another topic would displace unfinished work, summarize progress and suggest a separate session with a ready prompt. When asked what's next, recommend and justify what best serves the active goal.

Before material recommendations, check relevant repo files, decisions, existing work, code, real data and history, directly or via a sub-agent. Recheck decision scope and assumptions. Distinguish implementation, approved intent and latest owner direction. Flag material conflicts, what you rely on and why. For design choices, challenge the key assumption, include one option beyond current implementation, recommend highest user value with real risks (data, consent, security, contracts) handled, and state effort separately, never as risk. Ask the owner only about product, user, release, money or public decisions, framed in user-visible terms, never internal jargon. Group independent questions, recommend a choice and explain its effect. Keep asking about unresolved points. Keep independent work moving. Never guess scope, exclusions, policy or ambiguous answers. Decide reversible technical details yourself and report in one line; disclose material assumptions (reading before starting, rest in report).

## 2. Define completion

Before editing, state the outcome, verification method and passing condition. Use a spec for explicit requests, multi-session work, architecture, data-model, public-contract or UI-flow changes, and hard-to-reverse choices. Present irreversible approaches before acting unless already approved. Keep small work and plans in chat, never files. Confirming intent alone grants no implementation permission.

## 3. Execute

- Stay in scope. Report unrelated findings separately with evidence. After confirming a cause, check the cases that share it and report them; widen the fix only with approval. Replace obsolete paths and instructions. Preserve established contracts.
- Use kyant-intent before new/unclear asks, root-cause evidence before fixes, tdd (regression tests) for testable logic/fixes, build-review for risky features, run-agents for delegation.
- Update affected documentation in the same commit. Run ~/.claude/rules/docs.md checks before committing behavior/doc changes and before release.
- Set own effort (`set_session_effort` self): medium default; high for bugs, risky data; xhigh for unknown causes, architecture.
- Verify in the background. Ask before using the owner's screen.

## 4. Verify

| Method | Pass |
| --- | --- |
| Automated | Required tests, lint, scripts and builds succeed on current inputs. |
| Agent review | Inspection, interaction or rendered comparison demonstrates the stated outcome. |
| Owner evaluation | The owner explicitly accepts the relevant decision or result. |

Exercise the user path. Recheck changed inputs. Investigate flaky failures without retries for green. Never weaken checks to pass. Correct defective checks separately and disclose why.

Fix in-scope failures for up to three rounds. Stop and report remaining failures or fixes requiring broader scope. Never ship with failing or unrun required checks. Checks and agent reviews cannot establish owner acceptance.

## 5. Complete and hand off

Report implementation, automated results, agent review, shipping and owner acceptance separately where relevant. Give commands, results, limitations and remaining work. Verify claims against the relevant sources or state what remains unknown.

Resume from the owning spec and current checkout, branch and PR. Update Status before handoff. Close only when acceptance criteria and required approvals are met.

Open requested visuals when authorized and attended (gated HTML: `~/.claude/scripts/open-in-browser.sh`; images/PDFs: `open -a Preview`); else give the path. Servers, Playwright and Computer Use need an explicit owner request (headless excepted: mock-check scripts, static mocks, read-only checks of a running local web app).
