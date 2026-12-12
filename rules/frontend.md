---
paths:
  - "**/*.{tsx,jsx,css,html,swift}"
  - "**/DESIGN.md"
---

# Frontend

The owner's UI rulebook for every UI surface: web app, dashboard, landing, desktop native, HTML mock. Every rule comes from the owner; the source and the owner's own words live in `~/.claude/docs/specs/2026-11-19-frontend-rules-rewrite.md` (section "Rule provenance"). A repo's `AGENTS.md` / `DESIGN.md` win where they say otherwise; a product's own colours, fonts and background live in its `DESIGN.md`.

Read this before drawing a new mock or file. Check each surface against the section it touches; before inviting the owner, walk section 9. Review of a finished mock or build: skill `kyant-ui-rules`.

## 1. Direction

- **Reference first, only to set the first frame.** No frame yet → ask the owner for a reference (app, screenshot, site), then render 2–3 directions that follow it and differ in layout, not only colour, on a mock with switches. Never build from adjectives alone. Later screens inherit the approved frame.
- **Who and what job, before drawing.** One line: who uses this screen and the one job it does. Missing → propose one and confirm.
- **The agent writes the numbers.** Before drawing, write a short plan: 4–6 named colours with hex, the role of each type style, a rough wireframe; reread it for generic defaults. The owner corrects by word or eye and is never asked for hex or type specs. Where `DESIGN.md` already fixes these, read them and plan only what it leaves open.
- **First glance is written down.** Write what the eye must hit first and second; that item is the largest or most contrasting thing on the screen.
- **Taste arrives as named avoids and named likes.** The owner says "tránh X" or likes a feature of a reference. Record each as one specific visible pattern tied to the element or screenshot it was said about (avoid: pill buttons, cream background; like: the empty space around the main figure), never as an adjective. Extend the list after the first render and keep it in the repo's `DESIGN.md`. Write "never" only for a hard ban.
- **Product taste stays in the repo.** Brand colour, font, light/dark and background come from `DESIGN.md`. None yet → ask; do not import another product's taste.

## 2. Scale and spacing

- **One scale per app.** Spacing, type size, control height, radius and icon size come from tokens; no hand-typed number on a screen. A repo without a scale gets a specimen sheet (type, spacing, controls in every state) the owner approves before any screen is drawn.
- **Fix one, fix all.** When the owner points at one spacing, size or style fault, search the whole app for the same fault, fix every site and report "changed N of M", naming each skipped site and why.
- **Leave defaults alone.** Never change letter-spacing, line-height, font size or weight nobody asked to change.
- **Airy, grouped by fill.** One idea per block, generous space; groups separate by a background step and spacing, not divider lines.

## 3. Text

- **Picture before words, for state and figures.** State and figures show as icon, dot, meter, ring or progress first; a word only where no icon is clear or a risk must be unmissable. Icon-only controls keep an accessible name and a tooltip.
- **Buttons drop their label only for icons everyone reads** (`+`, send, mic, search, close, settings). A control that changes mode, model or permission always shows icon + label, and a tooltip never stands in for that label. Why: users name an unfamiliar unlabeled icon right about a third of the time, and a tooltip needs a hover that touch does not have (owner, 2026-12-11; NN/g, UserTesting).
- **Placeholder is a hint, never the label.** Required information (what the field is, its format, a limit) sits outside the field; the grey text inside vanishes on the first keystroke.
- **Two text styles per card.** One prominent, one quiet; no bolded single number inside a quiet line.
- **The figure leads.** The key number (and its unit when the unit is the point) is larger and brighter than its label.
- **No em dash in product copy** (labels, toasts, errors, empty states, tooltips, release notes): use a period, comma, colon or parentheses. Code comments and the owner's own words are not copy.

## 4. Colour

- **Neutral by default.** Buttons, frames, tabs, chips and inactive items are neutral.
- **Colour has one of three jobs:** data, state, or the identity tone of a category. Never one hue for everything.
- **State icons are coloured:** green ok, orange warning, red critical; never a grey state icon.
- **Tones sit in one band.** Category tones share lightness and saturation, never collide with state colours, and are not loud; render them side by side on the real background first.

## 5. Controls and icons

