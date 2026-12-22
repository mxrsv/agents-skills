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

# --vi, with a stand-in for claude that records each call
mkdir "$T/bin"; export PATH="$T/bin:$PATH" STUB="$T"
cat > "$T/bin/claude" <<'C'
#!/usr/bin/python3
import json, os, sys
text = sys.stdin.read()
open(os.environ["STUB"] + "/calls", "a").write(json.dumps(text) + "\n")
mode = os.environ.get("MODE", "")
if mode == "down" or (mode == "part" and "BREAK" in text):
    print(json.dumps({"is_error": True, "result": "limit reached"})); sys.exit(1)
if mode == "damage": text = text.replace("](#", "](#x")
print(json.dumps({"is_error": False, "result": text.replace("Hello", "Xin chào")}))
C
chmod +x "$T/bin/claude"
{ printf '# Hello\n\n[go](#hello-two)\n\n```sh\necho Hello\n\n# not a heading\n```\n\n'; printf 'word %.0s' $(seq 700); printf '\n\n## Hello two\n\nBREAK `keep\nthis` and `that`\n'; } > "$T/en.md"
calls() { wc -l < "$T/calls" | tr -d ' '; }
is() { if [ "$2" = "$3" ]; then echo "ok: $1"; else echo "FAIL: $1 (got $2, want $3)"; fail=1; fi; }
MODE=down "$S" --vi --no-open "$T/en.md" >/dev/null 2>"$T/err" && { echo "FAIL: total failure accepted"; fail=1; } || echo "ok: total failure refused"
grep -q "limit reached" "$T/err" && echo "ok: reason shown" || { echo "FAIL: reason hidden"; fail=1; }
MODE=damage "$S" --vi --no-open "$T/en.md" >/dev/null 2>"$T/err"; grep -q "changed a heading, link or code" "$T/err" && echo "ok: damaged link refused" || { echo "FAIL: damaged link accepted"; fail=1; }
rm -rf "$T/out/vi" "$T/calls"
P=$(MODE=part "$S" --vi --no-open "$T/en.md" 2>/dev/null); has "failed piece is marked" "chưa dịch được"
: > "$T/calls"; P=$("$S" --vi --no-open "$T/en.md" 2>/dev/null)
is "only the failed piece is sent again" "$(calls)" 1
has "translated heading keeps the original anchor" 'id="hello-two"'
has "heading translated" "Xin chào two"
has "code block untouched" '</span>Hello'
has "link to the original" "Xem bản gốc"
no "no leftover code marker" "⟦"
: > "$T/calls"; "$S" --vi --no-open "$T/en.md" >/dev/null 2>&1; is "second run sends nothing" "$(calls)" 0
{ printf '| h | i |\n|---|---|\n'; for i in $(seq 200); do printf '| Hello row %s | [l](x%s.md) |\n' "$i" "$i"; done; } > "$T/big.md"
: > "$T/calls"; P=$("$S" --vi --no-open "$T/big.md" 2>/dev/null)
is "long table is sent in parts" "$([ "$(calls)" -gt 1 ] && echo yes)" yes
is "long table stays one table with every row" "$(grep -c '<table>' "$P") $(grep -c 'Xin chào row' "$P")" "1 200"
printf 'Tiếng Việt đã có sẵn đầy đủ dấu rồi\n' > "$T/vn.md"; : > "$T/calls"; "$S" --vi --no-open "$T/vn.md" >/dev/null 2>&1; is "Vietnamese file is not sent" "$(calls)" 0
exit $fail
