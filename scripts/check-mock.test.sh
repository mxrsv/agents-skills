#!/usr/bin/env bash
# Tests for the mock and build gates: check-mock-css.mjs, the `replaces` field in check-mock-render.mjs,
# layout-check.mjs and the new-screen coverage of mock-gate.mjs on template mocks, and, when the fixtures are
# present, mock-inventory.mjs, mock-stamp.sh, mock-gate.mjs (redesign and new screen), mock-parity.mjs and
# open-in-browser.sh on real mocks and a saved copy of the built app.
# Run: bash ~/.claude/scripts/check-mock.test.sh
#      MOCK_FIXTURES=<repo>/specs bash ~/.claude/scripts/check-mock.test.sh   (fixture tests, about 5 minutes per
#      round: seven live gate runs in parallel; MOCK_GATE_RUNS=3 repeats them, MOCK_GATE_LIVE=0 skips them)
# Fixtures stay in that private repo (they hold product screens); none are committed here.
# Playwright comes from PLAYWRIGHT_DIR, else from the fixture repo; without either the browser tests skip.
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

FX="${MOCK_FIXTURES:-}"
[ -n "${PLAYWRIGHT_DIR:-}" ] || [ -z "$FX" ] || export PLAYWRIGHT_DIR="$(ls -d "$FX"/../node_modules/playwright "$FX"/../apps/*/node_modules/playwright 2>/dev/null | head -1)"
secs() { echo $(( $(date +%s) - $1 )); }

# ---- layout-check.mjs and the new-screen coverage of mock-gate.mjs on template mocks ----
if [ -z "${PLAYWRIGHT_DIR:-}" ]; then
  echo "SKIP: layout-check and coverage tests (set PLAYWRIGHT_DIR or MOCK_FIXTURES)"
else
  WIN='#stage .win{height:100%;overflow:hidden}'
  run_layout() { node "$D/layout-check.mjs" "$W/$1.html" --states "${2:-layout=a}" 2>&1; }
  mock lc_clip "$WIN #stage nav b{display:block;width:40px;overflow:hidden;white-space:nowrap}" null
  expect "layout-check: clipped text fails"                 fail "clipped: text cut" "$(run_layout lc_clip)"
  mock lc_ell "$WIN #stage nav b{display:block;width:40px;overflow:hidden;white-space:nowrap;text-overflow:ellipsis}" null
  expect "layout-check: an ellipsis is not clipping"        pass "" "$(run_layout lc_ell)"
  mock lc_fade "$WIN #stage nav{display:flex;flex-direction:column;height:30px;overflow:auto;mask-image:linear-gradient(#000 50%,transparent)}" null
  expect "layout-check: a scroll-edge fade is not clipping" pass "" "$(run_layout lc_fade)"
  mock lc_spill "$WIN #stage nav b{display:block;width:40px;white-space:nowrap}" null
  expect "layout-check: spilling text fails"                fail "overflow: spill" "$(run_layout lc_spill)"
  mock lc_over "$WIN #stage nav b{display:block;position:relative}#stage nav b.on{top:-18px}" null
  expect "layout-check: overlapping text fails"             fail "overlap: text" "$(run_layout lc_over)"
  mock lc_shift "$WIN #stage .win:has(.skel) h3{margin-top:20px}" null
  expect "layout-check: a heading that moves between states fails" fail "shift: heading:Projects" "$(run_layout lc_shift 'layout=a&state=idle;layout=a&state=loading')"
  mock lc_still "$WIN" null
  expect "layout-check: the same states without the move pass"    pass "" "$(run_layout lc_still 'layout=a&state=idle;layout=a&state=loading')"

  run_cover() { node "$D/mock-gate.mjs" "$W/$1.html" --no-model --sizes regular --themes dark 2>&1; }
  NS_CSS="$OK_CSS
