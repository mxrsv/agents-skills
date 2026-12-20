---
paths:
  - "**/AGENTS.md"
  - "**/PRODUCT.md"
  - "**/DESIGN.md"
  - "**/README.md"
  - "**/CHANGELOG.md"
  - "**/SKILL.md"
  - "**/rules/**/*.md"
  - "docs/**"
---

# Documentation and instruction quality

Document what readers could easily misunderstand from code alone. Search existing sources first. Keep one authoritative source per decision. Use only relevant documents and omit empty sections.

## Responsibilities

| Document | Owns |
| --- | --- |
| AGENTS.md | Navigation, commands, engineering constraints, decisions and verification. Create only during repository setup or on explicit request. Otherwise use available docs and code. |
| PRODUCT.md | Purpose, audience, jobs, priorities, boundaries, terminology, voice and evidence. |
| DESIGN.md | Visual direction, tokens, component recipes, layout, interactions, examples, exceptions and verification. |
| README.md and CHANGELOG.md | Setup, usage and user-visible release history respectively. |
| SKILL.md | Activation, prerequisites, procedure, exceptions and completion criteria. |

Reserve repository CLAUDE.md for Claude-specific needs. Avoid redundant imports. Respect explicit repository languages. Use absolute YYYY-MM-DD dates.

## Instruction quality

Each rule expresses one decision. Establish When (conditions) and Do (expected behavior). Add relevant dimensions:

- Don't: the meaningful mistake to prevent.
- Why: non-obvious reasoning or failure.
- Source: decision or evidence when provenance matters.
- Verify: method and passing condition when evaluable.

Distinguish mandatory requirements, overridable defaults and guidance. Separate owner-approved decisions, observed implementation, inferred patterns and proposals. Never invent evidence or promote isolated feedback to policy. Preserve scoped exceptions.

Prefer tables for independent decisions, numbered procedures, examples for difficult concepts and prose for context. Six columns are optional.

## Structure and specs

Under docs/ use user/ for usage, internals/ for architecture, module boundaries and traps (entry overview.md), operations/ for maintenance and recovery, specs/ for task records. Root docs pages are README.md and existing DESIGN-LANGUAGE.md where applicable. Ask before adding other directories. PIPELINE.lock conventions override layout and spec naming within their scope and grant no service permissions.

Follow workflow.md for creation criteria. Search active specs and legacy plans before starting docs/specs/YYYY-MM-DD-<slug>.md from ~/.claude/templates/spec.template.md. Keep one original path per scope, including cross-repo work. Move active legacy progress into its spec and mark the plan historical.

Restate intent before recording confirmed Decisions in English. Keep inferred choices separate. Maintain requirements, acceptance criteria, build order and Status (next action, checkout, branch, PR, work remaining, checks and blockers). Freeze after acceptance or explicit supersession with dates and implementation references. Preserve history. Keep temporary evidence in scratch.

## Maintenance

- Update the owning document when an approved decision or described behavior changes. Update affected skills, templates, verification and relative source links together. Review existing README and CHANGELOG for public changes.
- Fix in-scope drift in living docs. Report other drift with file and line. Return reviews in chat unless directed elsewhere. Respect read-only scope and use external trackers only on request.
- Before relevant commits run `bash ~/.claude/scripts/docs-anchors.sh <repo>`. Resolve introduced failures. Check active spec links separately. Run docs-drift before releases and resolve findings in scope.
- Use write-rule for global instructions. Identify replaced rules, preserve safeguards and check dependencies, generated copies and representative scenarios. Target 1,500 always-loaded words where practical. Measure each runtime separately and preserve essential behavior.
