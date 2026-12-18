#!/usr/bin/env bash
# Resolve where a repo's private Vietnamese overview lives, whether it is stale, and assemble it.
# Usage:
#   state.sh [repo]                  report REPO, TARGET, STATUS (missing|fresh|stale), CHANGED and NESTED
#   state.sh --exclude [repo]        add TONG-QUAN.html to the repo's local .git/info/exclude (idempotent)
#   state.sh --build <body> [repo]   write TARGET from assets/template.html + the freshness header + the body fragment
#   state.sh --verify [repo]         check TARGET is assembled and every relative href resolves; exit 1 otherwise
# The overview always lives in the PRIMARY checkout (first entry of `git worktree list`),
# so it survives worktree removal and is found in the same place every time.
set -euo pipefail

HERE=$(cd "$(dirname "$0")/.." && pwd)
MODE=state; BODY=
case "${1:-}" in
  --exclude) MODE=exclude; shift ;;
  --verify) MODE=verify; shift ;;
  --build) MODE=build; BODY=$(cd "$(dirname "${2:?--build needs a body file}")" && pwd)/$(basename "$2"); shift 2 ;;
esac
START=$(cd "${1:-.}" && pwd -P)
FILE=TONG-QUAN.html

if ! TOP=$(git -C "$START" rev-parse --show-toplevel 2>/dev/null); then
  echo "ERROR=not-a-git-repo $START"; exit 2
fi
PRIMARY=$(git -C "$TOP" worktree list --porcelain | sed -n '1s/^worktree //p')
TARGET="$PRIMARY/$FILE"

# Source docs the overview summarizes. Uncommitted edits count, hence hash-object on the working file.
sources() {
  cd "$PRIMARY"
  for f in AGENTS.md CLAUDE.md CLAUDE.local.md PRODUCT.md DESIGN.md README.md; do [ -f "$f" ] && echo "$f"; done
  for d in docs docs/internals docs/specs docs/adr specs .claude/rules; do
    [ -d "$d" ] && find "$d" -maxdepth 1 -type f -name '*.md' | sort
  done
  return 0
}
current() { sources | while IFS= read -r f; do echo "source $f $(git -C "$PRIMARY" hash-object "$PRIMARY/$f")"; done; }

case "$MODE" in
exclude)
  EXCL="$(git -C "$PRIMARY" rev-parse --path-format=absolute --git-common-dir)/info/exclude"
  mkdir -p "$(dirname "$EXCL")"; touch "$EXCL"
  grep -qxF "/$FILE" "$EXCL" || printf '\n# Private Vietnamese overview (tong-quan skill), never committed\n/%s\n' "$FILE" >> "$EXCL"
  if git -C "$PRIMARY" check-ignore -q "$FILE"; then echo "EXCLUDED=yes $EXCL"; else echo "EXCLUDED=no $EXCL"; exit 1; fi
  if git -C "$PRIMARY" ls-files --error-unmatch "$FILE" >/dev/null 2>&1; then
    echo "WARNING=$FILE is already tracked by git; exclude does not untrack it"; exit 1
  fi
  exit 0 ;;

build)
  [ -s "$BODY" ] || { echo "ERROR=empty body $BODY"; exit 1; }
  header=$(printf '<!-- tong-quan v1\ncommit: %s\ngenerated: %s\n%s\n-->' \
    "$(git -C "$PRIMARY" rev-parse --short HEAD 2>/dev/null || echo none)" "$(date +%Y-%m-%d)" "$(current)")
  repo=$(basename "$PRIMARY" | sed 's/&/\&amp;/g; s/</\&lt;/g; s/>/\&gt;/g')
  tmp="$TARGET.tmp.$$"
  TQ_HEADER="$header" awk -v repo="$repo" -v body="$BODY" '
    NR == 1 { print; print ENVIRON["TQ_HEADER"]; next }
    /<!-- BODY -->/ { while ((getline line < body) > 0) print line; next }
    { gsub(/\{\{REPO\}\}/, repo); print }
  ' "$HERE/assets/template.html" > "$tmp"
  mv "$tmp" "$TARGET"
  echo "BUILT=$TARGET"
  exit 0 ;;

verify)
  [ -f "$TARGET" ] || { echo "ERROR=missing $TARGET"; exit 1; }
  bad=0
  grep -q '^<!-- tong-quan v1' "$TARGET" || { echo "BROKEN=no freshness header"; bad=1; }
  grep -qE '\{\{REPO\}\}|<!-- BODY -->' "$TARGET" && { echo "BROKEN=template placeholder left"; bad=1; }
  for tag in section details table; do
    o=$({ grep -o "<$tag[ >]" "$TARGET" || true; } | wc -l); c=$({ grep -o "</$tag>" "$TARGET" || true; } | wc -l)
    [ "$o" -eq "$c" ] || { echo "BROKEN=<$tag> opened $((o)) times, closed $((c))"; bad=1; }
  done
  while IFS= read -r link; do
    path=${link%%#*}
    case "$path" in ''|http:*|https:*|mailto:*|file:*) continue ;; esac
    [ -e "$PRIMARY/$path" ] || { echo "BROKEN=href $link"; bad=1; }
  done < <(grep -o 'href="[^"]*"' "$TARGET" | sed 's/^href="//; s/"$//')
  [ $bad -eq 0 ] && echo "VERIFY=ok"
  exit $bad ;;
esac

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
  now=$(current)
  if [ "$previous" = "$now" ]; then
    echo "STATUS=fresh"
  else
    echo "STATUS=stale"
    echo "CHANGED<<EOF"
    { diff <(echo "$previous") <(echo "$now") || true; } | sed -n 's/^< source \([^ ]*\) .*/\1/p; s/^> source \([^ ]*\) .*/\1/p' | sort -u
    echo "EOF"
  fi
fi
