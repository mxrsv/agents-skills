---
name: polish-pass
description: Find what is not wrong but looks poor on a finished screen or a named component, and propose lifts as Before/After pictures at two levels (Tidy from what the app already has, Lifted and bolder), each with its source, trade-offs and the owner decisions it touches; the owner picks before any edit. Use on "polish", "polish pass", "nhìn nghèo", "chưa xịn", "màn này chán", "nâng tầm màn này". Manual, not run unasked. Not for faults (detail-review), a changed flow (kyant-intent), rule checks (kyant-ui-rules), mocks before code (mock-review) or code cleanup (/simplify).
argument-hint: "[screen, region or flow | component <Name>] [reference image]"
---

# Polish pass

TRIAL v1, 2026-12-21. When the first three real runs have nothing built between them, the skill has hit its delete point (section 7).

The screen works; it just looks bare, unfinished or dull. The owner feels it but cannot say what to change, and does not
notice other screens with the same problem. This pass finds them and shows what better could look like. Read-only until
the owner picks.

## 1. One scope per run

- **Screens (default):** the screens, view states or flow the owner names, or one region of a screen (a header, sidebar,
  toolbar, one block of a landing page), plus a sample of the rest of the app (section 3), so the pass can notice what
  the owner did not. With no argument, the sample alone.
- **Component, only when the owner names one** (`Button`, `Tabs`, `Badge`, `Icon`, `Input`): read the component's code
  and crop it at 2x in up to three places it appears and in each of its states (default, hover, active, disabled) that
  can be captured; read the others from the code and say so. Every proposal states its reach across the app: call sites
  and screens.

Never mix the two in one run. What belongs to the other scope gets one line under `Elsewhere` in the report.

Not this pass, one line under `Elsewhere` at most:

- Changing a flow or cutting steps: that is `kyant-intent`.
- Motion a still frame cannot show. A Lifted level may add gentle motion only as section 6 draws it.

## 2. Ground

Read the repo's `AGENTS.md`, `PRODUCT.md`, `DESIGN.md`, the active spec and `~/.claude/rules/frontend.md` (Design
authority). Before looking, write down:

- **Decided:** owner-approved choices on this surface, each with its id or `file:line`.
- **Look:** the product's look in its own words, three lines at most.
- **In flight:** worktrees and open PRs that touch the surface.
- **Capture limits:** what the repo forbids (local renders, launching the app). They hold for this run.

## 3. Before pictures

Use what exists: the repo's capture tool, recent renders, or screenshots from the owner. Label each with what it is and
its date (`render`, `real window`). When nothing can be captured inside the repo's limits and `rules/workflow.md` (no
server start, headless only on an already running local web app, not the owner's screen), ask the owner for screenshots. The sample of the rest of the app is 12
to 15 pictures that cover its kinds of surface and state.

## 4. Verdict, then group

- Every picture gets `fine` or `poor` with one line of why. `fine` is the expected verdict for a finished screen. Never
  invent a problem to fill the list: "nothing to lift here" is a valid run.
- Poor means correct but bare, unbalanced, lifeless or below the app's own best screen.
- A fault (misaligned, clipped, low contrast, a broken or missing state) is out of scope: at most three one-liners at the
  end, for `detail-review`.
- Group by kind. One kind of poverty on several screens is one proposal; check in code how far it repeats (a shared
  component, its call sites).
- At most five proposals, ranked by how much a user would feel the lift. Fewer is fine.

## 5. Two levels for every proposal

- **Tidy:** built from what the app already has: another screen, an existing component, glyph or token.
- **Lifted:** bolder. It may change composition, shape, a sheet's size or add gentle motion, and still reads as this
  product.

Each level must differ at a glance from the one before it (Tidy from Before, Lifted from Tidy). Draw every level that
clears that bar and let the owner's eye grade them (owner, 2026-12-21). Never draw a near-twin to fill a slot; when a
place has no reasonable direction that looks different, write `no Tidy worth drawing here` or `no Lifted worth drawing
here` with one line of why. Never omit a level because an own idea seems weak or touches an earlier decision, and never
hold back, rank down or show an own idea as second-class: draw it with its fields. For each drawn level state:

