#!/usr/bin/env bash
# mock-stamp.sh <mock.html>           record that this exact mock was reviewed
# mock-stamp.sh --check <mock.html>   fail when the mock (or its src/) changed after the last stamp
#
# Stamp: hash the built mock (sha256, 16 hex) and its src/ folder, then snapshot index.html,
# src/ and shots/ into reviews/<hash>/ next to the mock, and point reviews/LATEST at it.
# Run it when a review passes (skill mock-review), never before.
# Why: on 2026-12-12 a reviewed mock's source was overwritten after the review and the owner was
# shown a version nobody had reviewed.
# Exit: 0 ok, 1 not stamped or changed since the stamp, 2 usage error.
set -u
mode=stamp
[ "${1:-}" = "--check" ] && { mode=check; shift; }
f="${1:-}"
[ -n "$f" ] && [ -f "$f" ] || { echo "usage: mock-stamp.sh [--check] <mock.html>" >&2; exit 2; }
dir="$(cd "$(dirname "$f")" && pwd)"
file="$dir/$(basename "$f")"
reviews="$dir/reviews"

hash_file() { shasum -a 256 "$1" | cut -c1-16; }
# src/ hash: names and contents of every file, sorted; empty when there is no src/.
hash_src() {
  [ -d "$dir/src" ] || { echo ""; return; }
  (cd "$dir/src" && find . -type f ! -name '.DS_Store' | LC_ALL=C sort | while read -r p; do printf '%s ' "$p"; shasum -a 256 "$p" | cut -c1-64; done) | shasum -a 256 | cut -c1-16
}

h=$(hash_file "$file")
s=$(hash_src)

if [ "$mode" = stamp ]; then
  out="$reviews/$h"
  mkdir -p "$out"
  cp "$file" "$out/index.html"
  [ -d "$dir/src" ] && { rm -rf "$out/src"; cp -R "$dir/src" "$out/src"; }
  [ -d "$dir/shots" ] && { rm -rf "$out/shots"; cp -R "$dir/shots" "$out/shots"; }
  printf '{ "hash": "%s", "src": "%s", "stampedAt": "%s", "mock": "%s" }\n' "$h" "$s" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$(basename "$file")" > "$out/stamp.json"
  echo "$h" > "$reviews/LATEST"
  echo "✅ stamped $h → $out"
  exit 0
fi

[ -f "$reviews/LATEST" ] || { echo "❌ $file: never stamped. Review it (skill mock-review), then run mock-stamp.sh $file"; exit 1; }
last=$(cat "$reviews/LATEST")
stamp="$reviews/$last/stamp.json"
when=$(sed -n 's/.*"stampedAt": "\([^"]*\)".*/\1/p' "$stamp" 2>/dev/null)
if [ "$h" != "$last" ]; then
  echo "❌ $file: changed after the last stamp ($last at ${when:-?}, now $h): not re-reviewed. Review again, then re-stamp."
  exit 1
fi
want_src=$(sed -n 's/.*"src": "\([^"]*\)".*/\1/p' "$stamp" 2>/dev/null)
if [ -n "$want_src" ] && [ "$s" != "$want_src" ]; then
  echo "❌ $file: src/ changed after the last stamp ($last at ${when:-?}); the built page no longer matches its source. Rebuild, review, re-stamp."
  exit 1
fi
echo "✅ $file: stamp current ($h, ${when:-?})"
