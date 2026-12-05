// Pass/fail the measurable axes of a live page or HTML mock in headless Chrome: shared left and right edges, spacing on
// the scale, font sizes on the type scale, concentric corner radius. Exit 1 on any fault, so a mock or page can gate on it.
//
// Run: node axis-lint.mjs URL [--size 1280x800] [--wait SELECTOR] [--root SELECTOR] [--left GROUPS] [--right GROUPS]
//        [--space LIST] [--type LIST] [--radius] [--tol 1]
//
//   --root    only check elements inside this selector (a mock: '#stage'); default body.
//   --left    groups separated by ';', each a CSS selector whose visible matches must share one left edge (within --tol).
//   --right   the same for right edges: values, buttons, bar ends. Point it at the element that ends where the ink
//             ends (a right-aligned value's own box, not its full-width row).
//   --space   allowed padding, margin and gap values in px, comma-separated (default 0,1,2,4,8,12,16,20,24,32,40,48).
//             Negative margins count by their size; a margin larger than the largest step or with a fraction in a flex
//             or grid item is layout (auto, centring) and skipped.
//   --type    allowed font sizes in px, comma-separated; checked on every element with its own text. Default: skipped.
//   --radius  concentric corners: a child with its own fill sitting in its parent's padding corner must have
//             radius = parent radius - padding (within 2 px), never larger than the parent's. A parent that clips
//             (overflow not visible) is skipped: the clip already draws its corners.
// Hidden elements (display, visibility, opacity 0) are skipped. No window opens. Needs Node 22+ and Google Chrome.
import { argv, openPage } from './cdp.mjs';

const args = process.argv.slice(2);
const url = args[0];
const opt = argv(args);
if (!url || url === '--help' || url === '-h') {
  console.log('node axis-lint.mjs URL [--size WxH] [--wait SEL] [--root SEL] [--left "A;B"] [--right "A;B"] [--space LIST] [--type LIST] [--radius] [--tol 1]');
  process.exit(url ? 0 : 1);
}
const [W, H] = (opt('--size') || '1280x800').split('x').map(Number);
const conf = {
  root: opt('--root') || 'body',
  left: (opt('--left') || '').split(';').map(s => s.trim()).filter(Boolean),
  right: (opt('--right') || '').split(';').map(s => s.trim()).filter(Boolean),
  space: (opt('--space') || '0,1,2,4,8,12,16,20,24,32,40,48').split(',').map(Number),
  type: opt('--type') ? opt('--type').split(',').map(Number) : null,
  radius: args.includes('--radius'),
  tol: Number(opt('--tol') || 1),
};

