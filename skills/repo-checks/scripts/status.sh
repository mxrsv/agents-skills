#!/usr/bin/env bash
# status.sh <repo> — read-only: are the installed repo-checks still alive in this clone and
# on the skill's current version? Exit 1 when anything is off. Fixes nothing.
set -uo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
repo="${1:-.}"
top="$(git -C "$repo" rev-parse --show-toplevel 2>/dev/null)" || { echo "status: $repo is not a git repository" >&2; exit 1; }
cd "$top"
version_of() { sed -n 's/^# repo-checks v\([0-9][0-9]*\).*/\1/p' "$1" | head -1; }

bad=0
ok() { echo "ok   $*"; }
off() { echo "off  $*"; bad=1; }

hp="$(git config --local --get core.hooksPath || true)"
if [ -z "$hp" ]; then
  [ -d .githooks/repo-checks ] && off "core.hooksPath is not set in this clone, so nothing runs: git config core.hooksPath .githooks"
  hp=".githooks"
fi
case "$hp" in /*) hd="$hp" ;; *) hd="$top/$hp" ;; esac

any=0
check() { # check-name hook-name tool
  local name="$1" hook="$2" tool="$3" copy="$hd/repo-checks/$1" want have
  [ -f "$copy" ] || return 0
  any=1
  want="$(version_of "$HERE/hooks/$name")"; have="$(version_of "$copy")"
  [ -x "$copy" ] || off "$name: the copy is not executable"
  if [ "$have" = "$want" ]; then ok "$name v$have"; else off "$name is v${have:-?}, the skill has v$want (install.sh --update)"; fi
  if [ -x "$hd/$hook" ] && grep -q "repo-checks/$name" "$hd/$hook"; then
    ok "$hook hook runs $name"
  else
    off "$hook hook does not run $name (missing, not executable, or the line was removed)"
  fi
  command -v "$tool" >/dev/null 2>&1 || off "$name needs $tool, which is not installed here"
}
check commit-msg-check commit-msg perl
check secret-check pre-commit gitleaks

[ $any -eq 1 ] || { echo "none repo-checks are not installed in $top"; exit 1; }
exit $bad
