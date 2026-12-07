#!/usr/bin/env bash
# install.sh <repo> [--secret] [--commit-msg] [--update] [--dry-run]
# Puts the approved repo-checks into a repo's tracked git hooks. Run it only after the owner
# approved the proposal (SKILL.md step 3). It never commits and never overwrites a hook the
# repo already has.
#   --secret      pre-commit: refuse staged secrets (hooks/secret-check, needs gitleaks)
#   --commit-msg  commit-msg: refuse a bad commit message (hooks/commit-msg-check, needs perl)
#   --update      replace an installed copy that has an older version stamp (local edits are lost)
#   --dry-run     print what would change, change nothing
# Exit: 0 installed; 2 stopped before changing anything, the owner must decide;
#       3 installed, but an existing hook needs one line added by hand (printed as MANUAL).
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
die() { echo "install: $*" >&2; exit 1; }
stop() { echo "STOP: $*" >&2; exit 2; }
version_of() { sed -n 's/^# repo-checks v\([0-9][0-9]*\).*/\1/p' "$1" | head -1; }

repo=""; want_secret=0; want_msg=0; update=0; dry=0
for a in "$@"; do
  case "$a" in
    --secret) want_secret=1 ;;
    --commit-msg) want_msg=1 ;;
    --update) update=1 ;;
    --dry-run) dry=1 ;;
    --*) die "unknown flag $a" ;;
    *) repo="$a" ;;
  esac
done
[ -n "$repo" ] || die "usage: install.sh <repo> [--secret] [--commit-msg] [--update] [--dry-run]"
[ $((want_secret + want_msg)) -gt 0 ] || die "name at least one check: --secret, --commit-msg"

top="$(git -C "$repo" rev-parse --show-toplevel 2>/dev/null)" || die "$repo is not a git repository"
cd "$top"

# Where this clone's hooks live. Only a tracked directory is used, so the checks travel with the repo.
set_config=0
local_hp="$(git config --local --get core.hooksPath || true)"
eff_hp="$(git config --get core.hooksPath || true)"
if [ -n "$local_hp" ]; then
  case "$local_hp" in /*) hooks_dir="$local_hp" ;; *) hooks_dir="$top/$local_hp" ;; esac
  case "$hooks_dir" in
    "$top"/.git/*) stop "core.hooksPath points inside .git ($local_hp): those hooks are not tracked. Move them to a tracked directory first." ;;
    "$top"/*) ;;
    *) stop "core.hooksPath points outside the repo ($local_hp). Decide with the owner where this repo's hooks live." ;;
  esac
elif [ -n "$eff_hp" ]; then
  stop "core.hooksPath=$eff_hp comes from the global or system git config. A repo-level path would hide it; decide with the owner."
else
  common="$(git rev-parse --git-common-dir)"
  stray="$(ls "$common/hooks" 2>/dev/null | grep -v '\.sample$' || true)"
  if [ -n "$stray" ]; then
    stop "untracked hooks in $common/hooks ($(echo $stray)). Setting core.hooksPath would switch them off; move them to .githooks first."
  fi
  hooks_dir="$top/.githooks"
  set_config=1
fi
rel() { echo "${1#"$top"/}"; }

manual=0
put() { # src dst
  if [ $dry -eq 1 ]; then echo "would write $(rel "$2")"; return; fi
  mkdir -p "$(dirname "$2")"
  cp "$1" "$2"
  chmod +x "$2"
  echo "wrote $(rel "$2")"
}
install_check() { # check-name hook-name hook-args
  local name="$1" hook="$2" args="$3"
  local src="$HERE/hooks/$name" dst="$hooks_dir/repo-checks/$name" entry="$hooks_dir/$hook"
  local want have
  want="$(version_of "$src")"
  if [ -f "$dst" ]; then
    have="$(version_of "$dst")"
    if [ "$have" = "$want" ]; then
      echo "ok $(rel "$dst") is already v$want"
    elif [ $update -eq 1 ]; then
      put "$src" "$dst"
    else
      echo "kept $(rel "$dst") at v${have:-?}; the skill has v$want (--update replaces it and drops local edits)"
    fi
  else
    put "$src" "$dst"
  fi

  local line="\"\$(dirname \"\$0\")/repo-checks/$name\"$args || exit 1"
  if [ ! -e "$entry" ]; then
    if [ $dry -eq 1 ]; then echo "would write $(rel "$entry")"; return; fi
    {
      echo '#!/bin/sh'
      echo "# repo-checks v$want: $hook hook. Add this repo's own checks below the repo-checks line."
      echo "$line"
    } > "$entry"
    chmod +x "$entry"
    echo "wrote $(rel "$entry")"
  elif grep -q "repo-checks/$name" "$entry"; then
    echo "ok $(rel "$entry") already runs $name"
  else
    manual=1
    echo "MANUAL $(rel "$entry") exists and was left alone. Make it run the check first, in its own language. For a shell hook:"
    echo "    $line"
  fi
}

[ $want_msg -eq 1 ] && install_check commit-msg-check commit-msg ' "$1"'
[ $want_secret -eq 1 ] && install_check secret-check pre-commit ''

if [ $set_config -eq 1 ]; then
  if [ $dry -eq 1 ]; then
    echo "would run: git config core.hooksPath .githooks"
  else
    git config core.hooksPath .githooks
    echo "set core.hooksPath=.githooks for this clone (every other clone runs the same command once)"
  fi
fi

[ $manual -eq 1 ] && exit 3
exit 0
