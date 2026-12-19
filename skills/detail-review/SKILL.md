---
name: detail-review
description: Deep, read-only detail review of a finished page, screen, or feature — grounds in repo rules and active specs, checks in-flight work, uses 1 agent for a single UI surface or parallel seeded slices for multi-file code/copy/link audits, requires measured close-up evidence, and sorts faults into Fix now, Quick question, and Needs design. Use on "review tiểu tiết", "soi tiểu tiết", "detail review", or a deep post-build audit after the main flow works. Not for pre-code mocks (mock-review), structural break-testing (build-review), diff correctness (/code-review), or visual redesign (impeccable).
---

# Detail review

Run after the main flow works. Stay strictly read-only until the owner picks what to fix.

## 1. Ground and scope first

Read the repo's `AGENTS.md`, `PRODUCT.md`, `DESIGN.md`, active spec, and `~/.claude/rules/frontend.md` (Universal requirements) before judging anything. Check in-flight work (`git worktree list`, open PRs, dirty files) so you do not duplicate or collide with active tracks.

Write down three short lists before inspecting:
- **Decided** — owner-approved choices (never flag these as findings).
- **Known** — documented gaps or work already in flight (mention only as known, never as new findings).
- **Rules with `file:line`** — concrete repo constraints to test against.

## 2. Choose the inspection mode

- **Single UI page or screen (web or native):** run **1 agent** (Sonnet or Opus) end-to-end across viewports and states. Keeping visual continuity catches cross-section drift better than splitting.
- **Multi-file code, copy, states, or cross-surface links:** split into **3–5 narrow slices** (owner-named slices, or the sharpest subset for the surface) and spawn one read-only subagent per slice in parallel.
  - Seed each subagent with a concrete brief: exact files/scope, exclusions, rules with `file:line`, Decided/Known lists, required evidence format, and a short output cap.
  - Haiku (`Explore`) is fine for seeded code, copy, or icon slices; use Sonnet/Opus for subtle state or routing logic.
  - Before reporting, the coordinator must re-open every `file:line` in **Fix now** to confirm it directly.

If the scope needs more than 5 slices, finish the first batch and note the remainder for the next session rather than cramming one agent.

## 3. Measure AND look — close up, with discipline

- **Reuse existing tools first:** for web and native measurements, prefer `~/.claude/skills/kyant-visual-axis/scripts/` (`page.mjs`, `axis-lint.mjs`, `measure.py`, `oklch.py`, `scale-check.py`) before writing throwaway scripts.
- **Run a programmatic sweep across real conditions** — always start from the **default visitor URL/state** (never pass `?shot`, `?capture`, or reduced-motion flags for the main pass, or motion-gated controls and pinned states stay hidden; test static/reduced-motion separately). Cover desktop, tablet, phone, themes, interactive tabs/sheets/popovers/dialogs, hover, keyboard focus, copy actions, and resize:
  - Computed **text contrast** on every visible text element against its actual painted background (both light and dark bands) and **focus-state contrast**.
  - **Geometry & distortion:** square/round icon buttons (`width === height`), clipped/overflowing text or rows, left/right edge alignment, container centering, and row-width drift across breakpoints.
  - **Numbers & copy consistency:** cross-check figures, terms, versions, and promises across sections and illustrations.
- **Look at every major section with your eyes (10–18 crops):** DOM probes miss visual seams, clipped descenders, bar/corner bleed, illustration mismatches, and layout balance. Capture 2x crops of every major section (desktop + tablet/phone) and key interactive states to scratch, **actually read 1 crop per major section plus flagged close-ups** (~10–18 images total — never skip visual reading, and never dump 60+ raw screenshots into one context).
- **Walk the flow** against the spec's Behavior lines (or the built flow when there is no spec): entry and first open, the exit after the main action (including the last item), cancel and back, and each touched existing feature. Where the spec is silent, follow the app's existing convention; a small open choice goes to Quick question, a missing state or flow to Needs design.
- **Cite exact proof:** section + viewport + measured vs expected (plus crop path) for UI; `file:line` + observed path for code.
- **Faults only:** no "Strengths" section and no "looks good" padding.

## 4. Sort into 3 action buckets

Deduplicate findings and present:
1. **Fix now** (sorted High → Medium → Low) — verified bugs, repo-rule or `frontend.md` universal-requirement violations, and broken links that do not change layout. Flag any item touching files edited by an in-flight track.
2. **Quick question** — spec/code contradictions, unsourced claims or numbers, or small trade-offs: one line each, max 2 options with ★ recommended.
3. **Needs design** — layout changes or missing UI states/flows that need owner direction before code: grouped so the owner can open one dedicated design session.

Note anything you could not verify (e.g., real Safari, real phone, live runtime).

## 5. Stop, then optional round 2

Stop and wait for the owner's pick. After authorized fixes ship, run at most **one** deeper re-review round on the changed areas and round-1 blind spots, then stop.