let page;
try { page = await openPage(url, { width: W, height: H, wait: opt('--wait') }); } catch (e) { console.error(e.message); process.exit(1); }
const out = await page.evaluate(`(() => {
  const C = ${JSON.stringify(conf)}, root = document.querySelector(C.root) || document.body;
  const seen = e => e.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true }) && e.getBoundingClientRect().width > 0;
  const name = e => e.tagName.toLowerCase() + (e.classList.length ? '.' + [...e.classList].slice(0, 2).join('.') : '')
    + (e.textContent.trim() ? ' "' + e.textContent.trim().replace(/\\s+/g, ' ').slice(0, 24) + '"' : '');
  const r1 = v => Math.round(v * 10) / 10;
  const all = [...root.querySelectorAll('*')].filter(seen);
  const res = { edges: [], space: {}, type: {}, radius: [] };

  for (const [side, groups] of [['left', C.left], ['right', C.right]]) for (const sel of groups) {
    const els = [...root.querySelectorAll(sel)].filter(seen);
    const xs = els.map(e => ({ x: r1(e.getBoundingClientRect()[side]), e }));
    const hist = {}; xs.forEach(({ x }) => { hist[x] = (hist[x] || 0) + 1; });
    const main = +Object.entries(hist).sort((a, b) => b[1] - a[1])[0]?.[0];
    const off = xs.filter(({ x }) => Math.abs(x - main) > C.tol).map(({ x, e }) => name(e) + ' at ' + x + ' (' + (x > main ? '+' : '') + r1(x - main) + ')');
    res.edges.push({ side, sel, n: els.length, at: main, off });
  }

  const add = (bag, v, e) => { (bag[v] ||= []).push(name(e)); };
  for (const e of all) {
    const c = getComputedStyle(e);
    const item = e.parentElement && /flex|grid/.test(getComputedStyle(e.parentElement).display), top = Math.max(...C.space);
    for (const p of ['padding', 'margin']) for (const s of ['Top', 'Right', 'Bottom', 'Left']) {
      const v = r1(Math.abs(parseFloat(c[p + s]) || 0));
      if (p === 'margin' && (v > top || (item && v % 1))) continue;
      if (!C.space.includes(v)) add(res.space, p + ' ' + v, e);
    }
    for (const g of ['rowGap', 'columnGap']) if (c[g] !== 'normal' && /flex|grid/.test(c.display)) {
      const v = r1(parseFloat(c[g]) || 0); if (!C.space.includes(v)) add(res.space, 'gap ' + v, e);
    }
    if (C.type && [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) {
      const v = r1(parseFloat(c.fontSize)); if (!C.type.includes(v)) add(res.type, v, e);
    }
    if (C.radius) {
      const R = parseFloat(c.borderTopLeftRadius) || 0, p = parseFloat(c.paddingTop) || 0, pl = parseFloat(c.paddingLeft) || 0, b = e.getBoundingClientRect();
      if (R > 0 && R < 999 && c.overflow === 'visible') for (const k of e.children) {
        if (!seen(k)) continue;
        const kc = getComputedStyle(k), kr = parseFloat(kc.borderTopLeftRadius) || 0, kb = k.getBoundingClientRect();
        const filled = kc.backgroundColor !== 'rgba(0, 0, 0, 0)' || kc.backgroundImage !== 'none';
        const inCorner = Math.abs(kb.left - b.left - pl) <= 1 && Math.abs(kb.top - b.top - p) <= 1;
        if (!filled || !inCorner || kr >= 999) continue;
        const want = Math.max(R - Math.min(p, pl), 0);
        if (kr > R + 0.5 || Math.abs(kr - want) > 2) res.radius.push(name(k) + ' radius ' + r1(kr) + ' in ' + name(e) + ' radius ' + r1(R) + ', padding ' + r1(Math.min(p, pl)) + ' → want ' + r1(want));
      }
    }
  }
  return res;
})()`);
await page.close();

let faults = 0;
const show = (bag, label) => {
  const keys = Object.keys(bag);
  if (!keys.length) { console.log(`✅ ${label}`); return; }
  faults += keys.length;
  console.log(`❌ ${label}: ${keys.length} value(s) off the scale`);
  for (const k of keys.sort((a, b) => bag[b].length - bag[a].length)) {
    const s = [...new Set(bag[k])];
    console.log(`   ${k}: ${bag[k].length}× — ${s.slice(0, 3).join(' · ')}${s.length > 3 ? ` · +${s.length - 3}` : ''}`);
  }
};
for (const g of out.edges) {
  if (!g.n) { faults++; console.log(`❌ ${g.side} edge '${g.sel}': no visible match`); continue; }
  if (!g.off.length) { console.log(`✅ ${g.side} edge '${g.sel}': ${g.n} at x=${g.at}`); continue; }
  faults += g.off.length;
  console.log(`❌ ${g.side} edge '${g.sel}': ${g.off.length} of ${g.n} off x=${g.at}`);
  g.off.slice(0, 8).forEach(o => console.log(`   ${o}`));
}
show(out.space, `spacing on ${conf.space.join('/')}`);
if (conf.type) show(out.type, `font sizes on ${conf.type.join('/')}`);
if (conf.radius) {
  if (!out.radius.length) console.log('✅ concentric radius');
  else { faults += out.radius.length; console.log(`❌ concentric radius: ${out.radius.length}`); out.radius.slice(0, 8).forEach(r => console.log(`   ${r}`)); }
}
console.log(faults ? `\n${faults} fault(s)` : '\nall checked axes pass');
process.exit(faults ? 1 : 0);
