---
paths:
  - "**/*.{tsx,jsx,css,html,swift}"
  - "**/DESIGN.md"
---

# Frontend

## Design authority

Read relevant AGENTS.md, PRODUCT.md and DESIGN.md. Start from the users, job, capabilities and constraints. For visual choices use this order:

1. Explicit project design decisions in scope.
2. Consistent patterns on comparable project surfaces.
3. Only for unresolved details, read `../rules-on-demand/visual-defaults.md` and apply temporarily.

Treat extracted implementation as evidence. Never label a fallback or inference as owner-approved. Keep brand, tokens, density, component recipes, interaction patterns and approved exceptions in DESIGN.md. Use the instruction quality criteria in docs.md for durable decisions. Reuse existing documentation or extraction skills. Never import another product's identity without approval.

## Direction and scope

- Identify the primary action and first two visual priorities. Inspect real tokens, shared controls, icons, assets and available data.
- Small changes preserving layout and flow may proceed directly. Keep the current product as baseline and verify the rendered change.
- New surfaces, redesigns and substantial structural changes require a mock and owner direction before implementation. For a first screen or redesign, present one direction with a clear reference, otherwise three structurally distinct layouts. Later screens inherit approved direction.
- Change only the named element and aspect. Report similar issues elsewhere. Ask before a shared change affects other surfaces outside scope.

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

Run mock-review then kyant-ui-rules on final renders. Limit correction loops to two rounds before reporting blockers. A project preference overrides conflicting global taste. Functional defects and explicit project prohibitions remain blocking.

Ready to view requires all applicable checks passing. Ready to build also requires the selected direction, resolved choices, final copy, actual component and data mappings, acceptance criteria in the spec and fresh review of the selected version.

## Build verification

Exercise relevant entry points, sizes, themes, data modes, locales, interactions and reverse paths. Compare the rendered result with the approved reference. Run layout-check.mjs with worst-case data and resolve failures. For mock-backed work run mock-parity.mjs where supported using matching size, theme and data. Investigate deviations and document accepted reasons. Use manual native checks where necessary. Report missing verification.

For replacements larger than one reviewable PR, ship regions behind a dev-only switch. Share common blocks first. Cut over after break-testing against the reference and remove each replaced path and switch. Long-lived branches require a request.

Follow global shipping after required checks pass. Owner acceptance is separate.