| Field | Content |
| --- | --- |
| Source | Per element: the app (`file:line`, a scene, a DESIGN.md line), an owner reference, or `own idea`. |
| Touches decided | The ids or lines it changes, or `none found` and where you looked. Never silently. |
| Builds with | The existing code and assets, or the exact new asset it needs. Never draw what the repo cannot build without saying so. |
| Changes | New information: yes or no, and what. Copy: yes or no, and what. |
| Reach | Screens and call sites that change. |
| For and against | Plain strengths and weaknesses, including ones that count against your own idea. |
| Not verified | Motion, extreme values, the real window, whatever applies. |

End each proposal with one line, `My pick: Tidy`, `Lifted` or `Skip`, and the reason. It is an opinion beside the
pictures: every drawn level is shown in full as an equal, and the owner's eye decides (owner, 2026-12-21).

A reference image from the owner is a source for a pattern, never for another product's identity without approval
(`rules/frontend.md`). Use one when given. Otherwise draw without it and end the report with one line offering to redraw
a Lifted level from a reference the owner has.

## 6. After pictures

Draw every level kept in section 5.

- A static, self-contained HTML mock built from the repo's real tokens, the same region and scale as its Before crop,
  with a small `mock` label. Parts that do not change stay identical to the Before.
- Screenshot it headless with a throwaway profile and no server, never in a visible window, which `rules/workflow.md`
  allows for a static mock (`<Chrome>` is a Chromium browser's binary; on macOS
  `/Applications/Google Chrome.app/Contents/MacOS/Google Chrome`):
  `"<Chrome>" --headless=new --user-data-dir="$(mktemp -d)" --hide-scrollbars --force-device-scale-factor=2 --window-size=<w>,<h> --screenshot=<out.png> file://<mock.html>`
- Read your own screenshot beside the Before. At most two fix rounds. A picture you think is weaker is still shown, with
  that view under `For and against`.
- Motion: say what moves, for how long and what Reduce Motion shows; draw the resting frame.
- One composite per proposal: a single PNG showing Before and every drawn level at the same scale, readable at chat
  width (~728 px): stack top to bottom (`Before`, then `Tidy`, then `Lifted`) for wide strips, and place left to right
  only when the panels stay readable side by side. Label each panel (`real window, <date>`, `mock, from what the app
  has`, `mock, bolder`). The owner grades from it.

Work in `~/scratch/<YYYY-MM-DD>-polish-<slug>/`. These are proposal pictures, not build-ready mocks: the Mock review
steps of `rules/frontend.md` apply to a pick before it is built, not to these pictures.

## 7. Present, stop, log

Show the verdict lines, then each proposal as its composite with its fields (and any omitted level's one-line reason),
then `Elsewhere` and the faults, when there are any. Then stop.

The owner picks. A pick is built under the repo's own rules: a change to layout or flow goes through `rules/frontend.md`
(mock, `mock-review`) first, a touched decision is recorded where the repo keeps decisions, and a frozen release scope
decides which release it lands in.

Trial log, `~/scratch/polish-pass-trial.md` (create it when missing):

- Before a run, fill in `picked` and `built` on earlier lines, each from its own line's repo (git, PRs) and from what
  the owner said. When the first three lines have nothing built between them, tell the owner the skill has hit its delete
  point. Do not delete it yourself.
- After presenting, append `YYYY-MM-DD · <repo> · <scope> · <n> proposals · picked: pending · built: none yet`.

## Done when

Every picture has a verdict. For every proposal, each level is either drawn with every field or marked not worth drawing
with one line of why, followed by a pick. Every picture is labeled with what it is. Nothing outside `~/scratch/` changed.
The log line is written.
