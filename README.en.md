<p align="center">
  <img src="assets/banner.jpg" alt="Kyant — agents-skills · vibe coding" width="100%">
</p>

How rules load in a session:

```mermaid
flowchart TD
    S([Claude Code session]) --> A["CLAUDE.md<br/>private owner policy · Git · navigation"]
    S --> O["output-styles/<br/>reply voice, length, format"]
    S --> C["rules/workflow.md<br/>always loaded"]
    S --> T{"Which file is touched?"}
    T -- "UI files (*.tsx, *.css, …)" --> Q["rules/frontend.md"]
    T -- "docs and instructions" --> D["rules/docs.md"]
    T -- "GitHub Actions" --> GH["rules/github-actions.md"]
    S --> K["skills/<br/>loaded when a task matches"]
    S --> AG["agents/<br/>subagents on demand"]
    WR["Write"] --> H["hooks/file-guard.sh<br/>warns on junk names / oversized files"]
    subgraph CX["Codex / Cursor / Antigravity"]
        G["scripts/render-agent-rules.sh<br/>run by the git post-commit hook"] --> X["~/.codex/AGENTS.md"]
        G --> GM["~/.gemini/GEMINI.md"]
        L["~/.agents/skills"]
    end
    subgraph CL["Cloud session (claude.ai/code)"]
        SS["Environment setup script"] --> CM["~/.claude/CLAUDE.md in the VM"]
    end
    A & C & D --> G
    G -- "--cloud" --> SS
    K -- symlink --> L
```

How a task moves through the workflow:

```mermaid
flowchart TD
    R([Task]) --> B{"Bug?"}
    B -- "yes" --> DB["diagnosing-bugs<br/>evidence before the fix"]
    B -- "no" --> TH{"Spec threshold?"}
    TH -- "ambiguous · architecture · asked" --> SP["Spec<br/>docs/specs/"]
    TH -- "clear task" --> I["Implement in scope<br/>git status first"]
    DB --> I
    SP --> I
    I --> UI{"UI change?"}
    UI -- "yes" --> IM["kyant-ui-rules + screenshot<br/>user approves by eye"]
    UI -- "no" --> RC["/code-review"]
    IM --> RC
    RC --> V["Verify<br/>test · typecheck · build"]
    V --> C["git commit -- paths"]
    C --> P(["push · merge · release<br/>after the user approves"])
```

<h1 align="center">agents-skills</h1>

<p align="center">
  <strong>Kyant</strong> toolkit — custom agents, skills, rules &amp; templates for
  <a href="https://claude.com/claude-code">Claude Code</a> and
  <a href="https://github.com/openai/codex">Codex</a>, built from daily livestream use.
</p>

<p align="center">
  <a href="https://www.youtube.com/@kyant_official"><img src="https://img.shields.io/badge/YouTube-@kyant__official-FF0000?style=flat-square&logo=youtube&logoColor=white" alt="YouTube"></a>
  <a href="https://x.com/kyant_vn"><img src="https://img.shields.io/badge/X-@kyant__vn-111827?style=flat-square&logo=x&logoColor=white" alt="X"></a>
  <a href="#quick-start"><img src="https://img.shields.io/badge/install-npx-0d9488?style=flat-square" alt="npx install"></a>
  <a href="https://claude.com/claude-code"><img src="https://img.shields.io/badge/Claude_Code-ready-d97706?style=flat-square" alt="Claude Code"></a>
  <a href="https://github.com/openai/codex"><img src="https://img.shields.io/badge/Codex-ready-2563eb?style=flat-square" alt="Codex"></a>
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#usage">CLI install</a> ·
  <a href="#agents">Agents</a> ·
  <a href="#skills">Skills</a> ·
  <a href="#claudemd-template">Template</a>
</p>

---

Part of the **Kyant** channel system (live vibe coding). No sessions, memory, or secrets are published (see [`.gitignore`](.gitignore)).

## Quick start

```bash
npx github:mxrsv/agents-skills install
```

Common one-liners:

```bash
npx github:mxrsv/agents-skills install --all
npx github:mxrsv/agents-skills install --skill brainstorm --agent planner
npx github:mxrsv/agents-skills list
```

## Usage

### CLI install (recommended)

No clone needed:

