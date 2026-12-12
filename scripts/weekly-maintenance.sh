#!/usr/bin/env bash
# Weekly upkeep, run by a scheduled agent (owner decision 2026-12-03). Four jobs, no network, no fixes:
#  1. Snapshot the private config files the public repo deliberately ignores (CLAUDE.md, settings.json,
#     docs/specs, marketing log) into a local-only git at ~/.claude-private.git, so they keep a history.
#  2. Run docs-anchors.sh on each repo in ~/.claude/private/docs-anchors-repos.txt against origin's default
#     branch, save the report under ~/.claude/private/docs-anchors/, and print what changed since last week.
#  3. Rule upkeep: generated rule copies match their sources (render-agent-rules.sh --check; CLAUDE.md is
#     untracked, so its edits reach no post-commit hook) and no rule file grew past its word budget.
#  4. Rule compliance counts from the week's transcripts (compliance-counts.py), saved under
#     ~/.claude/private/compliance/ (spec docs/specs/2026-11-28-skill-effectiveness.md, "Weekly compliance").
set -u
C="$HOME/.claude"; PG="$HOME/.claude-private.git"; OUT="$C/private/docs-anchors"; today=$(date +%F)
pg() { git --git-dir="$PG" --work-tree="$C" "$@"; }

echo "## Private config snapshot"
[ -d "$PG" ] || { git init -q --bare "$PG" && pg config status.showUntrackedFiles no; }
files=(); for f in CLAUDE.md settings.json docs/specs marketing/moments.md private/docs-anchors-repos.txt; do [ -e "$C/$f" ] && files+=("$f"); done
pg add -A -f -- "${files[@]}"
if pg diff --cached --quiet 2>/dev/null; then echo "no change"; else
  pg -c user.name=weekly -c user.email=weekly@localhost commit -q -m "snapshot $today" && pg show --stat --format='%h %s' HEAD | tail -n +2; fi

echo; echo "## Dead doc links (default branch on origin)"
mkdir -p "$OUT"; report="$OUT/$today.txt"; : > "$report"
while IFS= read -r repo; do
  case "$repo" in ''|'#'*) continue ;; esac
  [ -d "$repo/.git" ] || { echo "skip (missing): $repo" | tee -a "$report"; continue; }
  git -C "$repo" fetch -q origin 2>/dev/null
  ref=$(git -C "$repo" symbolic-ref -q --short refs/remotes/origin/HEAD || echo origin/main)
  tmp=$(mktemp -d); git -C "$repo" archive "$ref" | tar -x -C "$tmp"
  # Check from the repo's real parent so links to sibling repos resolve as they do locally.
  dest="$(dirname "$repo")/.docs-anchors-$$-$(basename "$repo")"; mv "$tmp" "$dest"
  bash "$C/scripts/docs-anchors.sh" "$dest" 2>/dev/null | grep -E '^(❌|⚠️)' | sed "s|^|$(basename "$repo"): |" >> "$report"
  rm -rf "$dest"
done < "$C/private/docs-anchors-repos.txt"
prev=$(ls "$OUT"/*.txt 2>/dev/null | grep -v "/$today.txt$" | sort | tail -1)
norm() { sed -E 's/^([^ ]+ [^ ]+ [^:]+):[0-9]+ /\1 /' "$1" | sort -u; }
echo "total: $(wc -l < "$report" | tr -d ' ') problems (report: $report)"
for r in $(cut -d: -f1 "$report" | sort -u); do echo "  $r: $(grep -c "^$r:" "$report")"; done
if [ -n "$prev" ]; then
  echo "new since $(basename "$prev" .txt):"; comm -13 <(norm "$prev") <(norm "$report") | sed 's/^/  + /'
  echo "gone since $(basename "$prev" .txt): $(comm -23 <(norm "$prev") <(norm "$report") | wc -l | tr -d ' ')"
else echo "first run: no earlier report to compare"; fi

echo; echo "## Rule copies and word budget"
bash "$C/scripts/render-agent-rules.sh" --check
bash "$C/scripts/rule-budget.sh" | grep -E '❌|always-loaded'

echo; echo "## Rule compliance (last 7 days)"
mkdir -p "$C/private/compliance"
python3 "$C/scripts/compliance-counts.py" --days 7 | tee "$C/private/compliance/$today.txt"
