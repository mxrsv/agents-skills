#!/usr/bin/env bash
# scan.sh <repo> — read-only facts the proposal needs: what the repo is and which checks it
# already has. Writes nothing. One network call: `gh repo view` for the visibility.
set -uo pipefail
shopt -s nullglob

repo="${1:-.}"
top="$(git -C "$repo" rev-parse --show-toplevel 2>/dev/null)" || { echo "scan: $repo is not a git repository" >&2; exit 1; }
cd "$top"

row() { printf '%-18s %s\n' "$1" "${2:-none}"; }
found() { # name... — paths up to three levels deep, outside dependency and build folders
  local out="" n
  for n in "$@"; do
    out="$out $(find . -maxdepth 3 -name "$n" \
      -not -path './.git/*' -not -path '*/node_modules/*' -not -path '*/target/*' \
      -not -path '*/.build/*' -not -path '*/dist/*' -not -path '*/.next/*' -not -path './.claude/worktrees/*' 2>/dev/null \
      | sed 's|^\./||' | head -4 | tr '\n' ' ')"
  done
  echo "$out" | tr -s ' ' | sed 's/^ //; s/ $//'
}

remote="$(git remote get-url origin 2>/dev/null | sed -E 's|.*github\.com[:/]||; s|\.git$||')"
vis="unknown"
if [ -n "$remote" ] && command -v gh >/dev/null 2>&1; then
  vis="$(gh repo view "$remote" --json visibility -q .visibility 2>/dev/null || echo unknown)"
fi
branch="$(git symbolic-ref --short refs/remotes/origin/HEAD 2>/dev/null | sed 's|^origin/||')"

echo "== repo"
row path "$top"
row remote "$remote"
row visibility "$vis"
row default-branch "${branch:-$(git branch --show-current)}"
row commits-30d "$(git log --since='30 days ago' --oneline 2>/dev/null | wc -l | tr -d ' ')"
row uncommitted "$(git status --porcelain | wc -l | tr -d ' ') files"

echo "== stack"
row js "$(found package.json)"
row typescript "$(found tsconfig.json)"
row rust "$(found Cargo.toml)"
row swift "$(found Package.swift '*.xcodeproj')"
row go "$(found go.mod)"
row python "$(found pyproject.toml)"

echo "== git hooks"
local_hp="$(git config --local --get core.hooksPath || true)"
eff_hp="$(git config --get core.hooksPath || true)"
row hooksPath-local "$local_hp"
[ "$eff_hp" != "$local_hp" ] && row hooksPath-global "$eff_hp"
if [ -n "$local_hp" ]; then
  case "$local_hp" in /*) hd="$local_hp" ;; *) hd="$top/$local_hp" ;; esac
  row hooks-in-path "$(ls "$hd" 2>/dev/null | tr '\n' ' ')"
fi
row hooks-in-.git "$(ls "$(git rev-parse --git-common-dir)/hooks" 2>/dev/null | grep -v '\.sample$' | tr '\n' ' ')"
row hook-managers "$(found .husky lefthook.yml .pre-commit-config.yaml)"
installed=""
for f in "${hd:-$top/.githooks}"/repo-checks/*; do
  installed="$installed $(basename "$f")@v$(sed -n 's/^# repo-checks v\([0-9][0-9]*\).*/\1/p' "$f" | head -1)"
done
row repo-checks "${installed# }"

echo "== lint and config"
row eslint "$(found 'eslint.config.*' '.eslintrc*')"
row biome "$(found 'biome.json*')"
row stylelint "$(found '.stylelintrc*' 'stylelint.config.*')"
row swiftlint "$(found .swiftlint.yml)"
row rust-lint "$(found clippy.toml rustfmt.toml)"
row gitleaks-config "$(found .gitleaks.toml .gitleaksignore)"

echo "== ci and docs"
row workflows "$(ls .github/workflows 2>/dev/null | tr '\n' ' ')"
row agent-docs "$(for f in AGENTS.md CLAUDE.md CONTRIBUTING.md DESIGN.md; do [ -f "$f" ] && printf '%s ' "$f"; done)"
row verify-skill "$([ -d .claude/skills/verify ] && echo .claude/skills/verify)"

echo "== tools on this machine"
for t in gitleaks perl actionlint; do row "$t" "$(command -v "$t" || true)"; done