```bash
npx github:mxrsv/agents-skills
npx github:mxrsv/agents-skills install
```

Interactive flow:

1. Choose what to install — everything, skills/agents/rules, or pick items (`1 3 5`, `1-4`, or `a`)
2. Platform — **Claude Code**, **Codex**, or **both**
3. Target — global (`~/.claude` / `~/.codex`) or local (`./.claude` / `./.codex`)
4. Skip or overwrite existing files
5. Confirm

```
════════════════════════════════════════
 agents-skills installer
════════════════════════════════════════
   1) Everything (skills + agents + commands + rules)
   2) All skills
   3) All agents
   4) All commands
   5) All rules
   6) Pick specific skills…
   …

════════════════════════════════════════
 Platform
════════════════════════════════════════
   1) Claude Code  (~/.claude)
   2) Codex        (~/.codex)
   3) Both
```

Codex notes:

- Slash-commands install into `prompts/` (not `commands/`).
- Installing frontend.md also supplies visual defaults next to the rules directory if missing. Existing local defaults survive updates and removal.
- Agents are skipped on Codex; skills, commands, and rules still install.

Non-interactive:

```bash
npx github:mxrsv/agents-skills install --all
npx github:mxrsv/agents-skills install --skills
npx github:mxrsv/agents-skills install --skill brainstorm --agent planner
npx github:mxrsv/agents-skills install --local --all
npx github:mxrsv/agents-skills install --codex --skills --commands
npx github:mxrsv/agents-skills install --both --skill brainstorm
npx github:mxrsv/agents-skills list
```

Clone once (no `npx` re-fetch):

```bash
git clone https://github.com/mxrsv/agents-skills.git
cd agents-skills
./bin/agents-skills install
```

### Manual copy

```bash
git clone https://github.com/mxrsv/agents-skills.git
cp -r agents-skills/agents   ~/.claude/agents
cp -r agents-skills/skills   ~/.claude/skills
cp -r agents-skills/commands ~/.claude/commands
cp -r agents-skills/rules    ~/.claude/rules
mkdir -p ~/.claude/rules-on-demand
cp -n agents-skills/rules-on-demand/visual-defaults.md ~/.claude/rules-on-demand/
```

Claude Code discovers agents (`Agent` tool) and skills (`Skill` tool) from each file’s frontmatter `description` — no extra config.

## Structure

| Path                       | Role                                                    |
| -------------------------- | ------------------------------------------------------- |
| [`agents/`](agents/)       | Specialized subagents (review, research, docs)          |
| [`skills/`](skills/)       | Skills — source of truth; symlinked into `~/.agents/skills` for Codex / Cursor |
| [`rules/`](rules/)         | Always-loaded + path-scoped rules                       |
| [`templates/`](templates/) | Spec, mock, verification and runtime templates |
| [`hooks/`](hooks/)         | File-guard (junk names, oversized files)                |
| [`assets/`](assets/)       | README media                                            |

## Agents

Claude Code discovers these via the `Agent` tool (frontmatter `description`). Codex has no per-file subagent mechanism — agents are skipped on the Codex target.

### Agents

| Agent | Description |
| :- | :- |
| [`code-reviewer`](agents/code-reviewer.md) | Severity-ranked diff review (CRITICAL / HIGH / MEDIUM / LOW); loads a checklist per file type |
| [`read-only-reviewer`](agents/read-only-reviewer.md) | Fresh, read-only eyes on a mock, a built feature or a codebase, driven by a brief |
| [`Explore`](agents/explore.md) | Overrides built-in Explore: read-only codebase search on Haiku (`effort: high`) to cut cost |
| [`analyst`](agents/analyst.md) | Research, market/competitive analysis, brainstorming facilitation; returns drafts as text for review |
| [`doc-updater`](agents/doc-updater.md) | Keeps living docs (`README`, `CHANGELOG`, `docs/`) in line with code |

### Review checklists (skills)

The two reviewers load these through `skills:` or the Skill tool; they are not user-invocable.

