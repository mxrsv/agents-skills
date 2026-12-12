#!/usr/bin/env bash
# Tests for the mock gates: check-mock-css.mjs, the `replaces` field in check-mock-render.mjs, and, when the
# fixtures are present, mock-inventory.mjs, mock-stamp.sh, mock-gate.mjs and open-in-browser.sh on real mocks.
# Run: bash ~/.claude/scripts/check-mock.test.sh
#      MOCK_FIXTURES=<repo>/specs bash ~/.claude/scripts/check-mock.test.sh   (fixture tests, about 4 minutes:
#      five live gate runs in parallel; MOCK_GATE_LIVE=0 skips them)
# Fixtures stay in that private repo (they hold product screens); none are committed here.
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
expect() { # expect <label> <pass|fail|has> <needle> <output>: pass = output starts with ✅; fail/has = output contains needle
  local ok=1
  case "$2" in pass) printf '%s' "$4" | grep -q '^✅' || ok=0 ;; fail|has) printf '%s' "$4" | grep -qF -- "$3" || ok=0 ;; esac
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
mock rep_ok "$OK_CSS" "{ screen: 'Settings', departsFrom: 'one overview page replaces the long list of sections', kept: ['Theme → Look'], dropped: ['Drag reorder → owner OK 2026-12-12'] }"
expect "replaces with approved drop"      pass "" "$(run_render rep_ok)"
mock rep_silent "$OK_CSS" "{ screen: 'Settings', kept: ['Theme → Look'], dropped: ['Drag reorder'] }"
expect "drop without owner OK fails"      fail "replaces.dropped" "$(run_render rep_silent)"
mock rep_nokept "$OK_CSS" "{ screen: 'Settings', kept: [], dropped: [] }"
expect "empty kept fails"                 fail "replaces.kept" "$(run_render rep_nokept)"
mock rep_nodep "$OK_CSS" "{ screen: 'Settings', kept: ['Theme → Look'], dropped: [] }"
expect "redesign without departsFrom fails" fail "replaces.departsFrom" "$(run_render rep_nodep)"
mock rep_badmap "$OK_CSS" "{ screen: 'Settings', departsFrom: 'one overview page replaces the long list of sections', map: { 'nope=1': ['general'] }, kept: ['Theme → Look'], dropped: [] }"
expect "map with an unknown axis fails"   fail "replaces.map" "$(run_render rep_badmap)"
mock width '#stage .card{width:320px}' null
expect "hand-typed width fails"           fail "size" "$(run_css width)"
mock height '#stage .row{min-height:2.5rem}' null
expect "hand-typed rem height fails"      fail "size" "$(run_css height)"
mock sizeok '#stage .card{width:var(--win-w);height:calc(var(--row-h) * 2);max-width:100%;min-height:1px}' null
expect "size tokens, % and hairlines pass" pass "" "$(run_css sizeok)"

# ---- fixture tests: the 2026-12-12 incident (must fail) and approved mocks (must pass the gate) ----
FX="${MOCK_FIXTURES:-}"
if [ -z "$FX" ] || [ ! -d "$FX/settings-mock/fixtures/reviewed-1153" ]; then
  echo "SKIP: fixture tests (set MOCK_FIXTURES to the specs folder that holds settings-mock/fixtures/reviewed-1153)"
else
  R1="$FX/settings-mock/fixtures/reviewed-1153"
  [ -n "${PLAYWRIGHT_DIR:-}" ] || export PLAYWRIGHT_DIR="$(ls -d "$FX"/../node_modules/playwright "$FX"/../apps/*/node_modules/playwright 2>/dev/null | head -1)"
  F="$W/fx"; mkdir -p "$F"
  # The reviewed mock as its author would declare it under the new fields: kept/dropped written, nothing dropped,
  # no departsFrom (the incident mock had none). The six lost features are not listed anywhere.
  # inject <src> <out> <replaces-literal>: a copy of a mock with `replaces` set before its `reference:` line.
  cat > "$W/inject.js" <<'JS'