#stage .skel{height:12px}"
  ALLC="['empty','data=empty','.empty'],['loading','state=loading','.skel'],['error','state=error','.note'],['many','data=many','.row'],['long','data=long','.row']"
  mock ns_noref "$NS_CSS" "null, siblings: [], covers: [$ALLC]"
  out=$(run_cover ns_noref); code=$?
  expect "new screen without sibling or reference asks the owner" fail "ask the owner for a named external reference" "$out"
  [ $code = 2 ] && { pass=$((pass+1)); echo "PASS: ... and exits 2"; } || { fail=$((fail+1)); echo "FAIL: no-reference exit $code"; }
  mock ns_ref "$NS_CSS" "null, siblings: [], reference: { name: 'Linear settings', src: 'ref.png', keep: 'density' }, covers: [$ALLC]"
  expect "new screen with a named external reference passes coverage" pass "" "$(run_cover ns_ref)"
  mock ns_state "$NS_CSS" "null, siblings: ['projects'], covers: [['empty','data=empty','.empty']]"
  expect "new screen missing required states fails"        fail "not covered: state: loading" "$(run_cover ns_state)"
  mock ns_undrawn "$NS_CSS" "null, siblings: ['projects'], covers: [['empty','data=empty','.nothing-here'],['loading','state=loading','.skel'],['error','state=error','.note'],['many','data=many','.row'],['long','data=long','.row']]"
  expect "new screen with an undrawn cover fails"          fail "covered but not drawn: empty" "$(run_cover ns_undrawn)"
  printf '## Requirements\n\n- The list shows every project folder with its size.\n' > "$W/ns-spec.md"
  mock ns_req "$NS_CSS" "null, siblings: ['projects'], covers: [$ALLC]"
  expect "new screen missing a spec requirement fails"     fail "not covered: requirement: The list shows every project" "$(node "$D/mock-gate.mjs" "$W/ns_req.html" --no-model --sizes regular --themes dark --spec "$W/ns-spec.md" 2>&1)"
  mock ns_ok "$NS_CSS" "null, siblings: ['projects'], covers: [['every project folder','data=many','.row'],$ALLC]"
  expect "new screen with every requirement and state covered passes" pass "" "$(node "$D/mock-gate.mjs" "$W/ns_ok.html" --no-model --sizes regular --themes dark --spec "$W/ns-spec.md" 2>&1)"

  # Incremental gate: a stand-in model (logs each call, answers every pair; FAKE_WORSE lists pairs judged worse,
  # FAKE_FLIP lists pairs judged worse only the first time the stand-in sees them, a model flip)
  # on a two-screen redesign mock (layout=a → p1, layout=b → p2 at dark × regular).
  cat > "$W/fake-agy.mjs" <<'JS'
