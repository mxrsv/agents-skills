#!/usr/bin/env bash
# Tests for check-mock-css.mjs and the `replaces` field in check-mock-render.mjs.
# Run: bash ~/.claude/scripts/check-mock.test.sh
set -u
D="$(cd "$(dirname "$0")" && pwd)"
T="$D/../templates/mock-shell.html"
W=$(mktemp -d)
pass=0; fail=0

# mock <name> <css> <replaces-js>: a v2 mock from the template with its own CSS and a `replaces` value.
mock() {
  node -e '
    const fs = require("fs");
    const [tpl, out, css, rep] = process.argv.slice(1);
    let h = fs.readFileSync(tpl, "utf8");
    const cm = "/* ---------- MOCK: stage CSS (replace this demo) ---------- */";
    const a = h.indexOf(cm) + cm.length, b = h.indexOf("</style>", a);
    h = h.slice(0, a) + "\n" + css + "\n" + h.slice(b);
    h = h.replace("title: \x27DEMO · thay bằng mock thật\x27", "title: \x27Test mock\x27");
    h = h.replace(/  replaces: null,[^\n]*\n/, rep === "omit" ? "" : `  replaces: ${rep},\n`);
    fs.writeFileSync(out, h);
  ' "$T" "$W/$1.html" "$2" "$3"
}
run_css() { node "$D/check-mock-css.mjs" "$W/$1.html" 2>&1; }
run_render() { node "$D/check-mock-render.mjs" "$W/$1.html" 2>&1; }
expect() { # expect <label> <pass|fail> <needle> <output>
  local ok=1
  case "$2" in pass) printf '%s' "$4" | grep -q '^✅' || ok=0 ;; fail) printf '%s' "$4" | grep -qF "$3" || ok=0 ;; esac
  if [ $ok = 1 ]; then pass=$((pass+1)); echo "PASS: $1"; else fail=$((fail+1)); echo "FAIL: $1"; echo "  out: $4"; fi
}

OK_CSS='#stage{--ink:#fcfcfc;--r:12px}
#stage .card{border-radius:var(--radius-card);padding:var(--s3) 12px;gap:8px;box-shadow:0 0 0 1px var(--line)}
#stage .btn{background:var(--acc);border-radius:calc(var(--radius) - 2px)}
#stage .fade{mask-image:linear-gradient(#000,transparent)}'

mock clean "$OK_CSS" null
expect "clean CSS passes"                 pass "" "$(run_css clean)"
mock hex '#stage .card{color:#fff}' null
expect "hex colour fails"                 fail "hex" "$(run_css hex)"
mock rgb '#stage .card{box-shadow:0 1px 2px rgba(0,0,0,.2)}' null
expect "rgba shadow fails"                fail "hex" "$(run_css rgb)"
mock radius '#stage .card{border-radius:14px}' null
expect "hand-typed radius fails"          fail "radius" "$(run_css radius)"
mock space '#stage .card{padding:6px 12px}' null
expect "off-scale padding fails"          fail "6px" "$(run_css space)"
mock scale '/* mock-scale: space 6 12 */
#stage .card{padding:6px 12px}' null
expect "declared scale allows 6px"        pass "" "$(run_css scale)"
mock accent '#stage .row.hit{background:var(--tint)}' null
expect "accent fill on a row fails"       fail "accent" "$(run_css accent)"
mock allow '#stage .card{color:#fff} /* mock-lint: allow window frame stand-in */' null
expect "allow comment with reason passes" pass "" "$(run_css allow)"
mock allow2 '/* mock-lint: allow thumb matches the app switch */
#stage .sw{background:#fff}' null
expect "allow comment on the line before" pass "" "$(run_css allow2)"
mock noreason '#stage .card{color:#fff} /* mock-lint: allow */' null
expect "allow without a reason fails"     fail "hex" "$(run_css noreason)"

mock rep_missing "$OK_CSS" omit
expect "missing replaces fails"           fail "replaces thiếu" "$(run_render rep_missing)"
mock rep_ok "$OK_CSS" "{ screen: 'Settings', kept: ['Theme → Look'], dropped: ['Drag reorder → owner OK 2026-12-12'] }"
expect "replaces with approved drop"      pass "" "$(run_render rep_ok)"
mock rep_silent "$OK_CSS" "{ screen: 'Settings', kept: ['Theme → Look'], dropped: ['Drag reorder'] }"
expect "drop without owner OK fails"      fail "replaces.dropped" "$(run_render rep_silent)"
mock rep_nokept "$OK_CSS" "{ screen: 'Settings', kept: [], dropped: [] }"
expect "empty kept fails"                 fail "replaces.kept" "$(run_render rep_nokept)"

rm -rf "$W"
echo "---- $pass pass, $fail fail"
[ $fail = 0 ]