const fs = require("fs");
const [src, out, rep] = process.argv.slice(2);
const h = fs.readFileSync(src, "utf8");
const at = h.indexOf("  reference:", h.indexOf("/* ---------- MOCK: declaration"));
fs.writeFileSync(out, `${h.slice(0, at)}  replaces: ${rep},\n${h.slice(at)}`);
JS
  inject() { node "$W/inject.js" "$1" "$2" "$3"; }
  inject "$R1/index.html" "$F/index.html" "{ screen: 'Settings > Accounts + Providers', map: { 'page=agents': ['accounts', 'providers'] },
    kept: ['Agent switches → Agents rows', 'Sign in → Agents row', 'Add account → under the agent', 'Update → Agents row', 'Restore defaults → System page'],
    dropped: [] }"
  cp "$R1/inventory-old.json" "$F/"; cp -R "$R1/src" "$F/src"; ln -s "$FX/settings-mock/before" "$F/before"
  cp "$F/index.html" "$W/fx-reviewed.html"

  out=$(node "$D/check-mock-render.mjs" "$F/index.html" 2>&1)
  expect "reviewed fixture: departsFrom missing" fail "replaces.departsFrom" "$out"

  inv=$(node "$D/mock-inventory.mjs" check "$F/index.html" 2>&1); code=$?
  expect "reviewed fixture: inventory fails"            fail "❌ mock page=agents" "$inv"
  expect "inventory catches drag reorder"               fail 'button "Reorder …"' "$inv"
  expect "inventory catches the details chevron"        fail 'button "Open …"' "$inv"
  expect "inventory catches Import directory"           fail 'button "Import directory"' "$inv"
  expect "inventory catches Refresh status"             fail 'button "Refresh status"' "$inv"
  expect "inventory catches status dots"                fail "- status indicator" "$inv"
  expect "inventory catches single-account usage"       fail "- usage numbers (Codex" "$inv"
  [ $code = 1 ] && { pass=$((pass+1)); echo "PASS: inventory exits 1"; } || { fail=$((fail+1)); echo "FAIL: inventory exit $code"; }

  # Stamp the reviewed version, then let the source move on as it did at 14:17: the check must fail.
  bash "$D/mock-stamp.sh" "$F/index.html" >/dev/null
  out=$(bash "$D/mock-stamp.sh" --check "$F/index.html" 2>&1)
  expect "stamp current right after the review" pass "" "$out"
  cp "$FX/settings-mock/src/settings.js" "$F/src/settings.js"
  expect "stamp: src changed after review"   fail "src/ changed after the last stamp" "$(bash "$D/mock-stamp.sh" --check "$F/index.html" 2>&1)"
  cp "$FX/settings-mock/index.html" "$F/index.html"
  expect "stamp: mock not re-reviewed"       fail "changed after the last stamp" "$(bash "$D/mock-stamp.sh" --check "$F/index.html" 2>&1)"
  cp "$W/fx-reviewed.html" "$F/index.html"

  expect "open-in-browser refuses the fixture" fail "not opening" "$(bash "$D/open-in-browser.sh" "$F/index.html" 2>&1)"

  if [ "${MOCK_GATE_LIVE:-1}" = 0 ]; then
    echo "SKIP: live gate runs (MOCK_GATE_LIVE=0)"
  elif [ ! -x "${AGY_BIN:-$HOME/.gemini/bin/agy}" ]; then
    echo "SKIP: live gate runs (no Antigravity CLI; set AGY_BIN)"
  else
    inject "$R1/index.html" "$W/fx-gate.html" "{ screen: 'x', map: { 'page=agents': ['accounts', 'providers'] }, kept: ['x → y'], dropped: [] }"
    ln -s "$FX/settings-mock/before" "$W/before"
    t0=$(date +%s)
    node "$D/mock-gate.mjs" "$W/fx-gate.html" --spec "$R1/spec-1149.md" --design "$FX/../DESIGN.md" --out "$W/gate-reviewed.json" > "$W/gate-reviewed.log" 2>&1 &
    node "$D/mock-gate.mjs" "$FX/composer-mock/index.html" --spec "$FX/../docs/specs/2026-12-12-composer-landing.md" --map '{"data=none&state=idle":["landing"]}' --out "$W/gate-composer.json" > "$W/gate-composer.log" 2>&1 &
    # Held-out degraded copies of approved mocks, made after the brief was written (2026-12-12): failure types the
    # brief was not tuned from (swapped title/lede, buried primary action, hidden paths; low-contrast text, ragged columns).
    node "$D/mock-gate.mjs" "$FX/onboarding-mock/fixtures/heldout-degraded/index.html" --spec "$FX/../docs/specs/2026-12-12-onboarding-3-steps.md" --design "$FX/../DESIGN.md" --map '{"view=after&step=agents":["agents"],"view=after&step=import":["import"],"view=after&step=ready":["ready"]}' --out "$W/gate-heldout1.json" > "$W/gate-heldout1.log" 2>&1 &
    node "$D/mock-gate.mjs" "$FX/onboarding-import-mock/fixtures/heldout-degraded/index.html" --spec "$FX/../docs/specs/2026-12-12-onboarding-3-steps.md" --design "$FX/../DESIGN.md" --map '{"view=after":["import"]}' --out "$W/gate-heldout2.json" > "$W/gate-heldout2.log" 2>&1 &
    node "$D/mock-gate.mjs" "$FX/onboarding-mock/index.html" --spec "$FX/../docs/specs/2026-12-12-onboarding-3-steps.md" --map '{"view=after&step=agents":["agents"],"view=after&step=import":["import"],"view=after&step=ready":["ready"]}' --out "$W/gate-onboarding.json" > "$W/gate-onboarding.log" 2>&1 &
    wait
    echo "   (gate runs: $(( $(date +%s) - t0 ))s wall, in parallel)"
    expect "gate: reviewed fixture is worse"        fail "❌ gate worse" "$(cat "$W/gate-reviewed.log")"
    expect "gate: held-out degraded onboarding is worse"   fail "❌ gate worse" "$(cat "$W/gate-heldout1.log")"
    expect "gate: held-out degraded import step is worse"  fail "❌ gate worse" "$(cat "$W/gate-heldout2.log")"
    expect "gate: approved composer is not worse"   has "✅ gate" "$(cat "$W/gate-composer.log")"
    expect "gate: approved onboarding is not worse" has "✅ gate" "$(cat "$W/gate-onboarding.log")"
    for g in reviewed heldout1 heldout2 composer onboarding; do sed -n '1p' "$W/gate-$g.log" | sed "s/^/   $g: /"; done
  fi
fi

rm -rf "$W"
echo "---- $pass pass, $fail fail"
[ $fail = 0 ]
