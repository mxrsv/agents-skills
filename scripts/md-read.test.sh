#!/bin/bash
# Tests for md-read. Usage: bash scripts/md-read.test.sh
set -uo pipefail
S="$(cd "$(dirname "$0")" && pwd)/md-read"
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
export MD_READ_OUT="$T/out"; fail=0
cat > "$T/a b.md" <<'M'
---
name: demo
---
# Title
Intro, see README.md:
- one
  - nested
- [x] finished
## Same
1. step
   ```python
   print("<hi>")
   ```
## Same
> [!WARNING]
> careful

[rel](docs/x.md#part) [web](https://example.com) <img src="pic.png">
## Table
| a | b |
|---|---|
| 1 | 2 |

```nosuchlang
a < b
```
<script>alert(1)</script>
M
before=$(ls -A "$T" | wc -l)
P=$("$S" --no-open "$T/a b.md") || { echo "FAIL: did not run"; exit 1; }
R=$(cd "$T" && pwd -P)
has() { if grep -qF -- "$2" "$P"; then echo "ok: $1"; else echo "FAIL: $1"; fail=1; fi; }
no() { if grep -qF -- "$2" "$P"; then echo "FAIL: $1"; fail=1; else echo "ok: $1"; fi; }
has "list without a blank line" "<li>nested</li>"
has "ticked task" 'disabled checked>finished'
has "highlighted code" '<span class="nb">print</span>'
has "code inside a step is escaped" '&lt;hi&gt;'
has "unknown language is escaped" 'a &lt; b'
has "alert" 'class="alert warning"'
has "relative link points at the source folder" "file://$R/docs/x.md#part"
has "raw image points at the source folder" "file://$R/pic.png"
has "web link untouched" 'href="https://example.com"'
has "contents has unique anchors" 'href="#same-1"'
has "front matter" "Thông tin đầu file"
has "scripts blocked" "default-src 'none'"
no "file names are not web links" 'http://README.md'
[ "$(ls -A "$T" | wc -l)" -eq $((before + 1)) ] && echo "ok: nothing written next to the source" || { echo "FAIL: stray file"; fail=1; }
"$S" --no-open "$T/none.md" 2>/dev/null && { echo "FAIL: missing file accepted"; fail=1; } || echo "ok: missing file refused"
exit $fail