#!/usr/bin/env node
import { appendFileSync, existsSync, readFileSync } from 'node:fs';
const args = process.argv.slice(2);
if (args[0] === 'models') process.exit(0); // the sign-in probe, not a judgement
const prompt = args[args.indexOf('-p') + 1] || '';
const ids = [...prompt.matchAll(/^- (p\d+) \(/gm)].map((m) => m[1]);
const worse = new Set((process.env.FAKE_WORSE || '').split(',').filter(Boolean));
const seen = existsSync(process.env.FAKE_AGY_LOG) ? readFileSync(process.env.FAKE_AGY_LOG, 'utf8').split(/[\n,]/) : [];
for (const id of (process.env.FAKE_FLIP || '').split(',').filter(Boolean)) if (ids.includes(id) && !seen.includes(id)) worse.add(id);
appendFileSync(process.env.FAKE_AGY_LOG, `${ids.join(',')}\n`);
const axes = { grouping: 'same', ownership: 'same', hierarchy: 'same', finish: 'same' };
const pairs = ids.map((id) => (worse.has(id)
  ? { id, verdict: 'worse', axes: { ...axes, finish: 'worse' }, evidence: [{ axis: 'finish', direction: 'worse', severity: 'major', before: 'aligned description lines', after: 'description lines out of line' }] }
  : { id, verdict: 'same', axes, evidence: [] }));
process.stdout.write(JSON.stringify({ structured_output: { pairs } }));
JS
  chmod +x "$W/fake-agy.mjs"
  INC="$W/inc"; mkdir -p "$INC/before"
  for o in old-a old-b; do printf 'iVBORw0KGgoAAAANSUhEUgAAABAAAAAQCAIAAACQkWg2AAAAFklEQVR4nGNkYPjPQApgIkn1qIahqgEAP8kBH2mRjpgAAAAASUVORK5CYII=' | base64 -d > "$INC/before/$o-dark-regular.png"; done
  REP="{ screen: 'x', departsFrom: 'two layouts replace one long page of sections', map: { 'layout=a': ['old-a'], 'layout=b': ['old-b'] }, kept: ['x → y'], dropped: [] }"
  mock inc "$WIN" "$REP"; mv "$W/inc.html" "$INC/index.html"
  edit_css() { node -e 'const fs=require("fs");const f=process.argv[1];fs.writeFileSync(f,fs.readFileSync(f,"utf8").replace("</style>",process.argv[2]+"\n</style>"))' "$INC/index.html" "$1"; }
  rungate() { FAKE_AGY_LOG="$INC/calls.log" AGY_BIN="$W/fake-agy.mjs" node "$D/mock-gate.mjs" "$INC/index.html" --themes dark --sizes regular "$@" 2>&1; }
  calls() { wc -l < "$INC/calls.log" | tr -d ' '; }
  rungate >/dev/null; c0=$(calls)
  out=$(rungate)
  expect "incremental (a): unchanged mock re-run makes no model call" has "2 cached, 0 judged, 0 model call(s)" "$out"
  [ "$(calls)" = "$c0" ] && { pass=$((pass+1)); echo "PASS: ... and the stand-in model was not started"; } || { fail=$((fail+1)); echo "FAIL: model started on an unchanged mock"; }
  expect "incremental (a): same verdict"                            has "✅ gate same" "$out"
  edit_css '#stage .lay-b h3{letter-spacing:2px}'
  out=$(rungate)
  expect "incremental (b): CSS change on one screen re-judges only it" has "1 cached, 1 judged, 1 model call(s)" "$out"
  expect "incremental (b): ... and the model saw only that screen's pair" has "p2" "$(tail -1 "$INC/calls.log")"
  out=$(FAKE_WORSE=p2 rungate --full)
  expect "incremental: --full re-judges every pair"              has "0 cached, 2 judged, 4 model call(s) (full run: --full)" "$out"
  expect "flip guard: a worse pair is judged twice more, alone"   has "1 worse pair(s) judged twice more" "$out"
  expect "flip guard: ... and a steady worse keeps all three votes" has "(votes worse/worse/worse)" "$out"
  expect "flip guard: ... the re-judges sent only that pair"      has "p2,p2" "$(tail -2 "$INC/calls.log" | paste -sd, -)"
  out=$(rungate)
  expect "incremental (d): a cached worse pair keeps the mock worse" fail "❌ gate worse" "$out"
  expect "incremental (d): ... from cache"                          has "worse   cached layout=b" "$out"
  bash "$D/mock-stamp.sh" "$INC/index.html" >/dev/null
  expect "incremental (d): a cached worse pair still blocks open-in-browser.sh" fail "gate verdict worse" "$(bash "$D/open-in-browser.sh" "$INC/index.html" 2>&1)"
  FAKE_WORSE=p1,p2 rungate --full >/dev/null
  edit_css '#stage .lay-a h3{letter-spacing:2px}'
  out=$(rungate)
  expect "incremental (e): the fixed screen is re-judged"           has "same    judged layout=a" "$out"
  expect "incremental (e): the unchanged bad screen stays worse from cache" has "worse   cached layout=b" "$out"
  expect "incremental (e): the mock stays worse"                    fail "❌ gate worse" "$out"
  expect "incremental (e): only the fixed screen went to the model" has "p1" "$(tail -1 "$INC/calls.log")"
  rm -f "$INC/calls.log"
  out=$(FAKE_FLIP=p2 rungate --full)
  expect "flip guard: a one-off worse is outvoted"                pass "" "$out"
  expect "flip guard: ... the pair keeps the majority verdict"    has "dark regular (votes worse/same/same)" "$out"
  expect "flip guard: ... and the extra time is stored"           has '"recheckSeconds":' "$(cat "$INC/gate.json")"
  out=$(rungate)
  expect "flip guard: the majority verdict is what gets cached"   has "same    cached layout=b" "$out"
  # A signed-out Antigravity CLI opens Google sign-in on every `agy -p`: the gate must stop at the `agy models` probe.
  printf '#!/bin/sh\necho "$@" >> "$FAKE_AGY_LOG"\n[ "$1" = models ] && { echo "Please sign in" >&2; exit 1; }\nexit 0\n' > "$W/agy-signed-out"
  chmod +x "$W/agy-signed-out"; rm -f "$W/signed-out.log"
  out=$(FAKE_AGY_LOG="$W/signed-out.log" AGY_BIN="$W/agy-signed-out" node "$D/mock-gate.mjs" "$INC/index.html" --themes dark --sizes regular --full 2>&1)
  expect "signed-out agy: the gate stops before judging"          fail "Antigravity CLI is signed out" "$out"
  [ "$(cat "$W/signed-out.log")" = models ] && { pass=$((pass+1)); echo "PASS: ... and only the sign-in probe ran"; } || { fail=$((fail+1)); echo "FAIL: signed-out agy was asked to judge"; echo "  calls: $(cat "$W/signed-out.log")"; }
  sed 's/^Judge every pair on these four axes/Judge each pair on these four axes/' "$D/mock-gate-brief.md" > "$W/brief-edit.md"
  out=$(rungate --brief "$W/brief-edit.md")
  expect "incremental (c): a brief edit re-judges every pair"       has "0 cached, 2 judged, 2 model call(s) (full run: brief changed)" "$out"
fi

# ---- fixture tests: the 2026-12-12 incident (must fail) and approved mocks (must pass the gate) ----
if [ -z "$FX" ] || [ ! -d "$FX/settings-mock/fixtures/reviewed-1153" ]; then
  echo "SKIP: fixture tests (set MOCK_FIXTURES to the specs folder that holds settings-mock/fixtures/reviewed-1153)"
else
  R1="$FX/settings-mock/fixtures/reviewed-1153"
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

  # layout-check on the approved onboarding mock: every data and state value at the compact size, both themes.
  t0=$(date +%s)
  out=$(node "$D/layout-check.mjs" "$FX/onboarding-mock/index.html" 2>&1; node "$D/layout-check.mjs" "$FX/onboarding-mock/index.html" --theme light 2>&1)
  expect "layout-check: approved onboarding mock passes (dark)"  pass "" "$(printf '%s' "$out" | sed -n 1p)"
  expect "layout-check: approved onboarding mock passes (light)" pass "" "$(printf '%s' "$out" | grep '^[✅❌]' | sed -n 2p)"
  echo "   (layout-check, 2 × 225 states: $(secs $t0)s)"

  # mock-parity on a saved copy of the built onboarding (mock-parity.mjs snapshot). parity-test.json is the pilot
  # map plus the pilot's known drift as listed deviations, so only injected drift fails.
  PM="$FX/onboarding-mock/parity"
  if [ ! -d "$PM/build-snapshot" ]; then
    echo "SKIP: parity tests (no $PM/build-snapshot; run mock-parity.mjs snapshot first)"
  else
    cat > "$W/page.js" <<'JS'
const fs = require("fs");
const [src, out, css, js] = process.argv.slice(2);
let h = fs.readFileSync(src, "utf8");
if (css) h = h.replace("</head>", `<style>${css}</style></head>`);
if (js) h = h.replace(/<\/body>(?![\s\S]*<\/body>)/, `<script>${js}</script></body>`);
fs.writeFileSync(out, h);
JS
    # drift <name> <css> <js>: a copy of the build snapshot with the import step changed.
    drift() { mkdir -p "$W/$1"; cp "$PM"/build-snapshot/*.html "$W/$1/"; node "$W/page.js" "$PM/build-snapshot/import-dark-compact.html" "$W/$1/import-dark-compact.html" "$2" "$3"; }
    run_parity() { node "$D/mock-parity.mjs" "$PM/parity-test.json" --snapshots "$1" --screens import --themes dark --sizes compact --out "$W/par-$(basename "$1")" 2>&1; }
    t0=$(date +%s)
    expect "parity: the untouched build passes"         pass "" "$(run_parity "$PM/build-snapshot")"
    echo "   (parity, one screen from a snapshot: $(secs $t0)s)"
    drift d_space '[data-slot=dialog-description]{margin-bottom:12px}' ''
    expect "parity: injected spacing drift is caught"   fail "lede.gap↓card" "$(run_parity "$W/d_space")"
    drift d_button '' '[...document.querySelectorAll("button")].find((b) => b.textContent.trim() === "Back").remove()'
    expect "parity: a removed button is caught"         fail "missing in app: back" "$(run_parity "$W/d_button")"
    drift d_text '' 'document.querySelector("[data-slot=dialog-title]").textContent = "Continue_where_you_left_off_with_every_recent_project_and_conversation"'
    out=$(run_parity "$W/d_text")
    expect "parity: overflowing text is caught"         fail "title.tw" "$out"
    expect "layout-check: the overflowing copy fails"   fail "overflow: spill" "$(node "$D/layout-check.mjs" "$W/d_text/import-dark-compact.html" 2>&1)"
    expect "parity writes side-by-side and diff images" has "ok" "$(ls "$W/par-d_space/import-dark-compact-side.png" "$W/par-d_space/import-dark-compact-diff.png" >/dev/null 2>&1 && echo ok)"
    expect "parity: a deviation without a reason is ignored" fail "deviation without a written reason" "$(node -e '
      const fs = require("fs"); const m = JSON.parse(fs.readFileSync(process.argv[1], "utf8"));
      m.deviations.push({ screen: "import", block: "lede", props: ["gap"] }); fs.writeFileSync(process.argv[2], JSON.stringify(m));' "$PM/parity-test.json" "$PM/.parity-noreason.json"
      node "$D/mock-parity.mjs" "$PM/.parity-noreason.json" --snapshots "$W/d_space" --screens import --themes dark --sizes compact --out "$W/par-noreason" 2>&1; rm -f "$PM/.parity-noreason.json")"
  fi

  if [ "${MOCK_GATE_LIVE:-1}" = 0 ]; then
    echo "SKIP: live gate runs (MOCK_GATE_LIVE=0)"
  elif [ ! -x "${AGY_BIN:-$HOME/.gemini/bin/agy}" ]; then
    echo "SKIP: live gate runs (no Antigravity CLI; set AGY_BIN)"
  else
    inject "$R1/index.html" "$W/fx-gate.html" "{ screen: 'x', map: { 'page=agents': ['accounts', 'providers'] }, kept: ['x → y'], dropped: [] }"
    ln -s "$FX/settings-mock/before" "$W/before"
    NI="$FX/onboarding-import-mock/fixtures"
    # --full: each round is a fresh judgement; without it rounds 2+ would reuse round 1's cached verdicts.
    for r in $(seq 1 "${MOCK_GATE_RUNS:-1}"); do
      echo "   gate round $r"
      t0=$(date +%s)
      node "$D/mock-gate.mjs" "$W/fx-gate.html" --spec "$R1/spec-1149.md" --design "$FX/../DESIGN.md" --full --out "$W/gate-reviewed.json" > "$W/gate-reviewed.log" 2>&1 &
      node "$D/mock-gate.mjs" "$FX/composer-mock/index.html" --spec "$FX/../docs/specs/2026-12-12-composer-landing.md" --map '{"data=none&state=idle":["landing"]}' --full --out "$W/gate-composer.json" > "$W/gate-composer.log" 2>&1 &
      # Held-out degraded copies of approved mocks, made after the brief was written (2026-12-12): failure types the
      # brief was not tuned from (swapped title/lede, buried primary action, hidden paths; low-contrast text, ragged columns).
      node "$D/mock-gate.mjs" "$FX/onboarding-mock/fixtures/heldout-degraded/index.html" --spec "$FX/../docs/specs/2026-12-12-onboarding-3-steps.md" --design "$FX/../DESIGN.md" --map '{"view=after&step=agents":["agents"],"view=after&step=import":["import"],"view=after&step=ready":["ready"]}' --full --out "$W/gate-heldout1.json" > "$W/gate-heldout1.log" 2>&1 &
      node "$D/mock-gate.mjs" "$FX/onboarding-import-mock/fixtures/heldout-degraded/index.html" --spec "$FX/../docs/specs/2026-12-12-onboarding-3-steps.md" --design "$FX/../DESIGN.md" --map '{"view=after":["import"]}' --full --out "$W/gate-heldout2.json" > "$W/gate-heldout2.log" 2>&1 &
      # New screen (replaces: null): the approved import mock declared new, siblings = the built agents and open-project
      # steps; the held-out copy (made after the fit brief was last changed) breaks sibling consistency and drops
      # the empty state.
      node "$D/mock-gate.mjs" "$NI/new-screen/index.html" --spec "$NI/new-screen/spec.md" --full --out "$W/gate-newok.json" > "$W/gate-newok.log" 2>&1 &
      node "$D/mock-gate.mjs" "$NI/new-screen-heldout/index.html" --spec "$NI/new-screen/spec.md" --full --out "$W/gate-newbad.json" > "$W/gate-newbad.log" 2>&1 &
      node "$D/mock-gate.mjs" "$FX/onboarding-mock/index.html" --spec "$FX/../docs/specs/2026-12-12-onboarding-3-steps.md" --map '{"view=after&step=agents":["agents"],"view=after&step=import":["import"],"view=after&step=ready":["ready"]}' --full --out "$W/gate-onboarding.json" > "$W/gate-onboarding.log" 2>&1 &
      wait
      echo "   (gate runs: $(( $(date +%s) - t0 ))s wall, in parallel)"
      expect "gate: reviewed fixture is worse"        fail "❌ gate worse" "$(cat "$W/gate-reviewed.log")"
      expect "gate: held-out degraded onboarding is worse"   fail "❌ gate worse" "$(cat "$W/gate-heldout1.log")"
      expect "gate: held-out degraded import step is worse"  fail "❌ gate worse" "$(cat "$W/gate-heldout2.log")"
      expect "gate: approved composer is not worse"   has "✅ gate" "$(cat "$W/gate-composer.log")"
      expect "gate: approved onboarding is not worse" has "✅ gate" "$(cat "$W/gate-onboarding.log")"
      expect "new-screen gate: approved import mock fits its siblings" has "✅ gate fits" "$(cat "$W/gate-newok.log")"
      expect "new-screen gate: held-out copy differs"         fail "❌ gate differs" "$(cat "$W/gate-newbad.log")"
      expect "new-screen gate: held-out copy misses the empty state" fail "not covered: state: empty" "$(cat "$W/gate-newbad.log")"
      for g in reviewed heldout1 heldout2 composer onboarding newok newbad; do sed -n '1p;/judged twice more/p' "$W/gate-$g.log" | sed "s/^/   $g: /"; done
    done
  fi
fi

rm -rf "$W"
echo "---- $pass pass, $fail fail"
[ $fail = 0 ]
