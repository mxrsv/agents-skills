#!/bin/bash
# Open local files (HTML mocks) in the default browser: the app that handles https links.
# A plain `open file.html` goes to the public.html handler, which on this Mac is not a browser.
# A mock (<html data-mock-shell>) opens only when, for that exact file:
#   1. scripts/check-mock-shell.sh passes (shell, declaration, render, CSS lint, inventory for redesigns);
#   2. scripts/mock-stamp.sh --check passes (reviewed, and not changed since the review);
#   3. gate.json next to it judged this hash and is not "worse" (redesign) or "differs" (new screen).
# Otherwise it prints why and opens nothing. Why: a mock that dropped six features and looked worse
# than the old screen reached the owner on 2026-12-12.
# Usage: open-in-browser.sh <path-or-url> [...]
set -uo pipefail
[ "$#" -gt 0 ] || { echo "usage: $0 <path-or-url> [...]" >&2; exit 2; }
S="$(cd "$(dirname "$0")" && pwd)"

gate_mock() { # gate_mock <file>: 0 when the mock may be shown
  local f="$1" why=()
  bash "$S/check-mock-shell.sh" "$f" >/tmp/open-mock-check.$$ 2>&1 || why+=("check-mock-shell.sh fails: $(grep -m3 -E '❌|   - ' /tmp/open-mock-check.$$ | tr '\n' ' ')")
  rm -f /tmp/open-mock-check.$$
  local stamp; stamp=$(bash "$S/mock-stamp.sh" --check "$f" 2>&1) || why+=("$stamp")
  local gate
  gate=$(node --input-type=module -e '
    import { existsSync, readFileSync } from "node:fs";
    import { dirname, join } from "node:path";
    import { mockHash, readMock } from "'"$S"'/mock-lib.mjs";
    const f = process.argv[1];
    let m; try { m = readMock(f); } catch (e) { console.log(`MOCK declaration unreadable: ${e.message}`); process.exit(1); }
    const g = join(dirname(f), "gate.json");
    if (!existsSync(g)) { console.log(`no gate.json: run scripts/mock-gate.mjs (${m.replaces ? "before/after gate" : "fit gate for a new screen"})`); process.exit(1); }
    const j = JSON.parse(readFileSync(g, "utf8"));
    if (j.hash !== mockHash(f)) { console.log(`gate.json judged ${j.hash}, the mock is now ${mockHash(f)}: run mock-gate.mjs again`); process.exit(1); }
    if (j.verdict === "worse" || j.verdict === "differs") { console.log(`gate verdict ${j.verdict} (${j.model}): fix the evidence in gate.json, then re-run`); process.exit(1); }
  ' "$f" 2>&1) || why+=("$gate")
  [ ${#why[@]} -eq 0 ] && return 0
  echo "⛔ not opening $f:" >&2
  for w in "${why[@]}"; do echo "   - $w" >&2; done
  return 1
}

for a in "$@"; do
  f="${a#file://}"; f="${f%%\?*}"; f="${f%%#*}"
  if [ -f "$f" ] && head -c 4000 "$f" | grep -q 'data-mock-shell='; then gate_mock "$f" || exit 1; fi
done

BUNDLE=$(defaults read ~/Library/Preferences/com.apple.LaunchServices/com.apple.launchservices.secure LSHandlers 2>/dev/null \
  | grep -B1 'LSHandlerURLScheme = https;' | sed -n 's/.*LSHandlerRoleAll = "\(.*\)";/\1/p' | head -1)
if [ -n "$BUNDLE" ]; then open -b "$BUNDLE" "$@"; else open -a Safari "$@"; fi
