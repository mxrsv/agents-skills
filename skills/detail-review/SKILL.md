---
name: detail-review
description: Deep, read-only detail review of a finished page, screen, or feature — grounds in repo rules and active specs, checks in-flight work, uses 1 fresh reviewer for a single UI surface or parallel seeded slices for multi-file code/copy/link audits, requires measured close-up evidence, and sorts faults into Fix now, Quick question, and Needs design. Use on "review tiểu tiết", "soi tiểu tiết", "detail review", or a deep post-build audit after the main flow works. Not for pre-code mocks (mock-review), structural break-testing (build-review), a screen that works but looks poor (polish-pass), a rule-by-rule UI check (kyant-ui-rules), whether the screen says what an action did (ux-state-review) or diff correctness (/code-review).
argument-hint: "<page, screen or feature> [running URL] [slices]"
---

# Detail review

Run after the main flow works. Stay strictly read-only until the owner picks what to fix. Evidence goes to
`~/scratch/detail-review/<repo>-<YYYY-MM-DD>/`.

## 1. Ground and scope first

Read the repo's `AGENTS.md`, `PRODUCT.md`, `DESIGN.md`, active spec, and `~/.claude/rules/frontend.md` (Universal requirements) before judging anything. Check in-flight work (`git worktree list`, open PRs, dirty files) so you do not duplicate or collide with active tracks.

Write down four short lists before inspecting:
- **Decided** — owner-approved choices (never flag these as findings).
- **Known** — documented gaps or work already in flight (mention only as known, never as new findings).
- **Rules with `file:line`** — concrete repo constraints to test against.
- **Capture limits** — what this run may render. The repo's own limits come first and hold for this run; where it forbids local renders or even asking for them, do not ask. For a web surface the repo allows, headless read-only Playwright against a local app that is already running needs no question (`rules/workflow.md`). When none is running, ask the owner once, in the first message, for a running URL. Without one, use what the repo allows: its own capture tool, recent renders labelled with their date and commit, or screenshots the owner gives. Never start a dev server yourself.

## 2. Who reviews, and how to split

The session that built the surface never judges it. It may capture (section 3); the verdicts come from agent
`read-only-reviewer`, briefed with the four lists, the evidence folder and the checks below. A model the owner names wins;
otherwise use the strongest model on offer for a single surface or subtle state and routing logic, a lighter one for seeded
code, copy or icon slices. Where the runtime has no `read-only-reviewer`, start a fresh subagent and paste the Limits,
Evidence and Report sections of `~/.claude/agents/read-only-reviewer.md` into its brief.

- **Single UI page or screen:** **1 reviewer** end-to-end across sizes and states. Keeping visual continuity catches cross-section drift better than splitting.
- **Multi-file code, copy, states, or cross-surface links:** split into **3–5 narrow slices** (owner-named slices, or the sharpest subset for the surface) and run one reviewer per slice in parallel.
  - Seed each with a concrete brief: exact files/scope, exclusions, rules with `file:line`, Decided/Known lists and required evidence format. Ask for every finding and no recap.
  - Before reporting, the coordinator must re-open every `file:line` in **Fix now** to confirm it directly.

If the scope needs more than 5 slices, finish the first batch and note the remainder for the next session rather than cramming one agent.

## 3. Measure AND look — close up, with discipline

The reviewer does not open a browser. The coordinator runs the captures and measurements inside the capture limits and
hands the reviewer the files. Always start from the **default visitor URL/state**: never pass `?shot`, `?capture`, or
reduced-motion flags for the main pass, or motion-gated controls and pinned states stay hidden; test static/reduced-motion
separately. Cover each size the surface supports, both themes, tabs/sheets/popovers/dialogs, hover, keyboard focus, copy
actions and resize.

| Check | Web, with headless allowed | Native, or no headless |
| --- | --- | --- |
| Overflow, clipped text or controls, overlap, shift between states | `node ~/.claude/scripts/layout-check.mjs <URL> --size <compact\|regular\|wide> [--theme dark] [--steps steps.mjs] --json <evidence>/layout-<size>.json` per size. Exit 0 clean, 1 findings, 2 not checked. Playwright comes from the repo or `PLAYWRIGHT_DIR`. | From crops and layout code. |
| Text and focus-state contrast against the actual painted background (light and dark bands) | No shared script: a probe saved in the evidence folder, run in the same headless page, computing contrast per visible text element and per focused control. | From the color tokens in code, sampled against crops. Mark unsampled pairs `not verified`. |
| Geometry: icon buttons square or round (`width === height`), left/right edge alignment, container centering, row-width drift across sizes | Same probe. | From frame and padding constants in code, then crops. |
| Visual seams, clipped descenders, bar/corner bleed, illustration mismatch, layout balance | 2x crops of every major section and key state. The reviewer reads 1 per major section plus flagged close-ups, ~10–18 in total, never 60+ in one context. | Same, from the repo's capture tool or owner screenshots. |
| Numbers, terms, versions and promises across sections and illustrations | Reading and search in source and copy. | Same. |

A check that did not run is listed as `not verified` with the reason (no URL, no headless, no native capture), never
dropped or handed to another skill: `polish-pass` treats faults as out of scope, so a contrast check left to it runs
nowhere.

- **Walk the flow** against the spec's Behavior lines (or the built flow when there is no spec): entry and first open, the exit after the main action (including the last item), cancel and back, and each touched existing feature. Where the spec is silent, follow the app's existing convention; a small open choice goes to Quick question, a missing state or flow to Needs design.
- **Cite exact proof:** section + size + measured vs expected (plus crop path) for UI; `file:line` + observed path for code.
- **Faults only:** no "Strengths" section and no "looks good" padding.

## 4. Sort into 3 action buckets

Deduplicate findings and present:
1. **Fix now** (sorted High → Medium → Low) — verified bugs, repo-rule or `frontend.md` universal-requirement violations, and broken links that do not change layout. Flag any item touching files edited by an in-flight track.
2. **Quick question** — spec/code contradictions, unsourced claims or numbers, or small trade-offs: one line each, max 2 options with ★ recommended.
3. **Needs design** — layout changes or missing UI states/flows that need owner direction before code: grouped so the owner can open one dedicated design session.

Then **Not verified**: every check from section 3 that did not run, and what only a real device shows (real Safari, real phone, live runtime).

## 5. Stop, then optional round 2

Stop and wait for the owner's pick. After authorized fixes ship, run at most **one** deeper re-review round on the changed areas and round-1 blind spots, then stop.

**Done when:** the report has the three buckets and Not verified, every Fix now `file:line` was re-opened by the
coordinator, every section 3 check either ran with its evidence path or is listed under Not verified, and nothing in the
repo changed.
