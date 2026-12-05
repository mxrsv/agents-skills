#!/bin/bash
# Open local files (HTML mocks) in the default browser: the app that handles https links.
# A plain `open file.html` goes to the public.html handler, which on this Mac is not a browser.
# Usage: open-in-browser.sh <path-or-url> [...]
set -euo pipefail
[ "$#" -gt 0 ] || { echo "usage: $0 <path-or-url> [...]" >&2; exit 2; }
BUNDLE=$(defaults read ~/Library/Preferences/com.apple.LaunchServices/com.apple.launchservices.secure LSHandlers 2>/dev/null \
  | grep -B1 'LSHandlerURLScheme = https;' | sed -n 's/.*LSHandlerRoleAll = "\(.*\)";/\1/p' | head -1)
if [ -n "$BUNDLE" ]; then open -b "$BUNDLE" "$@"; else open -a Safari "$@"; fi
