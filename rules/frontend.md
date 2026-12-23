---
paths:
  - "**/*.{tsx,jsx,css,html,swift}"
  - "**/DESIGN.md"
---

# Frontend

## Design authority

Start from the users, job, capabilities and constraints. For visual choices use this order:

1. Explicit project design decisions in scope.
2. Consistent patterns on comparable project surfaces.
3. Only for unresolved details, read `../rules-on-demand/visual-defaults.md` and apply temporarily.

Treat extracted implementation as evidence. Never label a fallback or inference as owner-approved. Keep brand, tokens, density, component recipes, interaction patterns and approved exceptions in DESIGN.md. Never import another product's identity without approval.

## Direction and scope

- Identify the primary action and first two visual priorities. Inspect real tokens, shared controls, icons, assets and available data.
- Small changes preserving layout and flow may proceed directly.
- New surfaces, redesigns and substantial structural changes require a mock and owner direction before implementation. For a first screen or redesign, present one direction with a clear reference, otherwise three structurally distinct layouts. Later screens inherit approved direction.
- Add nothing that does not support the primary task. Keep secondary detail off the main path unless needed for understanding or discovery.
- Change only the named element and aspect. Ask before a shared change affects other surfaces outside scope.

## Universal requirements

Visual preferences cannot waive usability, accessibility, data integrity or layout stability.

- Reuse shared components, tokens and licensed icons. Choose sizes by role. Preserve visible primary actions and recognizable active states.
- Provide accessible names, meaningful labels, visible keyboard focus and usable targets. Support platform inputs and reduced motion. Never rely on placeholder text, hover or color alone for essential information. Show labels for unfamiliar modes and permissions.
- Cover loading, empty, error, disabled, hover and completed states where applicable. Explain unavailable actions and offer recovery. Keep controls stable as availability changes.
- Prevent unintended clipping, overflow, overlap and shifts with long or translated text, changing data and narrow containers. Collapse lower priority actions first.
- Protect unsaved work. Offer undo or explicit confirmation naming irreversible consequences. Allow safe dismissal, reversal of temporary states and non-drag alternatives. Support drag feedback, edge scrolling, cancel and recovery.
- Trace figures to actual outcomes. Check direction, units and samples. Preserve approved copy conventions. Avoid em dashes in product copy.

## Mock review

Follow mock-review for preparation, shell, state coverage, inventory, independent review, stamp, comparison and presentation. Use real assets and representative data. Expose assumptions, unmapped behavior and intentional departures. Obtain approval before dropping capabilities.

Run mock-review then kyant-ui-rules on final renders. Report blockers after two correction rounds. Functional defects and explicit project prohibitions remain blocking.

Ready to view requires all applicable checks passing. Ready to build also requires the selected direction, resolved choices, final copy, actual component and data mappings, acceptance criteria in the spec and fresh review of the selected version.

## Build verification

After building, capture affected screens and states, inspect the images and fix visible faults. Recapture whenever a fix changes visible UI, not otherwise. Only then report findings. Repository limits win. Use `$PLAYWRIGHT_DIR`; never install browser tools. If capture is impossible, report `not checked`.

- **Small change:** compare before and after at affected sizes and themes; on web, run `~/.claude/scripts/layout-check.mjs`.
- **Larger change:** also exercise entry points, data modes, locales, interactions and reverse paths. Run layout-check.mjs with worst-case data, and mock-parity.mjs for mock-backed work. Resolve or explain approved-reference deviations.

For replacements larger than one reviewable PR, ship regions behind a dev-only switch. Share common blocks first. Cut over after break-testing against the reference and remove each replaced path and switch. Long-lived branches require a request.

The owner judges taste.
