> Global standard: ~/.claude v{{YYYY-MM-DD}} — stamp the global standard's date when generating this file; update it when syncing to a newer standard.

# {{Project name}}

{{One-liner: what the project does}}. Stack: {{Next.js 15 / Node 22 / Tauri 2 / ...}}.

## Map

{{≤15 bullets, links only, verified against the repo. Only what an agent cannot find quickly or would get wrong:}}

- {{Task → doc to read first, e.g. "Change a screen → [docs/DESIGN-LANGUAGE.md](docs/DESIGN-LANGUAGE.md)"}}
- {{Which repo owns what, when sibling repos exist}}
- {{Main code areas, 3–5 directories}}
- {{Done check: the build/test/verify command}}
- {{Traps → [docs/internals/traps.md](docs/internals/traps.md)}}
- {{Active specs and their `## Status` → [docs/specs/](docs/specs/)}}

## Common commands

| Command              | Purpose                    |
| -------------------- | -------------------------- |
| `{{pnpm dev}}`       | {{dev server, which port}} |
| `{{pnpm test}}`      | {{unit tests}}             |
| `{{pnpm typecheck}}` | {{tsc --noEmit}}           |
| `{{pnpm build}}`     | {{production build}}       |

## Verification

Agents verify their own changes with the repo skill `.claude/skills/verify/` (built from `~/.claude/templates/verify-skill.template.md`): boot, drive the main flows in the background, report evidence. {{Delete this section only if the repo has nothing to run (a docs-only repo).}}

## Directory structure

```
{{actual directory tree — only the branches agents touch often, with a one-line note per branch}}
```

Locations that differ from the `~/.claude/templates/project-structure.md` standard (record only the DIFFERENCES):

- {{file type}} → `{{path}}` — {{one-line reason}}

## Documentation

Most code changes need no documentation change; agents and maintainers can read the code.
The index is [docs/README.md](docs/README.md) `current`.

- `docs/internals/` holds architectural decisions and their reasons, constraints that span
  modules, and traps that are hard to discover from the source. Before adding a paragraph,
  ask what a maintainer would get wrong without it. If reading the relevant code answers the
  question, leave it out.
- `docs/user/` helps users accomplish tasks, in the voice of the shipped product, with no
  implementation detail and no contributor tooling. Update the feature's section when how to
  use it changes; a UI tweak needs no entry and a new control needs no page.
- `docs/operations/` is the maintainer runbook: setup, release, debugging. Every page under
  `internals/` and `operations/` opens with the "For maintainers" callout.
- Do not write file catalogs, field or method enumerations, control-flow narration, or
  appended PR summaries. Types, tests and code already record the implementation. When a
  documented decision changes, rewrite or remove the text; never append a second account of
  the new behaviour. Keep a local explanation in a code comment; use an internal page only
  when the reasoning crosses boundaries.
- Specs in `docs/specs/` own requirements, decisions, acceptance criteria and a short
  `## Status` for handoff. No plan files; legacy `docs/plans/` stays as history.
  Small work needs no spec. Reviews stay in chat or an explicitly requested PR; raw
  research artifacts stay in scratchpad. No external tracker is required.

{{Delete the tiers the repo does not have (a CLI repo has no user/ …). This section does NOT name the tracker tool — choosing the tool is the user's call, and the global docs rules already cover it.}}

## Repo-specific rules (R-rules — only the delta from the global standard)

- **R1.** {{rule that applies only to this repo, e.g.: NEVER run bare `prisma migrate dev` — use `pnpm migrate:dev`}}
- **R2.** {{...}}

## Known traps

- {{trap 1 — symptom, cause, related file/command}}

## Language

- Global default: English for every artifact (`~/.claude/rules/core/communication.md`). Record here only a doc or locale the owner explicitly approved in another language; otherwise delete this section.