- **Only the repo's controls.** Every button, input, select, toggle comes from the shared set; none yet → build it and get specimen approval. A UI library is fine, but its controls are reshaped (radius, padding, fill, structure), not only recoloured.
- **One real icon library.** One set, one stroke and weight, licence known. No emoji, no ASCII stand-ins (`>_`, plain arrows). Entities with a logo (agents, tools, providers) show the logo. A mock draws icons from the same library and notes the symbol name; a hand-drawn stand-in is labelled as one.
- **No AI-sparkle icon, no native tooltip.** Pick an icon for the action itself (a bot for agent work, a shield for an automatic mode), not `Sparkles` / `sparkles` / `auto_awesome`. Tooltips use the repo's styled component, never the native `title` attribute (except as the accessible name of `iframe`, `embed`).
- **Icons stand alone.** No permanent box or border around an icon; a small soft background only on hover of that icon; no stacked hover layers.
- **Focus ring only for the keyboard.** Buttons show a ring only on keyboard focus (`:focus-visible`), never on plain `:focus`; rows and menu items show keyboard focus as their hover fill; text inputs get a soft ring. Why: keyboard users must see where they are (WCAG 2.4.7), and a ring on `:focus` flashes on every mouse click (owner, 2026-12-12).
- **Every interactive element shows it:** pointer cursor, hover, active, disabled, loading when async. The hit area is the whole row and never smaller than 24×24px, even around a smaller icon (WCAG 2.2, 2.5.8). Charts show a tooltip on hover.
- **Decoration needs a job.** A border, frame, picture, button or label with no job is removed; remaining borders are faint and consistent.

## 6. Emphasis and layout

