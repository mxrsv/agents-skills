<gemini_sync>
- `~/.gemini/GEMINI.md` is generated from `~/.claude` (CLAUDE.md, the active output style, the always-loaded `rules/` files and this file) by `~/.claude/scripts/render-agent-rules.sh`; a git post-commit hook in `~/.claude` re-renders it after every commit. Never edit it here; `render-agent-rules.sh --check` fails on a hand edit or a stale copy.
- Skills named in these rules live in `~/.claude/skills/<name>/SKILL.md`: read that file and follow it.
</gemini_sync>

<gemini_parity>
Antigravity equivalents for Claude Code mechanisms named in the rules above:
- `AskUserQuestion` → put the batched questions in one message.
- Plan mode → Antigravity's plan mode (`--mode plan`).
- Subagents (`Agent`, skill `run-agents`) → Antigravity subagents; a subagent never pushes the default branch, merges, deploys, releases, force-pushes or deletes.
- No Claude Code hooks run here (`file-guard.sh`); follow the docs rules by discipline.
</gemini_parity>