| Skill | Description |
| :- | :- |
| [`review-typescript`](skills/review-typescript/SKILL.md) | Deep TypeScript/JS: types, async correctness, security |
| [`review-react`](skills/review-react/SKILL.md) | Deep React/JSX: hooks, render performance, a11y |
| [`review-database`](skills/review-database/SKILL.md) | PostgreSQL: query optimization, schema, Supabase practices |
| [`review-security-checklist`](skills/review-security-checklist/SKILL.md) | OWASP Top 10, secrets, injection, SSRF (finished code; while writing, use `security-review`) |
| [`review-silent-failures`](skills/review-silent-failures/SKILL.md) | Swallowed errors, bad fallbacks, missing error propagation |
| [`review-swift`](skills/review-swift/SKILL.md) | Deep Swift: concurrency, ARC, value semantics, protocols |
| [`review-go`](skills/review-go/SKILL.md) | Deep Go: error handling, goroutines, idioms |
| [`review-rust`](skills/review-rust/SKILL.md) | Deep Rust: ownership, lifetimes, `unsafe`, error handling |
| [`review-type-design`](skills/review-type-design/SKILL.md) | Grades types: are illegal states blocked (encapsulation, invariants, enforcement) |

## Skills

### Discovery & planning

Under the [documentation rules](rules/docs.md), the conversation supplies goals and approvals. Specs in `docs/specs/YYYY-MM-DD-<slug>.md` own requirements, acceptance criteria, owner decisions and a `## Status` for handoff; there are no plan files, and the approach lives in plan mode or the chat. No issue key or external tracker is required. Specs whose full scope is accepted remain as historical records; durable knowledge belongs in living docs. Small, clear tasks do not need a spec.

| Skill                                                                               | Description                                                  |
| ----------------------------------------------------------------------------------- | ------------------------------------------------------------ |
| [`brainstorm`](skills/brainstorm/SKILL.md)                                          | Before building — clarify, compare approaches, lock the spec |
| [`research`](skills/research/SKILL.md) | Background agent checks primary sources, writes cited findings to a Markdown file |
| [`interview-me`](skills/interview-me/SKILL.md)                                      | One-question-at-a-time interview to extract real intent      |
| [`kyant-intent`](skills/kyant-intent/SKILL.md)                                      | Owner states the problem first, then proposals beyond the ask, each with its cheapest test |
| [`grilling`](skills/grilling/SKILL.md) | Stress-test a plan in rounds; each decision is the owner's call, a shared call or the agent's |
| [`kyant-grill`](skills/kyant-grill/SKILL.md)                                        | `grilling` made quick: intent first, answers via a dialog    |
| [`find-skills`](skills/find-skills/SKILL.md)                                        | Discover / install agent skills                              |
| [`explain`](skills/explain/SKILL.md)                                                | Teach a concept, bug, or design decision in a chosen style   |
| [`tong-quan`](skills/tong-quan/SKILL.md) | Private Vietnamese overview page of a repo (`TONG-QUAN.html` from a fixed template, kept out of git via `.git/info/exclude`), regenerated only when a source doc changed, opened in the browser |

### Review, testing & verification

| Skill                                                                | Description                                       |
| -------------------------------------------------------------------- | ------------------------------------------------- |
| [`security-review`](skills/security-review/SKILL.md)                 | Auth, input, secrets, payments                    |
| [`docs-drift`](skills/docs-drift/SKILL.md)                           | Docs vs real code behavior (read-only by default) |
| [`diagnosing-bugs`](skills/diagnosing-bugs/SKILL.md)                 | Hard bugs and performance regressions             |
| [`production-audit`](skills/production-audit/SKILL.md) | Score production readiness 0–100 from local evidence: auth, data, webhooks, ops, UX |
| [`detail-review`](skills/detail-review/SKILL.md) | Deep read-only post-build detail audit (1 agent for a single UI surface, seeded parallel slices for multi-file code/copy/links; measured crops + 3 action buckets) |

### Frontend & prototyping

