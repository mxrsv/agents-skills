#!/usr/bin/env bash
# Run against the configured sources without touching the installed copies.
set -euo pipefail
src=$(cd "$(dirname "$0")/.." && pwd)
export AGENT_RULES_SRC="$src"
sandbox=$(mktemp -d)
trap 'rm -rf "$sandbox"' EXIT
export HOME="$sandbox"
render() { bash "$src/scripts/render-agent-rules.sh" "$@"; }
render
render --check
render --cloud > "$HOME/setup.sh"
git -C "$src" archive --prefix=agents-skills-main/ HEAD | gzip > "$HOME/repo.tar.gz"
AGENT_RULES_ARCHIVE="file://$HOME/repo.tar.gz" bash "$HOME/setup.sh"
[ -s "$HOME/.claude/skills/tdd/SKILL.md" ] && [ -s "$HOME/.claude/agents/read-only-reviewer.md" ]
[ ! -e "$HOME/.claude/rules/workflow.md" ] # inlined; a copy would load twice
# A failed download still exits zero and leaves the owner's instructions in place.
HOME="$sandbox/offline" AGENT_RULES_ARCHIVE="file://$HOME/none.tar.gz" bash "$HOME/setup.sh" 2>/dev/null | grep -q 'could not download'
[ -s "$sandbox/offline/.claude/CLAUDE.md" ]
for f in "$HOME/.codex/AGENTS.md" "$HOME/.gemini/GEMINI.md" "$HOME/.claude/CLAUDE.md"; do
  grep -Fxq '# Workflow' "$f"
  grep -Fxq '# Global instructions' "$f"
  for rule in docs frontend github-actions; do
    grep -Fq "~/.claude/rules/$rule.md" "$f"
    cmp "$src/rules/$rule.md" "$HOME/.claude/rules/$rule.md"
  done
  if grep -Eq 'rules/(core|docs)/|^# Frontend$' "$f"; then exit 1; fi
done
cmp "$src/rules-on-demand/visual-defaults.md" "$HOME/.claude/rules-on-demand/visual-defaults.md"
# On the owner's machine the script refuses before it writes anything.
mkdir -p "$sandbox/mac/.claude/.git"
if HOME="$sandbox/mac" bash "$HOME/setup.sh" 2>/dev/null; then exit 1; fi
[ ! -e "$sandbox/mac/.claude/CLAUDE.md" ]
printf 'drift\n' >> "$HOME/.codex/AGENTS.md"
if render --check > "$HOME/result"; then exit 1; fi
grep -q 'edited by hand' "$HOME/result"
echo "PASS: local copies, cloud bundle, scoped rules and drift detection"
