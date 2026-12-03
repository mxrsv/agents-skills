#!/usr/bin/env bash
# Body of the git pre-push hook that keeps living docs in step with code (rules/core/workflow.md, Done check).
# Runs docs-anchors.sh on each pushed commit and on its merge base with the remote default branch, and
# blocks the push only when the pushed commit adds problems the base did not have. Old debt, gitignored
# specs and links to sibling repos show up on both sides and cancel out; only new breakage blocks.
# Install per repo: a `pre-push` file in the repo's hooks dir with `exec bash "$HOME/.claude/scripts/pre-push-docs-anchors.sh" "$@"`.
set -u
anchors="$HOME/.claude/scripts/docs-anchors.sh"
[ -f "$anchors" ] || exit 0
zero=0000000000000000000000000000000000000000
remote="${1:-origin}"
default=$(git symbolic-ref -q --short "refs/remotes/$remote/HEAD" 2>/dev/null || echo "$remote/main")
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT

# problems <sha> <dir>: the checker's findings for that commit, line numbers dropped so a moved line still matches.
problems() {
  mkdir -p "$2" && git archive "$1" | tar -x -C "$2" 2>/dev/null
  bash "$anchors" "$2" 2>/dev/null | grep -E '^(❌|⚠️)' | sed -E 's/^([^ ]+ [^:]+):[0-9]+ /\1 /' | sort -u
}

status=0
while read -r _lref lsha _rref _rsha; do
  [ "$lsha" = "$zero" ] && continue                       # deleting a remote branch
  base=$(git merge-base "$lsha" "$default" 2>/dev/null || true)
  [ -n "$base" ] && [ "$base" != "$lsha" ] || continue    # nothing new against the default branch
  problems "$lsha" "$tmp/new-$lsha" > "$tmp/new.txt"
  problems "$base" "$tmp/base-$base" > "$tmp/base.txt"
  added=$(comm -13 "$tmp/base.txt" "$tmp/new.txt")
  if [ -n "$added" ]; then
    echo "pre-push: commit ${lsha:0:8} adds dead links in living docs (vs ${base:0:8} on $default):" >&2
    echo "$added" >&2
    echo "Fix the sentence that describes the moved or deleted code, not just the link (rules/core/docs.md)." >&2
    status=1
  fi
done
exit $status
