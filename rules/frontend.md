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

- **Brief first.** Section 1's brief: the job, the first and second visual priority, one feature carried from the reference, owner-named avoids. Ask for missing inputs together.
- **Redesign from product truth.** Draw from product facts, copy, limits and taste, not the old UI: Before shots may be captured early, but nobody opens them until the directions render. With a reference, one direction; without, at least three that differ in layout. Then drop any direction that repeats the old page's frame.
- **Refinement from the real app.** First, Before shots of the current surface across the mock's matrix; tokens read by script; the app's real icons and logos; stand-ins labelled. A repo mock kit (SpaceVibe: `.claude/skills/verify/mock-kit/`) does the instance, tokens, icons, Before shots, build and measuring; the sources stay beside the mock (`specs/<mock>/src/`). Why: hand-copied assets made the 2026-12-11 onboarding mock worse than the app it replaced.
- **One shell.** Copy `~/.claude/templates/mock-shell.html`; its header lists the `MOCK` fields. Data on its own axis; switches only for what the owner must choose or compare. Put this rule in every mock brief to a subagent.
- **Guesses.** Mock stage: every guess is visible, as a switch or a "Tự chốt" line. Ask first only for dropping a feature, changing structure or flow (show 2-3 directions on the mock), or when the repo has no `DESIGN.md` or the mock conflicts with it. Build stage: no guessing; anything the mock and `DESIGN.md` do not cover is asked in one batch.
- **Cover every page × state.** One or two screens → all states; an area → the states that change layout and the paths between screens; the whole app → one page per layout kind and a page × state map. Undrawn states, motion, hover and keyboard go in `notShown`.
- **Judge it as the shipped screen.** Before and After at 1:1, the owner's real window beside a whole-app mock. At every size the job reads from the render alone: one lead element, reading-size text, a primary button that keeps its place. Before the first review, walk the owner's request point by point.
- **Machine checks:**
  - `layout-check.mjs <mock>`: overflow, clipping, overlap and shift at the compact size over every data value.
  - `check-mock-shell.sh <mock>`: shell, declaration (a redesign sets `replaces` with `departsFrom` and `map`), every axis combination, CSS lint, and for a redesign `mock-inventory.mjs` against `inventory-old.json` taken from the running old screen.
  - `mock-stamp.sh <mock>` after a passing review; `--check` fails once the mock or its `src/` changes.
  - `mock-gate.mjs <mock>`: another model judges a redesign against Before ("worse" blocks) or a new screen against `MOCK.siblings` ("differs" blocks; `MOCK.covers` must map every spec requirement and state).
  - `open-in-browser.sh` refuses a mock until all three pass. Show mocks only through it.
- **Review.** `mock-review`, then `kyant-ui-rules`, on the final render; at most two rounds, only blockers fixed inside a round; still blocked → show the owner with the blockers named. A break of a `DESIGN.md` "Don't" or of sections 4–6 stays blocking; only the owner waives it, in `DESIGN.md`. A mock proposes no engine changes. Why: on 2026-12-11 an uncapped loop ran five rounds; on 2026-12-12 two downgraded findings shipped.
- **One choice.** Open the recommended preset and name the trade-off; after the pick, remove the rest.
- **Two gates.** *Ready to view*: everything above passed, and every "owner decision" finding was asked in one round. *Ready to build* adds: options chosen and the rest removed; inferred lines approved or dropped; each block mapped to a component or token; figures traced to real data; final copy; a spec with `## Decisions` and acceptance checks; one fresh review of the chosen version. (owner, 2026-12-11)
### Build

- **Hit every surface.** Before calling UI work done, walk the repo's surfaces and say which applied and what was checked: every entry point to the feature (main view, settings, menu or command palette, shortcut), each client or window size, light and dark, each data or connection mode (local, remote, empty, many), reverse states, translated copy, and docs that now describe it wrongly.
- **Break it before inviting.** `layout-check.mjs <url> --steps <steps>` with worst-case data; fix what it finds before the owner looks.
- **Match the approved mock.** On the owner's own dev command and checkout (`/run`, older instances stopped; the owner types `/verify`), run `mock-parity.mjs specs/<mock>/parity.json` and report its drift per surface; a deviation passes only with a written reason. Native windows: manual.
- **Open it yourself.** A turn that leaves a mock, image, PDF or screenshot for the owner ends by opening it after the last edit, with the preset or page to look at (HTML: `~/.claude/scripts/open-in-browser.sh <path|url>`, the default browser, never a named one; images and PDF: `open -a Preview <path>`; a dev-server URL only after the port answers). Several files → open the main one. Skip when nobody is at the machine (`claude -p`, subagents, night shift): put the path in the result.
- **Change exactly what was named.** Edit the element and aspect the owner named; when several match, name the one you change first. A "redesign" changes structure, not only position or colour.
- **Ship, then look.** A UI change ships with no eye approval once its checks pass (continuous shipping, owner 2026-12-04); the owner looks at it on main or in the next release, and fixes ship after. The direction of a new surface or redesign is still picked once on a mock before code.

### Replacing a surface behind a switch

Replacing an existing surface or flow (redesign, rebuild, framework migration): build it on main, region by region, behind a switch that is off outside dev builds, so the old version stays the default. Extract blocks several regions share into one set on main first; no track writes its own copy. A region cuts over once it is built and break-tested against the reference, and that change deletes the old version and its switch. Exception: a replacement that fits one reviewable PR needs no switch; a long-lived branch only when the owner asks.
