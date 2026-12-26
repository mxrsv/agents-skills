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
        G["scripts/render-agent-rules.sh<br/>run by the git hooks"] --> X["~/.codex/AGENTS.md"]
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
    B -- "yes" --> DB["Find the cause<br/>evidence before the fix"]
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
    C --> P(["pull request<br/>small safe work merges itself once its checks ran and passed<br/>the rest, and every release, waits for the owner"])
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

Claude Code discovers these via the `Agent` tool (frontmatter `description`). Codex has no per-file subagent mechanism — agents are skipped on the Codex target, so `build-review` and `mock-review` fall back there to a fresh subagent briefed to read [`read-only-reviewer`](agents/read-only-reviewer.md).

### Agents

| Agent | Description |
| :- | :- |
| [`code-reviewer`](agents/code-reviewer.md) | Severity-ranked diff review (CRITICAL / HIGH / MEDIUM / LOW) |
| [`read-only-reviewer`](agents/read-only-reviewer.md) | Fresh, read-only eyes on a mock, a built feature or a codebase, driven by a brief |
| [`Explore`](agents/explore.md) | Overrides built-in Explore: read-only codebase search on Haiku (`effort: high`) to cut cost |

## Skills

### Discovery & planning

Under the [documentation rules](rules/docs.md), the conversation supplies goals and approvals. Specs in `docs/specs/YYYY-MM-DD-<slug>.md` own requirements, acceptance criteria, owner decisions and a `## Status` for handoff; there are no plan files, and the approach lives in plan mode or the chat. No issue key or external tracker is required. Specs whose full scope is accepted remain as historical records; durable knowledge belongs in living docs. Small, clear tasks do not need a spec.

| Skill                                                                               | Description                                                  |
| ----------------------------------------------------------------------------------- | ------------------------------------------------------------ |
| [`kyant-intent`](skills/kyant-intent/SKILL.md)                                      | Owner states the problem first, then proposals beyond the ask, each with its cheapest test |
| [`grilling`](skills/grilling/SKILL.md) | Stress-test a plan in rounds; each decision is the owner's call, a shared call or the agent's |
| [`second-opinion`](skills/second-opinion/SKILL.md) | A model from another vendor challenges a proposal before the owner decides; the owner sees only what changed and what still differs, quoted (trial v1) |
| [`overview`](skills/overview/SKILL.md) | Private Vietnamese overview page of a repo (`TONG-QUAN.html` from a fixed template, kept out of git via `.git/info/exclude`), regenerated only when a source doc changed, opened in the browser |

### Review, testing & verification

