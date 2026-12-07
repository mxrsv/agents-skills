#!/usr/bin/env bash
# measure.sh <repo> [commits=200] — read-only count of what each check would have refused in
# the last N commits, so the owner picks a level from numbers. Writes nothing in the repo and
# never prints a secret: findings are listed as rule and file only.
set -uo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
repo="${1:-.}"; n="${2:-200}"
top="$(git -C "$repo" rev-parse --show-toplevel 2>/dev/null)" || { echo "measure: $repo is not a git repository" >&2; exit 1; }
tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT

echo "== commit messages (last $n commits, merges left out)"
total=0; refused=0; : > "$tmp/codes"
for h in $(git -C "$top" log -n "$n" --no-merges --format=%H); do
  git -C "$top" log -1 --format=%B "$h" > "$tmp/msg"
  total=$((total + 1))
  if ! out="$("$HERE/hooks/commit-msg-check" --codes "$tmp/msg" 2>/dev/null)"; then
    refused=$((refused + 1))
    subject="$(git -C "$top" log -1 --format=%s "$h")"
    # The example is the offending line when the check names one, else the header.
    while IFS=$'\t' read -r c detail; do
      [ -n "$c" ] && printf '%s\t%s\n' "$c" "${detail:-$subject}" >> "$tmp/codes"
    done <<< "$out"
  fi
done
echo "checked $total, would refuse $refused"
for c in form scope length blank-line english; do
  count="$(grep -c "^$c	" "$tmp/codes" || true)"
  [ "$count" -gt 0 ] || continue
  printf '  %-11s %s\n' "$c" "$count"
  grep "^$c	" "$tmp/codes" | head -2 | cut -f2 | sed 's/^/      e.g. /'
done

echo "== secrets (patches of the last $n commits)"
if ! command -v gitleaks >/dev/null 2>&1; then
  echo "not measured: gitleaks is not installed"
  exit 0
fi
gitleaks git --log-opts="-n $n" --redact --no-banner --log-level error \
  --report-format json --report-path "$tmp/leaks.json" "$top" >/dev/null 2>&1 || true
if [ ! -s "$tmp/leaks.json" ]; then
  echo "not measured: gitleaks wrote no report"
  exit 0
fi
perl -MJSON::PP -e '
  local $/; my $d = decode_json(<STDIN>); my %n;
  $n{"$_->{RuleID}\t$_->{File}"}++ for @$d;
  printf "findings %d\n", scalar @$d;
  printf "  %-28s %s (%d)\n", (split /\t/, $_), $n{$_} for sort keys %n;
' < "$tmp/leaks.json"
