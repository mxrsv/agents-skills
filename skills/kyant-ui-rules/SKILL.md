---
name: kyant-ui-rules
description: Review a UI mock or built UI against the owner's rulebook in `~/.claude/rules/frontend.md`, section by section, and report each broken rule with evidence and the fix. Use when the owner asks to check, review or audit a UI against the rules, before inviting the owner to look at a mock or build, or when a repo has no path-scoped rules loaded. The rules themselves live in `rules/frontend.md`; this skill is only the review.
---

# kyant-ui-rules (review)

1. Read `~/.claude/rules/frontend.md`, relevant repository instructions, PRODUCT.md, DESIGN.md and approved references. Resolve each visual choice in the order specified under Design authority. Label observations and assumptions.
2. List the relevant surfaces, states, themes, sizes and paths. Compare rendered outcomes at matching settings. Evaluate the universal requirements and applicable project rules for each.
3. Report pass, fail, unverified or inapplicable with evidence. A failure identifies the element, applicable requirement, screenshot or source location and smallest scoped fix. Optional global taste never blocks an explicit project decision.
4. For mocks verify the mock-review steps. For builds verify the affected interactions, layout and applicable parity evidence. Small refinements without a mock use the existing product as baseline.
5. Report blockers first. Keep reviews read-only. For authorized fixes respect shared-component boundaries and report similar issues separately.

Mock review by a fresh agent is skill `mock-review`; a built feature is `build-review`; both start from the same file.