| Skill                                                                | Description                                       |
| -------------------------------------------------------------------- | ------------------------------------------------- |
| [`tdd`](skills/tdd/SKILL.md) | Write code test-first: one behavior at a time, red-green-refactor, no production code before an observed failure |
| [`mock-review`](skills/mock-review/SKILL.md) | Independent review of an HTML mock before code: jobs, flow, bad-data states, reuse, owner decisions |
| [`build-review`](skills/build-review/SKILL.md) | A fresh read-only agent tries to break a built feature along real code paths; report-only when the owner asks by hand |
| [`detail-review`](skills/detail-review/SKILL.md) | Deep read-only post-build detail audit (1 fresh `read-only-reviewer` for a single UI surface, seeded parallel slices for multi-file code/copy/links; `layout-check.mjs` + probes + crops within the owner's capture limits, 3 action buckets + Not verified) |
| [`ux-state-review`](skills/ux-state-review/SKILL.md) | Follow one action through time and across places (tile, sheet, notification) and find where the screen misleads about what just happened; starts with a reader who sees only the pictures (trial v1) |

### Frontend & prototyping

| Skill                                                                      | Description                                    |
| -------------------------------------------------------------------------- | ---------------------------------------------- |
| [`kyant-ui-rules`](skills/kyant-ui-rules/SKILL.md) | Review a UI mock or build against `rules/frontend.md`, rule by rule |
| [`polish-pass`](skills/polish-pass/SKILL.md) | Find what is not wrong but looks poor on a finished screen or a named component; Before/After proposals at two levels (Tidy, Lifted) with sources and touched decisions; the owner picks before any edit (trial v1) |

### Sharing with Codex / Cursor

Self-authored skills under `skills/` are the **source of truth** (git-tracked). [`scripts/sync-agents-skills.sh`](scripts/sync-agents-skills.sh) creates `~/.agents/skills/<x> → ~/.claude/skills/<x>` symlinks for every git-tracked skill; Codex reads `~/.agents/skills` natively and follows symlinks, so Claude Code, Codex and Cursor all use the same copy — no more drifting duplicates. Codex invokes a skill as `$name` instead of `/name`. Run with `--check` to detect drift: missing symlinks, frontmatter keys no harness reads, same-name copies in `~/.codex/skills`.

### Rules for Codex and Antigravity

Neither agent reads `~/.claude/rules`, so [`scripts/render-agent-rules.sh`](scripts/render-agent-rules.sh) renders one text copy per agent from `CLAUDE.md`, the active output style, `rules/` and `templates/<target>-extra.md`: both `~/.codex/AGENTS.md` and `~/.gemini/GEMINI.md` (24,000 byte cap) include the always-loaded workflow and list the domain files to read. Back up local `CLAUDE.md` before migrating and move the former communication, owner intent and Git policies into it. Replace old paths with the four flat rule paths. It is excluded from Git and owns authorization, communication and shipping. A fresh installation needs that private file before rendering. Read [visual defaults](rules-on-demand/visual-defaults.md) only for gaps in project decisions and established patterns. Line 2 of each copy records the source revision and a content hash. The git hooks in [`scripts/git-hooks/`](scripts/git-hooks/) re-render after every commit and pull (install once: `git config core.hooksPath scripts/git-hooks`); `render-agent-rules.sh --check` exits 1 on a stale or hand-edited copy. [`scripts/rule-budget.sh`](scripts/rule-budget.sh) keeps each rule file's word count at or below [`scripts/rule-budget.baseline`](scripts/rule-budget.baseline) (target: 1,500 always-loaded words).

### Cloud sessions (claude.ai/code, routines)

Cloud sessions don't read your local `~/.claude`. [`scripts/render-agent-rules.sh`](scripts/render-agent-rules.sh) `--cloud | pbcopy` prints a setup script of at most 64 KB: it writes `~/.claude/CLAUDE.md` in the VM (the private instructions with [`templates/cloud-extra.md`](templates/cloud-extra.md)) and downloads the rules, agents and skills listed in `CLOUD_PATHS` from this public repo. Paste it into the environment's **Setup script** field (replace an earlier copy, keep any other lines), then run `/context` in a fresh cloud session and look for `/root/.claude/CLAUDE.md` under Memory files. Never commit the output, because it contains the private `CLAUDE.md`. Pushed changes to the downloaded files arrive when the environment cache is rebuilt (about every two days); a file added to a listed folder needs a new paste; after changing `CLAUDE.md`, an always-loaded rule, the output style or `cloud-extra.md`, render and paste again.

### Shared external skills

Installed under `~/.agents/skills` and symlinked into Claude Code / Codex. The CLI skips broken symlinks by default; use `--with-symlinks` when targets exist.

| Skill                                                            | Upstream                                                                                        |
| ---------------------------------------------------------------- | ----------------------------------------------------------------------------------------------- |
| [`grilling`](skills/grilling/SKILL.md) | [mattpocock/skills](https://github.com/mattpocock/skills) |
| [`tdd`](skills/tdd/SKILL.md) | [testdouble/han](https://github.com/testdouble/han) (MIT, © 2026 Test Double, Inc.), at `46e5499`; made standalone: plugin config removed, shared references bundled |
| [`kyant-intent`](skills/kyant-intent/SKILL.md)                   | [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills) (MIT, © 2025 Addy Osmani) |

## Rules & templates

| Path                                                               | What                                                                                     |
| ------------------------------------------------------------------ | ---------------------------------------------------------------------------------------- |
| [`rules/workflow.md`](rules/workflow.md)                                       | Always-loaded task workflow |
| [`rules-on-demand/`](rules-on-demand/)                             | Read only when the applicable rule says so: marketing moments (TinySift work), MCP servers kept off |
| [`hooks/file-guard.sh`](hooks/file-guard.sh)                       | Blocks junk filenames; warns on oversized / misplaced files                              |
