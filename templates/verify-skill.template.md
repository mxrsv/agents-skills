---
name: verify
description: Boot {{Project name}} and drive its main flows in the background to prove a change works, with evidence. Use before reporting a change done, before a commit or PR, or when the owner asks whether something works.
---

> Copy to `<repo>/.claude/skills/verify/SKILL.md`, fill every `{{…}}`, delete what the repo lacks. Keep it fast and stable: it is the repo's smoke test, so stress-test it and fix it when it lies.

# Verify {{Project name}}

Run in the background only: no window on the owner's screen, no Claude in Chrome. A step that can only run in the foreground → stop and ask the owner.

## 1. Cheap checks first

```bash
{{pnpm typecheck && pnpm lint && pnpm test}}
```

A failure the change caused → fix it before driving the app. A failure that was already there (it points at files the change did not touch) → report it and leave it; it is not this task's work. Never `git stash` or reset to find out.

## 2. Boot

- Command: `{{pnpm dev}}` (run in the background), port `{{3000}}`.
- Ready when: `{{curl -sf http://localhost:3000/health}}` returns 200 / log shows `{{ready}}`.
- Env: only if `{{.env.local}}` is missing, copy it from `{{.env.example}}`; never overwrite an existing one and never use production keys.
- Test data: `{{pnpm db:seed}}`; test account `{{from data/seed or .env.example}}` — never the owner's real account.

## 3. Drive it

Tool by app type (delete the rows the repo does not use):

| App type        | Tool                                                                  |
| --------------- | --------------------------------------------------------------------- |
| Web             | `mcp__playwright__*` (headless)                                       |
| iOS             | iOS Simulator tool: screenshot / tap / text, no `attach`              |
| Electron        | Playwright `_electron.launch` in `e2e/`                               |
| macOS native    | `xcodebuild test` (XCUITest) or `cua-computer-use`; ask first         |
| Backend / CLI   | `curl` / the CLI itself, compare output                               |

## 4. Feature map (guide and grading rubric)

| Flow            | Steps                               | Expected result                 | Evidence           |
| --------------- | ----------------------------------- | ------------------------------- | ------------------ |
| {{Sign in}}     | {{open /login, fill, submit}}       | {{dashboard shows user name}}   | {{screenshot}}     |
| {{Core flow}}   | {{…}}                               | {{…}}                           | {{screenshot + no console error}} |

Run the flows the change touches, plus `{{the critical flow}}` every time. For each, also check: no unexpected console errors, network failures or server-log errors. An expected one (a 401/403 in a permission test) is part of the expected result, not a failure.

## 5. Repeatable E2E

```bash
{{pnpm exec playwright test e2e/}}
```

Covers the 1–3 critical flows. Never edit these specs in the task they are judging.

## 6. Report and clean up

- Report each flow run: command, pass/fail, evidence path.
- Three fix rounds still failing → stop and report what was tried.
- Put the result of each flow (pass/fail and what was seen) in the report first; then stop the dev server this run started, close the browser, and delete the screenshots and logs made for this run unless the report links them for the owner to look at.
- Commit trailer: `Verified: {{flows run}}`.
