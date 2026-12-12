#!/usr/bin/env node
// check-mock-render.mjs <mock.html> [--allow-demo]
// Shell v2 mock: validates the MOCK declaration and renders EVERY combination of its axes in a stub stage.
// Fails on: bad declaration (including a missing `replaces`), a render that throws, an empty stage, "undefined" / "NaN" / "[object Object]",
// an emoji or em dash in the rendered text, or a render that mutates S.
// Does not run in a browser: layout, fit and CSS are not covered. Open the page to see those.
import { readFileSync } from 'node:fs';
import vm from 'node:vm';

const [file, ...flags] = process.argv.slice(2);
if (!file) { console.error('dùng: check-mock-render.mjs <mock.html> [--allow-demo]'); process.exit(2); }
const allowDemo = flags.includes('--allow-demo');
const html = readFileSync(file, 'utf8');

const start = html.indexOf('/* ---------- MOCK: declaration');
const end = html.indexOf('/* ---------- SHELL (do not edit) ---------- */', start);
if (start < 0 || end < 0) { console.log(`❌ ${file}: không tìm thấy khối MOCK declaration`); process.exit(1); }
const code = html.slice(start, end);

const RESERVED = ['size', 'ref', 'fit', 'capture', 'bar'];
const errors = [];
const fail = m => errors.push(m);

let MOCK;
try {
  MOCK = vm.runInNewContext(`${code}\n;MOCK`, {}, { timeout: 2000 });
} catch (e) { console.log(`❌ ${file}: khai báo MOCK lỗi khi chạy: ${e.message}`); process.exit(1); }

const isStr = v => typeof v === 'string' && v.trim() !== '';
if (!isStr(MOCK.title)) fail('title thiếu');
if (!allowDemo && /^DEMO\b/.test(MOCK.title || '')) fail('title còn là DEMO: chưa thay bằng mock thật');
if (!Array.isArray(MOCK.axes) || !MOCK.axes.length) fail('axes trống');
const axes = Array.isArray(MOCK.axes) ? MOCK.axes : [];
const keys = new Set();
for (const a of axes) {
  const [k, n, o] = a;
  if (!isStr(k) || !isStr(n) || !Array.isArray(o) || !o.length) { fail(`trục sai dạng: ${JSON.stringify(a)?.slice(0, 80)}`); continue; }
  if (keys.has(k)) fail(`khóa trục trùng: ${k}`); keys.add(k);
  if (RESERVED.includes(k)) fail(`trục dùng khóa dành riêng: ${k}`);
  const vals = new Set();
  for (const [v, t] of o) {
    if (!isStr(v) || !isStr(t)) fail(`giá trị hoặc nhãn rỗng ở trục ${k}`);
    if (vals.has(v)) fail(`giá trị trùng ở trục ${k}: ${v}`); vals.add(v);
  }
}
if (MOCK.main !== undefined && (!Array.isArray(MOCK.main) || MOCK.main.some(k => !keys.has(k)))) fail('main chứa khóa không phải trục');
const valid = (k, v) => axes.find(a => a[0] === k)?.[2].some(o => o[0] === v);
if (!Array.isArray(MOCK.presets) || !MOCK.presets.length) fail('presets trống');
else {
  const names = new Set();
  MOCK.presets.forEach(([name, p], i) => {
    if (!isStr(name)) fail(`preset ${i + 1} thiếu tên`);
    if (names.has(name)) fail(`tên preset trùng: ${name}`); names.add(name);
    for (const [k, v] of Object.entries(p || {})) if (k !== 'size' && !valid(k, v)) fail(`preset "${name}": ${k}=${v} không hợp lệ`);
  });
  for (const k of keys) if (!valid(k, MOCK.presets[0][1]?.[k])) fail(`preset đầu (đề xuất) thiếu giá trị hợp lệ cho ${k}`);
}
if (!Array.isArray(MOCK.notShown) || !MOCK.notShown.length) fail('notShown trống: liệt kê điều mock chưa vẽ');
else MOCK.notShown.forEach(t => { if (!isStr(t) || !t.includes('→')) fail(`notShown cần "điều chưa vẽ → hành vi dự kiến": ${String(t).slice(0, 60)}`); });
if (MOCK.reference != null && !(isStr(MOCK.reference.src) && isStr(MOCK.reference.keep))) fail('reference cần { src, keep }');
if (typeof MOCK.render !== 'function') fail('render không phải hàm');
// replaces: null for a new surface, or the existing screen this mock replaces and what happens to each of its controls.
// Why: a redesign that silently dropped settings (2026-12-12 Settings mock) only surfaced in a later review.
if (MOCK.replaces === undefined) fail('replaces thiếu: null nếu là màn mới, hoặc { screen, kept: [...], dropped: [...] } nếu thay màn đang có');
else if (MOCK.replaces !== null) {
  const r = MOCK.replaces;
  if (!isStr(r.screen)) fail('replaces.screen thiếu: màn hoặc file đang có mà mock thay');
  if (!Array.isArray(r.kept) || !r.kept.length || !r.kept.every(isStr)) fail('replaces.kept cần liệt kê mọi control/chức năng của màn cũ được giữ (ở đâu trong mock)');
  if (!Array.isArray(r.dropped)) fail('replaces.dropped cần là mảng ([] nếu không bỏ gì)');
  // departsFrom: how the new direction differs from the old layout (structure, not colour). Why: the
  // 2026-12-12 Settings mock kept the old frame and only restyled it; nobody had to say what changed.
  if (!isStr(r.departsFrom) || r.departsFrom.trim().split(/\s+/).length < 6)
    fail('replaces.departsFrom missing: one sentence (6+ words) on how the layout departs from the old screen (structure, steps or grouping, not colour)');
  // map: mock state → old screens it replaces, used by mock-inventory.mjs and mock-gate.mjs.
  if (r.map !== undefined) {
    if (!r.map || typeof r.map !== 'object' || Array.isArray(r.map)) fail('replaces.map must be { "axis=value": ["old screen", ...] }');
    else for (const [q, olds] of Object.entries(r.map)) {
      if (!Array.isArray(olds) || !olds.length || !olds.every(isStr)) fail(`replaces.map["${q}"] must list old screen names`);
      for (const [k, v] of new URLSearchParams(q)) if (!valid(k, v)) fail(`replaces.map key "${q}": ${k}=${v} is not an axis value`);
    }
  }
  else r.dropped.forEach(t => { if (!isStr(t) || !/→\s*(owner OK|chủ OK|hỏi|asked)/i.test(t)) fail(`replaces.dropped cần "chức năng → owner OK YYYY-MM-DD" hoặc "→ hỏi": ${String(t).slice(0, 60)}`); });
}
const glanceOk = g => Array.isArray(g) && g.length === 2 && g.every(isStr);
if (typeof MOCK.firstGlance !== 'function' && !glanceOk(MOCK.firstGlance)) fail('firstGlance cần [điều mắt thấy đầu tiên, thứ hai] hoặc hàm (S) => [..]');

