#!/usr/bin/env bash
# Word-budget ratchet for rule text (owner, 2026-12-12): a rule file's word count may only fall.
#   rule-budget.sh                 compare every rule file with scripts/rule-budget.baseline; exit 1 when one
#                                  grew or is new. Prints the always-loaded total against the 1,500-word target.
#   rule-budget.sh --lower         rewrite the baseline with the lower of baseline and now (never raises).
#   rule-budget.sh --accept <file> raise one file's baseline to its current count on purpose; say why in the commit.
# Rule files: CLAUDE.md, rules/**/*.md, rules-on-demand/*.md. Always loaded = CLAUDE.md + rules/ files
# without `paths:` frontmatter (what Claude Code puts in every session).
# A growing file means a rule was stacked; replace or merge a line instead (skill write-rule, "Replace before add").
set -euo pipefail
SRC="${RULE_BUDGET_SRC:-$HOME/.claude}"
BASE="$SRC/scripts/rule-budget.baseline"
TARGET=1500

rule_files() {
  (cd "$SRC" && { echo CLAUDE.md; find rules rules-on-demand -name '*.md' 2>/dev/null | sort; })
}
words() { wc -w < "$SRC/$1" | tr -d ' '; }
kind() {
  case "$1" in
    CLAUDE.md) echo always ;;
    rules-on-demand/*) echo on-demand ;;
    *) awk 'NR==1 { if ($0 != "---") exit 1; next } $0 == "---" { exit 1 } /^paths:/ { found=1; exit 0 } END { exit !found }' "$SRC/$1" \
         && echo path-scoped || echo always ;;
  esac
}
base_of() { [ -f "$BASE" ] && awk -F'\t' -v f="$1" '$1 == f { print $2 }' "$BASE" || true; }

write_base() {  # stdin: "file<TAB>count" lines
  { echo "# Word-count baseline for scripts/rule-budget.sh. Counts may only fall; lower with --lower."
    echo "# Always-loaded target: $TARGET words. Raising a line needs --accept and a reason in the commit."
    sort -t$'\t' -k1,1; } > "$BASE.tmp"
  mv "$BASE.tmp" "$BASE"
}

case "${1:-}" in
  --lower)
    for f in $(rule_files); do
      now=$(words "$f"); old=$(base_of "$f")
      if [ -z "$old" ] || [ "$now" -lt "$old" ]; then printf '%s\t%s\n' "$f" "$now"; else printf '%s\t%s\n' "$f" "$old"; fi
    done | write_base
    echo "✅ baseline lowered where files shrank: $BASE"; exit 0 ;;
  --accept)
    f="${2:?usage: rule-budget.sh --accept <file relative to ~/.claude>}"
    [ -f "$SRC/$f" ] || { echo "❌ no such file: $SRC/$f" >&2; exit 2; }
    { [ -f "$BASE" ] && grep -v '^#' "$BASE" | awk -F'\t' -v f="$f" '$1 != f'; printf '%s\t%s\n' "$f" "$(words "$f")"; } | write_base
    echo "⚠️ raised the baseline of $f to $(words "$f") words; give the reason in the commit message"; exit 0 ;;
  "") ;;
  *) echo "usage: $0 [--lower | --accept <file>]" >&2; exit 2 ;;
esac

[ -f "$BASE" ] || { echo "❌ no baseline at $BASE — run: rule-budget.sh --lower" >&2; exit 1; }
rc=0; always=0
printf '%-42s %-11s %6s %6s\n' file kind base now
for f in $(rule_files); do
  now=$(words "$f"); old=$(base_of "$f"); k=$(kind "$f")
  [ "$k" = always ] && always=$((always + now))
  mark=""
  if [ -z "$old" ]; then mark="❌ new, no baseline"; rc=1
  elif [ "$now" -gt "$old" ]; then mark="❌ +$((now - old)) words: replace a line instead of adding"; rc=1
  elif [ "$now" -lt "$old" ]; then mark="↓ run --lower"
  fi
  printf '%-42s %-11s %6s %6s %s\n' "$f" "$k" "${old:--}" "$now" "$mark"
done
echo "always-loaded: $always words (target $TARGET, delta $((always - TARGET)))"
exit $rc