- **Active and primary are obvious; secondary stays quiet.** The active item and the primary action are found at a glance; cancel, secondary actions and inactive items never compete.
- **Layout does not move.** Regions have fixed or bounded sizes. Changing data, a long or short name, a warning, a reorder or a smaller window never shifts or overflows the layout. Transient messages go in a toast.
- **A narrow toolbar overflows by priority.** When a toolbar runs out of room, the least important controls move into a `…` menu first; the primary action (send, save) never does. Measure the toolbar's own container, not the window. (owner, 2026-12-11; SAP Fiori, Apple HIG)
- **Buttons stay put; they switch state.** A button whose action is sometimes unavailable keeps its place and goes disabled (with a tooltip saying why), then active; it does not appear and disappear. Why: a button that comes and goes moves its neighbours and leaves the user hunting for it. A press on a disabled button whose reason has a fix (a missing permission or licence) or is a wait on other work shows a toast naming the reason with the one action (`Grant Full Disk Access`, `Upgrade`, `Stop`); any other disabled button explains itself by tooltip only, so a dead press is never silent where something can be done and never noisy where nothing can. Escape: a per-row action that applies to only a few rows of a list (one row's `Update`) shows on those rows only; a control for a feature the device lacks entirely is absent. Doc only: nothing checks it.
- **Every state exists.** Each async element or list has pending (on the control that started it), empty, error, hover and done.
- **An empty screen has one next step.** When a pane has no data yet, its one primary action sits centered in that content pane (not the window), with one line saying what it creates. The same action also lives in its fixed home (toolbar or header) in every state; once data exists, the centered copy is gone and the pane shows content. Why: an empty screen has one thing to do, and a centered button over real data hides it. Doc only: nothing checks it.

## 7. Interaction

- **Primary actions are visible;** hover, tooltip and menus hold only secondary ones.
- **Stay in context.** Clicking an item opens its detail in place (popover, sheet); it never jumps to another page, reorders the list or starts work on selection.
- **Overlays close easily:** every modal and popover closes on outside click and Esc.
- **Every write can be undone.** A change to the user's data offers Undo; a destructive write that cannot be undone gets a confirmation naming the target and the consequence.
- **Drag is done fully or not at all.** Anything the user reorders or moves by drag gets: the item following the pointer with no lag, a visible drop line or gap, auto-scroll at the edges, Esc to cancel, Undo, and a non-drag path (a `Move to…` menu or shortcut). Why: a drag that lands in the wrong place breaks trust faster than no drag, and touch and keyboard users cannot drag. Doc only: nothing checks it.
- **Every way in has a way out.** A state the user can enter (snooze, hide, archive, close, mute) can be left, shows that it is on, and lists what is in it. A one-way door is a bug; when intended, say so and confirm it as a destructive write.

## 8. Data and motion

- **Form follows the question.** Choose each element's display from the question it answers; cards on one screen need not share one label + bar + number form.
- **Numbers come with a shape** (meter, ring or bar); the exact value can live in the tooltip, the meter itself stays visible (context used, quota). Hiding the whole meter behind a hover reads as the feature being gone.
- **A number shown is a number delivered.** A figure on a button or label comes from the same source as the real outcome, in the right direction (used vs remaining, promised vs actual), checked against real data, not a mock. Before a release, compare shipped features with the build.
- **Little, purposeful motion.** Smooth transitions, count-ups, filling bars; at most one big moment per surface; nothing loops while idle; no scroll-bound effect (pin, scrub, parallax) unless asked.

## 9. Process

### Mock

- **Start with section 1.** The mock brief names the job, the first and second visual priorities, one visible feature to carry from the reference, and any owner-named avoid. Reuse approved decisions; ask for missing inputs together.
- **Redesign from product truth.** Until directions render, use product facts, plain copy, limits, taste notes and explicitly retained elements. Do not open the old UI, its screenshots, visual specs or `DESIGN.md`; a mock kit may capture Before shots at the start, but nobody opens them until the directions render (checking a capture worked means its file size, not its pixels); missing context → ask per `rules/core/workflow.md` (Clarify before building). With a reference, draw one direction; without, at least three that differ in layout and storytelling. Then inspect the old page once and discard any direction that repeats its frame.
- **One shell.** Copy `~/.claude/templates/mock-shell.html` (v2: top bar, Fit, Reference compare), replace both `MOCK` demo blocks, recommended preset first and complete. Declare `reference`, `firstGlance` and `notShown` (each entry "thing → intended behaviour"); keep data (long, empty, one, many, huge) on its own axis, apart from task states. Switches only for what the owner must choose or compare; other states go in `notShown`. Stay under the checker's combination limit instead of dropping a platform the mock was asked to cover. Put this rule in every brief that asks a subagent for a mock.
- **A refinement starts from the real app.** For a refinement (not a redesign), before drawing: screenshot the current surface in the real app across the matrix the mock will show (platform, window size, light and dark); that is the Before. Read tokens from the code with a script, never by hand, and use the app's real icon set and logos. A stand-in is labelled in the mock and listed in the report. A repo with a mock kit (SpaceVibe: `.claude/skills/verify/mock-kit/`) uses it for the instance, tokens, icons, Before shots, the build and the measuring; do not write new scripts for them, read its app-facts list before drawing, and keep the mock's sources beside it in the repo (SpaceVibe: `specs/<mock>/src/`), never in `/tmp`. Why: hand-copied tokens, stand-in icons and a Before shot last, under other conditions, made the 2026-12-11 onboarding mock look worse than the app it replaced (owner, 2026-12-11; Impeccable's rule to anchor an established world on a real screenshot). Rebuilding those assets took most of the first onboarding mock's 72 minutes; a mock reusing them took about 9.5 (2026-12-12).
- **Compare the renders.** Same representative content and window size for every direction. Hide the bar (`H`) or open `?capture=1`, view each beside its reference (`R`), say what the eye hits first and second, and revise until that order serves the job. Before and after compare at 1:1 scale (side by side at the wide size, or a toggle), never one side shrunk.
- **Judge it as the shipped screen.** At every window size, the job reads from the render alone: one lead element, the rest quiet, text at reading size, no empty half of the window, and the primary button does not jump between steps. "It renders without clipping" is not this check.
- **Cover or declare every page × state.** One or two screens → draw all states; one area → draw the states that change layout, shared blocks and the paths between screens; the whole app → one full page per layout kind plus the main state of the rest, with a page × state map. Every undrawn state or interaction goes in `notShown` with its intended behaviour; lines nobody decided go in "Inferred, not decided". Motion, hover, focus, keyboard and system dialogs may be declared instead of drawn.
- **Declare what a redesign keeps.** A mock that replaces an existing screen sets `replaces: { screen, kept, dropped }`, listing every control of the old screen; a dropped one needs "→ owner OK YYYY-MM-DD" or "→ hỏi". Why: the 2026-12-12 Settings mock silently dropped drag reorder, account details and refresh, and a later review called it worse than the app. Checked by `check-mock-render.mjs` (the field must exist and be well formed); whether the list is complete is the Inventory angle of `mock-review`.
- **Verify before showing.** Run `~/.claude/scripts/check-mock-shell.sh <mock.html>`: it renders every axis combination and lints the mock's CSS (`check-mock-css.mjs`: hex colours, hand-typed radii, off-scale spacing and accent fills on large regions fail; an exception needs `/* mock-lint: allow <reason> */`, and a DESIGN.md break still needs the owner's named exception). Then screenshot with `?capture=1` once `<html data-ready>` is set, try worst-case data at the compact size, and fix clipping, shifts and rulebook failures.
- **Self-check before the first review.** Before calling a reviewer, walk the owner's request or complaint point by point against the render, measure the compact size with worst-case data (nothing clipped, rows at their token height, one right edge), check the primary button keeps its width and place across steps and states, and check every empty state has one next step. Why: on the 2026-12-12 agents mock, four of the five round-one blockers were these checks, and the review round was the slowest step. Doc only: nothing checks it.
- **One fresh review, after the last change.** Run `mock-review` and `kyant-ui-rules` on the final render; a fix round that changes layout or adds a view gets a new review. At most two review rounds: only blocking findings are fixed inside a round; nits and new ideas go to a list in the report. Still blocked after round two → stop and show the owner with the open blockers named. A mock does not propose engine changes (logic, data flow); those wait for the spec. Why: on 2026-12-11 an uncapped loop ran five rounds and about 42 minutes, every fix surfacing new findings. Give `mock-review` the render, the taste brief and the reference: hierarchy, flow, real icons, shared blocks, computable figures, labelled illustrations; every settled decision traces to a spec line.
- **A design-rule break stays blocking.** A review finding that breaks a "Don't" in the repo's `DESIGN.md`, or a rule in sections 4–6 here, is blocking: neither the reviewer nor the agent that drew the mock may downgrade it to a nit or to "owner decision". Only the owner can waive it, by a named exception written into `DESIGN.md`. Why: on 2026-12-12 two reviews flagged the onboarding's accent switches, both were downgraded, and they shipped. Doc only: nothing checks it.
- **Whole-app mocks:** compare the owner's real window beside the mock, per page and look.
- **One choice.** Open the recommended preset and name the visible trade-off. After the owner picks, remove the options not picked.
- **Two gates.** *Ready to view* = every rule above passed, and every finding a reviewer marked "owner decision" was asked in one `AskUserQuestion` round and answered (a finding neither fixed nor asked is listed in the report); only then show the owner. *Ready to build* also needs: every option chosen and the unpicked ones removed; every "Inferred, not decided" line approved or dropped; each block mapped to an existing component or token, or named as new with the reason; every figure and state traced to a real data source; final copy for every state; a spec with `## Decisions` and acceptance checks (tests, the repo's check command, a runtime screenshot beside the mock per step × theme × window size); and one fresh review of the chosen version. A mock that is not ready to build is not handed to a build. (owner, 2026-12-11)
### Build

- **Hit every surface.** Before calling UI work done, walk the repo's surfaces and say which applied and what was checked: every entry point to the feature (main view, settings, menu or command palette, shortcut), each client or window size, light and dark, each data or connection mode (local, remote, empty, many), reverse states, translated copy, and docs that now describe it wrongly.
- **Break it before inviting.** Feed worst-case data to the built UI and fix what breaks before the owner looks.
- **Check in the owner's runtime.** Stop older instances, run the owner's own dev command on the checkout they use (not a stray worktree or preview), screenshot each changed surface beside the mock or reference, and report per surface what changed and what did not. Launch with `/run`; the owner types `/verify` for their own pass. Manual steps only where `/run` cannot reach (native windows).
- **Open it yourself.** A turn that leaves a mock, image, PDF or screenshot for the owner ends by opening it after the last edit, with the preset or page to look at (HTML: `~/.claude/scripts/open-in-browser.sh <path|url>`, the default browser, never a named one; images and PDF: `open -a Preview <path>`; a dev-server URL only after the port answers). Several files → open the main one. Skip when nobody is at the machine (`claude -p`, subagents, night shift): put the path in the result.
- **Change exactly what was named.** Edit the element and aspect the owner named; when several match, name the one you change first. A "redesign" changes structure, not only position or colour.
- **Ship, then look.** A UI change ships with no eye approval once its checks pass (continuous shipping, owner 2026-12-04); the owner looks at it on main or in the next release, and fixes ship after. The direction of a new surface or redesign is still picked once on a mock before code.

### Replacing a surface behind a switch

Replacing an existing surface or flow (redesign, rebuild, framework migration): build it on main, region by region, behind a switch that is off outside dev builds, so the old version stays the default. Extract blocks several regions share into one set on main first; no track writes its own copy. A region cuts over once it is built and break-tested against the reference, and that change deletes the old version and its switch. Exception: a replacement that fits one reviewable PR needs no switch; a long-lived branch only when the owner asks.