if (errors.length) { console.log(`❌ ${file}`); errors.slice(0, 12).forEach(e => console.log('   - ' + e)); process.exit(1); }

// every combination
const lists = axes.map(a => a[2].map(o => o[0]));
const total = lists.reduce((n, l) => n * l.length, 1);
if (total > 20000) { console.log(`❌ ${file}: ${total} tổ hợp (tối đa 20000), bớt trục hoặc giá trị`); process.exit(1); }
const EMOJI = /\p{Extended_Pictographic}/u, BAD = /undefined|NaN|\[object Object\]/;
const failures = [];
const note = (S, msg) => { if (failures.length < 6) failures.push(`${msg}\n       ?${new URLSearchParams(S)}`); };
let count = 0;
const walk = (i, S) => {
  if (i === axes.length) {
    count++;
    const frozen = { ...S, size: 'regular' }, snap = JSON.stringify(frozen);
    const stage = { innerHTML: '', dataset: {}, style: {}, classList: { add() {}, remove() {}, toggle() {} }, setAttribute() {}, append() {} };
    try { MOCK.render(frozen, stage); } catch (e) { return note(S, `render lỗi: ${e.message}`); }
    const out = String(stage.innerHTML || '');
    if (!out.trim()) return note(S, 'stage rỗng');
    const text = out.replace(/<[^>]*>/g, ' ');
    if (BAD.test(text)) note(S, `chữ lạ trong kết quả: ${text.match(BAD)[0]}`);
    if (EMOJI.test(text)) note(S, 'có emoji trong kết quả (dùng icon từ thư viện)');
    if (text.includes('—')) note(S, 'có em dash trong copy hiển thị');
    if (JSON.stringify(frozen) !== snap) note(S, 'render sửa S');
    if (typeof MOCK.firstGlance === 'function') {
      let g; try { g = MOCK.firstGlance({ ...frozen }); } catch (e) { return note(S, `firstGlance lỗi: ${e.message}`); }
      if (!glanceOk(g)) note(S, 'firstGlance không trả đúng 2 chuỗi');
    }
    return;
  }
  const [k] = axes[i];
  for (const v of lists[i]) walk(i + 1, { ...S, [k]: v });
};
walk(0, {});
if (failures.length) { console.log(`❌ ${file}: ${failures.length}+ tổ hợp lỗi (đã chạy ${count}/${total})`); failures.forEach(f => console.log('   - ' + f)); process.exit(1); }
console.log(`✅ ${file} (render ${count} tổ hợp)`);
