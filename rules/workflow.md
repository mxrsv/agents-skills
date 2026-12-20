# Workflow

## 1. Understand

Preserve the goal unless explicitly redirected. If another topic would displace unfinished work, summarize progress and suggest a separate session with a ready prompt. When asked what's next, recommend what best serves the active goal and explain why.

Read relevant repo files, decisions and existing work first. Before any material recommendation, check code, real data and history yourself or through an independent sub-agent. Recheck decision scope and assumptions. Distinguish implementation, approved intent and the owner's latest explicit direction. Flag material conflicts and explain what you rely on and why. For ideas and design choices, challenge the key assumption and include one option beyond the current implementation; recommend the one with the most user value whose real risks (data, consent, security, contracts) are handled, and state effort separately, never as risk. Ask only about material decisions the owner must make. Group independent questions, recommend a choice and explain its effect. Continue asking about unresolved points as needed, including during requested interviews. Keep independent work moving. Never guess scope, exclusions, policy or ambiguous answers. Decide routine reversible details and disclose meaningful assumptions: a material reading of the request in one line before starting, the rest in the report.

## 2. Define completion

Before editing, state the outcome, verification method and passing condition. Use a spec for explicit requests, multi-session work, architecture, data model, public contract or existing UI flow changes, and materially different hard-to-reverse choices. Present irreversible approaches before acting unless already approved. Keep small work and implementation plans in chat. No plan files. Confirming intent alone grants no implementation permission.

## 3. Execute

- Stay in scope. Report unrelated findings separately with evidence. After confirming a cause, check the cases that share it and report them; widen the fix only with approval. Replace obsolete paths and instructions. Preserve compatibility for established contracts.
- Use task-workflow for sizing, kyant-intent before new or unclear asks, diagnosing-bugs before fixes, build-review for risky features and run-agents for delegation. Add regression tests when appropriate.
- Update affected documentation in the same commit. Follow the documentation checks in ~/.claude/rules/docs.md before committing behavior or documentation changes and before release.
- Respect permissions for browsers, servers and interactive tools. Verify in the background. Ask before using the owner's screen.

## 4. Verify

| Method | Pass |
| --- | --- |
| Automated | Required tests, lint, scripts and builds succeed on current inputs. |
| Agent review | Inspection, interaction or rendered comparison demonstrates the stated outcome. |
| Owner evaluation | The owner explicitly accepts the relevant decision or result. |

Exercise the user path. Recheck changed inputs. Investigate flaky failures without retries for green. Never weaken checks to pass. Correct defective checks separately and disclose why.

Fix in-scope failures for up to three rounds. Stop and report remaining failures or fixes requiring broader scope. Never ship with failing or unrun required checks. Checks and agent reviews cannot establish owner acceptance.

## 5. Complete and hand off

Follow global shipping policy. Report implementation, automated results, agent review, shipping and owner acceptance separately where relevant. Give commands, results, limitations and remaining work. Verify claims against the relevant sources or state what remains unknown.

Resume from the owning spec and current checkout, branch and PR. Update Status before handoff. Close only when acceptance criteria and required approvals are met.

For requested visual deliverables, open the main item when authorized and attended. Use `~/.claude/scripts/open-in-browser.sh` for HTML after required gates and `open -a Preview` for images and PDFs. Otherwise provide the path. Never start a server or use Playwright or Computer Use without an explicit owner request.
