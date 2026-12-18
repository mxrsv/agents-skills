#!/usr/bin/env bash
# Resolve where a repo's private Vietnamese overview lives and whether it is stale.
# Usage:
#   state.sh [repo-path]            report TARGET, STATUS (missing|fresh|stale), CHANGED, NESTED and the header to embed
#   state.sh --exclude [repo-path]  add TONG-QUAN.md to the repo's local .git/info/exclude (idempotent)
#   state.sh --verify [repo-path]   check every relative link in TONG-QUAN.md resolves; exit 1 on a broken one
# The overview always lives in the PRIMARY checkout (first entry of `git worktree list`),
# so it survives worktree removal and is found in the same place every time.
set -euo pipefail

MODE=state
case "${1:-}" in --exclude) MODE=exclude; shift ;; --verify) MODE=verify; shift ;; esac
START=$(cd "${1:-.}" && pwd -P)
FILE=TONG-QUAN.md

if ! TOP=$(git -C "$START" rev-parse --show-toplevel 2>/dev/null); then
  echo "ERROR=not-a-git-repo $START"; exit 2
fi
PRIMARY=$(git -C "$TOP" worktree list --porcelain | sed -n '1s/^worktree //p')
TARGET="$PRIMARY/$FILE"

if [ "$MODE" = exclude ]; then
  EXCL="$(git -C "$PRIMARY" rev-parse --path-format=absolute --git-common-dir)/info/exclude"
  mkdir -p "$(dirname "$EXCL")"; touch "$EXCL"
  grep -qxF "/$FILE" "$EXCL" || printf '\n# Private Vietnamese overview (tong-quan skill), never committed\n/%s\n' "$FILE" >> "$EXCL"
  if git -C "$PRIMARY" check-ignore -q "$FILE"; then echo "EXCLUDED=yes $EXCL"; else echo "EXCLUDED=no $EXCL"; exit 1; fi
  if git -C "$PRIMARY" ls-files --error-unmatch "$FILE" >/dev/null 2>&1; then
    echo "WARNING=$FILE is already tracked by git; exclude does not untrack it"; exit 1
  fi
  exit 0
fi

if [ "$MODE" = verify ]; then
  [ -f "$TARGET" ] || { echo "ERROR=missing $TARGET"; exit 1; }
  bad=0
  while IFS= read -r link; do
    path=${link%%#*}
    case "$path" in ''|http:*|https:*|mailto:*|file:*) continue ;; esac
    [ -e "$PRIMARY/$path" ] || { echo "BROKEN=$link"; bad=1; }
  done < <(grep -o '](\([^)]*\))' "$TARGET" | sed 's/^](//; s/)$//')
  [ $bad -eq 0 ] && echo "LINKS=ok"
  exit $bad
fi

# Source docs the overview summarizes. Uncommitted edits count, hence hash-object on the working file.
sources() {
  cd "$PRIMARY"
  for f in AGENTS.md CLAUDE.md PRODUCT.md DESIGN.md README.md; do [ -f "$f" ] && echo "$f"; done
  for d in docs/internals docs/specs .claude/rules; do
    [ -d "$d" ] && find "$d" -maxdepth 1 -type f -name '*.md' | sort
  done
  return 0
}

current=$(sources | while IFS= read -r f; do echo "source $f $(git -C "$PRIMARY" hash-object "$PRIMARY/$f")"; done)

echo "REPO=$PRIMARY"
echo "REMOTE=$(git -C "$PRIMARY" remote get-url origin 2>/dev/null || echo none)"
echo "TARGET=$TARGET"
[ "$TOP" != "$PRIMARY" ] && echo "NOTE=started in worktree $TOP; overview lives in the primary checkout"

# A folder that holds other repos (e.g. a container dir inside an unrelated parent repo) is ambiguous.
nested=$(find "$START" -mindepth 2 -maxdepth 3 -name .git \( -type d -o -type f \) -not -path '*/node_modules/*' -not -path '*/.claude/worktrees/*' 2>/dev/null | sed 's#/.git$##' | sort || true)
if [ -n "$nested" ]; then echo "NESTED<<EOF"; echo "$nested"; echo "EOF"; fi

if [ ! -f "$TARGET" ]; then
  echo "STATUS=missing"
else
  previous=$(sed -n '/^<!-- tong-quan/,/^-->/p' "$TARGET" | grep '^source ' || true)
  if [ "$previous" = "$current" ]; then
    echo "STATUS=fresh"
  else
    echo "STATUS=stale"
    echo "CHANGED<<EOF"
    { diff <(echo "$previous") <(echo "$current") || true; } | sed -n 's/^< source \([^ ]*\) .*/\1/p; s/^> source \([^ ]*\) .*/\1/p' | sort -u
    echo "EOF"
  fi
fi

echo "HEADER<<EOF"
echo "<!-- tong-quan v1"
echo "commit: $(git -C "$PRIMARY" rev-parse --short HEAD 2>/dev/null || echo none)"
echo "generated: $(date +%Y-%m-%d)"
echo "$current"
echo "-->"
echo "EOF"