| Skill                                                                      | Description                                    |
| -------------------------------------------------------------------------- | ---------------------------------------------- |
| [`prototype`](skills/prototype/SKILL.md)                                   | Throwaway prototype before committing          |
| [`kyant-ui-rules`](skills/kyant-ui-rules/SKILL.md) | Review a UI mock or build against `rules/frontend.md`, rule by rule |
| [`kyant-visual-axis`](skills/kyant-visual-axis/SKILL.md) | Measure 11 visual axes (grid, spacing, sizes, colour, shape, numbers…) on native renders and live web pages, with pixel, page and code scripts; draw them on the image, fix in a mock |
| [`liquid-glass-design`](skills/liquid-glass-design/SKILL.md) | iOS 26 Liquid Glass: SwiftUI, UIKit, WidgetKit |
| [`design-system`](skills/design-system/SKILL.md) | Extract tokens into `DESIGN.md` + preview, score UI on 10 dimensions, flag AI slop |
| [`make-interfaces-feel-better`](skills/make-interfaces-feel-better/SKILL.md) | Polish details: concentric radius, optical alignment, `tabular-nums`, transitions, hit areas |
| [`frontend-design-direction`](skills/frontend-design-direction/SKILL.md) | Design direction + contract before UI code, rendered gate via `check-evidence.js` |
| [`stitch-extract-design-md`](skills/stitch-extract-design-md/SKILL.md) | `DESIGN.md` from a repo's source or a live URL; run it outside product repos, and take structure, not brand, from reference sites |
| [`quality-gates`](skills/quality-gates/SKILL.md)                           | UI + code quality gates: study, probe, lint gates, primitives, state sheets, UI review |
| [`shadcn`](skills/shadcn/SKILL.md)                                         | shadcn/ui components, registries, chat UI      |

### Content, docs & workflow

| Skill                                                                  | Description                                               |
| ---------------------------------------------------------------------- | --------------------------------------------------------- |
| [`hand-off`](skills/hand-off/SKILL.md)                                 | Compact the conversation for another agent                |
| [`context-budget`](skills/context-budget/SKILL.md)                     | Audit token use across agents, skills, MCP, `CLAUDE.md`   |
| [`article-writing`](skills/article-writing/SKILL.md) | Long-form articles (blog, guide, newsletter) in a supplied voice, no AI filler |
| [`deployment-patterns`](skills/deployment-patterns/SKILL.md) | Deploy strategies, multi-stage Docker, CI/CD, health checks, rollback, production checklist |

### Sharing with Codex / Cursor

Self-authored skills under `skills/` are the **source of truth** (git-tracked). [`scripts/sync-agents-skills.sh`](scripts/sync-agents-skills.sh) creates `~/.agents/skills/<x> → ~/.claude/skills/<x>` symlinks for every git-tracked skill; Codex reads `~/.agents/skills` natively and follows symlinks, so Claude Code, Codex and Cursor all use the same copy — no more drifting duplicates. Codex invokes a skill as `$name` instead of `/name`. Run with `--check` to detect drift: missing symlinks, frontmatter keys no harness reads, same-name copies in `~/.codex/skills`.

### Rules for Codex and Antigravity

Neither agent reads `~/.claude/rules`, so [`scripts/render-agent-rules.sh`](scripts/render-agent-rules.sh) renders one text copy per agent from `CLAUDE.md`, the active output style, `rules/` and `templates/<target>-extra.md`: both `~/.codex/AGENTS.md` and `~/.gemini/GEMINI.md` (24,000 byte cap) include the always-loaded workflow and list the domain files to read. Back up local `CLAUDE.md` before migrating and move the former communication, owner intent and Git policies into it. Replace old paths with the four flat rule paths. It is excluded from Git and owns authorization, communication and shipping. A fresh installation needs that private file before rendering. Read [visual defaults](rules-on-demand/visual-defaults.md) only for gaps in project decisions and established patterns. Line 2 of each copy records the source revision and a content hash. The git post-commit hook in [`scripts/git-hooks/`](scripts/git-hooks/) re-renders after every commit (install once: `git config core.hooksPath scripts/git-hooks`); `render-agent-rules.sh --check` exits 1 on a stale or hand-edited copy. [`scripts/rule-budget.sh`](scripts/rule-budget.sh) keeps each rule file's word count at or below [`scripts/rule-budget.baseline`](scripts/rule-budget.baseline) (target: 1,500 always-loaded words).

### Cloud sessions (claude.ai/code, routines)

Cloud sessions don't read your local `~/.claude`. [`scripts/render-agent-rules.sh`](scripts/render-agent-rules.sh) `--cloud | pbcopy` prints a self-contained setup script: it writes `~/.claude/CLAUDE.md` in the VM (the shared instructions with [`templates/cloud-extra.md`](templates/cloud-extra.md)) and the templates / rules the bundle points to by path. Paste it into the environment's **Setup script** field (append to any existing script, don't replace it), then run `/context` in a fresh cloud session and look for `/root/.claude/CLAUDE.md` under Memory files. The environment is cached for about 7 days; after changing the rules, render and paste again — the hash line changes with the content, so the cache rebuilds. Local skills don't reach the cloud; enable the ones you need on your claude.ai account.

### Shared external skills

Installed under `~/.agents/skills` and symlinked into Claude Code / Codex. The CLI skips broken symlinks by default; use `--with-symlinks` when targets exist.

| Skill                                                            | Upstream                                                                                        |
| ---------------------------------------------------------------- | ----------------------------------------------------------------------------------------------- |
| [`liquid-glass-design`](skills/liquid-glass-design/SKILL.md) | [affaan-m/ecc](https://github.com/affaan-m/ecc) |
| [`article-writing`](skills/article-writing/SKILL.md) | [affaan-m/ecc](https://github.com/affaan-m/ecc) |
| [`design-system`](skills/design-system/SKILL.md) | [affaan-m/ecc](https://github.com/affaan-m/ecc) |
| [`deployment-patterns`](skills/deployment-patterns/SKILL.md) | [affaan-m/ecc](https://github.com/affaan-m/ecc) |
| [`production-audit`](skills/production-audit/SKILL.md) | [affaan-m/ecc](https://github.com/affaan-m/ecc) |
| [`make-interfaces-feel-better`](skills/make-interfaces-feel-better/SKILL.md) | [affaan-m/ecc](https://github.com/affaan-m/ecc) |
| [`frontend-design-direction`](skills/frontend-design-direction/SKILL.md) | [affaan-m/ecc](https://github.com/affaan-m/ecc) |
| [`stitch-extract-design-md`](skills/stitch-extract-design-md/SKILL.md) | [google-labs-code/stitch-skills](https://github.com/google-labs-code/stitch-skills) |
| [`diagnosing-bugs`](skills/diagnosing-bugs/SKILL.md)             | [mattpocock/skills](https://github.com/mattpocock/skills)                                       |
| [`research`](skills/research/SKILL.md) | [mattpocock/skills](https://github.com/mattpocock/skills) |
| [`grilling`](skills/grilling/SKILL.md) | [mattpocock/skills](https://github.com/mattpocock/skills) |
| [`shadcn`](skills/shadcn/SKILL.md)                               | [shadcn-ui/ui](https://github.com/shadcn-ui/ui)                                                 |
| [`ponytail-review`](skills/ponytail-review/SKILL.md)             | [DietrichGebert/ponytail](https://github.com/DietrichGebert/ponytail)                           |
| [`ponytail-audit`](skills/ponytail-audit/SKILL.md)               | [DietrichGebert/ponytail](https://github.com/DietrichGebert/ponytail)                           |
| [`ponytail-debt`](skills/ponytail-debt/SKILL.md)                 | [DietrichGebert/ponytail](https://github.com/DietrichGebert/ponytail)                           |
| [`caveman`](skills/caveman/SKILL.md)                             | [JuliusBrussee/caveman](https://github.com/JuliusBrussee/caveman)                               |
| [`ultracave`](skills/ultracave/SKILL.md)                         | [JuliusBrussee/caveman](https://github.com/JuliusBrussee/caveman)                               |
| [`megacave`](skills/megacave/SKILL.md)                           | [JuliusBrussee/caveman](https://github.com/JuliusBrussee/caveman)                               |
| [`interview-me`](skills/interview-me/SKILL.md)                   | [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills) (MIT, © 2025 Addy Osmani) |
| [`kyant-intent`](skills/kyant-intent/SKILL.md)                   | [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills) (MIT, © 2025 Addy Osmani) |

## Rules & templates

| Path                                                               | What                                                                                     |
| ------------------------------------------------------------------ | ---------------------------------------------------------------------------------------- |
| [`rules/workflow.md`](rules/workflow.md)                                       | Always-loaded task workflow |
| [`rules-on-demand/`](rules-on-demand/)                             | Read only when the applicable rule says so: marketing moments (TinySift work), MCP servers kept off |
| [`hooks/file-guard.sh`](hooks/file-guard.sh)                       | Blocks junk filenames; warns on oversized / misplaced files                              |
