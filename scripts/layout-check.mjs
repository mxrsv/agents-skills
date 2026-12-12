#!/usr/bin/env node
// layout-check.mjs <mock.html | app URL> [--size compact] [--theme dark] [--states "q1;q2"] [--fix view=after]
//                  [--shift state] [--steps steps.mjs] [--env '{"K":"v"}'] [--root sel] [--json report.json]
// Measures layout defects in the DOM at one window size (compact by default) instead of asking a model
// to spot them in screenshots: a model's reading of "clipped" flipped between runs (2026-12-12).
//   overflow  an element whose content is wider than it (scrollWidth > clientWidth) and spills out or
//             scrolls sideways; the page itself scrolling sideways.
//   clipped   text or a control partly cut by an ancestor that hides overflow. Not clipping: text past
//             the edge of a container that scrolls in that direction (with or without a fade at the edge),
//             an ellipsis or line clamp, and content that is entirely hidden (a closed fold).
//   overlap   two text runs or controls drawn over each other inside the same layer (a dialog, menu,
//             popover or sticky/fixed bar is its own layer).
//   shift     a named control or heading that moves (not just resizes) between states of one screen that
//             show the same controls and headings (a state that swaps the controls is another layout).
// Mock: every combination of the mock's axes (theme fixed by --theme; comparison views such as
// view=before|both are skipped; --fix holds axes, --states lists states instead). The data axis carries
// the worst case (long, many, empty), so every data value is measured. Shift compares states that differ
// only in the --shift axis (default: an axis named "state").
// App URL (or a saved page from mock-parity.mjs snapshot): the viewport is the window size; toasts are hidden. With --steps (the capture steps format of
// the repo mock kit: `export default async ({ page, shot, click })`), every shot(name) is measured;
// shots named "<screen>:<state>" are compared for shift within a screen.
// Text in the report is email-masked. Exit: 0 clean, 1 findings, 2 usage or setup error.
import { existsSync, writeFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { SIZES, combos, isMockFile, loadPlaywright, maskText, openMock, parseState, readMock, stateQuery } from './mock-lib.mjs';

export const HIDE_TOASTS = '[data-slot=toast-viewport],[data-slot=toast-portal],[data-slot=toast-popup]{display:none!important}';
const TOL = 2; // px; smaller differences are rounding

/** Runs in the page. Returns overflow, clipped, overlap and anchors under `rootSel` (body when absent). */
export function measureLayout(rootSel) {
  const root = (rootSel && document.querySelector(rootSel)) || document.body;
  const isBody = root === document.body;
  const R = isBody ? { left: 0, top: 0, right: innerWidth, bottom: innerHeight } : root.getBoundingClientRect();
  const rel = (r) => ({ x: Math.round(r.left - R.left), y: Math.round(r.top - R.top), w: Math.round(r.right - r.left), h: Math.round(r.bottom - r.top) });
  // Inert content sits behind a modal: not what the user is looking at.
  const shown = (el) => !el.closest('[inert]') && (el.checkVisibility ? el.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true }) : true);
  const clean = (s) => String(s || '').replace(/\s+/g, ' ').trim();
  const name = (el) => {
    const t = el.tagName.toLowerCase();
    const slot = el.getAttribute('data-slot') ? `[data-slot=${el.getAttribute('data-slot')}]` : '';
    const role = el.getAttribute('role') ? `[role=${el.getAttribute('role')}]` : '';
    const cls = typeof el.className === 'string' && el.className.trim() && !slot && !role
      ? `.${el.className.trim().split(/\s+/).filter((c) => /^[a-z][\w-]*$/i.test(c)).slice(0, 2).join('.')}` : '';
    return `${t}${el.id ? `#${el.id}` : ''}${slot}${role}${cls === '.' ? '' : cls}`;
  };
  const CONTROL = 'button,a[href],input,select,textarea,summary,[role=button],[role=link],[role=checkbox],[role=switch],[role=radio],[role=tab],[role=menuitem],[role=combobox],[role=textbox],[role=slider]';
  const isControl = (el) => el.matches(CONTROL);
  const ctlName = (el) => clean(el.getAttribute('aria-label') || el.innerText || el.value || el.getAttribute('title') || el.getAttribute('placeholder') || '');
  const SCROLL = ['auto', 'scroll'];
  // Ancestors (up to the root) that cut their content, as padding boxes, plus the root/window box.
  // `from` is inclusive: a text run is cut by its own element's box, a control by its parent's.
  const clips = (from) => {
    const out = [];
    for (let a = from; a; a = a.parentElement) {
      const cs = getComputedStyle(a);
      if (cs.overflowX !== 'visible' || cs.overflowY !== 'visible') {
        const r = a.getBoundingClientRect();
        const left = r.left + a.clientLeft; const top = r.top + a.clientTop;
        out.push({ el: a, cs, left, top, right: left + a.clientWidth, bottom: top + a.clientHeight,
          sx: SCROLL.includes(cs.overflowX) && a.scrollWidth > a.clientWidth + 1,
          sy: SCROLL.includes(cs.overflowY) && a.scrollHeight > a.clientHeight + 1 });
      }
      if (a === root) break;
    }
    const se = document.scrollingElement;
    out.push({ el: root, left: R.left, top: R.top, right: R.right, bottom: R.bottom,
      sx: isBody && se.scrollWidth > se.clientWidth + 1, sy: isBody && se.scrollHeight > se.clientHeight + 1 });
    return out;
  };
  const truncates = (from, to) => { // ellipsis or line clamp on the way from the text up to the clipping box
    for (let a = from; a; a = a.parentElement) {
      const cs = getComputedStyle(a);
      if (cs.textOverflow === 'ellipsis' || (cs.webkitLineClamp && cs.webkitLineClamp !== 'none')) return true;
      if (a === to) break;
    }
    return false;
  };
  const meets = (r, b) => r.right > b.left + 0.5 && r.left < b.right - 0.5 && r.bottom > b.top + 0.5 && r.top < b.bottom - 0.5;
  // Part of r still visible after every clip (null when nothing is visible).
  const visiblePart = (r, cl) => {
    let v = { left: r.left, top: r.top, right: r.right, bottom: r.bottom };
    for (const b of cl) {
      v = { left: Math.max(v.left, b.left), top: Math.max(v.top, b.top), right: Math.min(v.right, b.right), bottom: Math.min(v.bottom, b.bottom) };
      if (v.right - v.left < 1 || v.bottom - v.top < 1) return null;
    }
    return v;
  };
  // Largest cut (px) of r by a clip that does not scroll that way, walking clips inside out: what an inner
  // scroller hides is scrolled away, not cut, so outer clips only judge the part still visible.
  const cutOf = (r, cl, el) => {
    let v = { left: r.left, top: r.top, right: r.right, bottom: r.bottom }; let worst = 0;
    for (const b of cl) {
      if (!meets(v, b)) return 0; // entirely hidden (a closed fold, a row scrolled away): not a cut
      const x = Math.max(b.left - v.left, v.right - b.right, 0);
      const y = Math.max(b.top - v.top, v.bottom - b.bottom, 0);
      if (x > 1 && !b.sx && !truncates(el, b.el)) worst = Math.max(worst, x);
      if (y > 1 && !b.sy && !truncates(el, b.el)) worst = Math.max(worst, y);
      v = { left: Math.max(v.left, b.left), top: Math.max(v.top, b.top), right: Math.min(v.right, b.right), bottom: Math.min(v.bottom, b.bottom) };
    }
    return worst;
  };

  const overflow = []; const clipped = []; const items = []; const anchors = [];
  const layerOf = (el) => {
    for (let a = el; a && a !== document.body; a = a.parentElement) {
      const cs = getComputedStyle(a);
      if (cs.position === 'fixed' || cs.position === 'sticky' || a.hasAttribute('popover')
        || /^(dialog|alertdialog|menu|listbox|tooltip)$/.test(a.getAttribute('role') || '')
        || (cs.position === 'absolute' && cs.zIndex !== 'auto')) return a;
    }
    return document.body;
  };
  // Covered by another layer (a modal over the app): the user does not see it, so it is not judged.
  const covered = (el, r) => {
    const t = document.elementFromPoint((r.left + r.right) / 2, (r.top + r.bottom) / 2);
    return !!t && !el.contains(t) && !t.contains(el) && layerOf(t) !== layerOf(el);
  };

  // Text runs.
  const tw = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  for (let n = tw.nextNode(); n; n = tw.nextNode()) {
    const el = n.parentElement;
    if (!el || !clean(n.nodeValue) || el.closest('svg,style,script,noscript') || !shown(el)) continue;
    const range = document.createRange(); range.selectNodeContents(n);
    const rects = [...range.getClientRects()].filter((r) => r.width > 0.5 && r.height > 0.5);
    if (!rects.length) continue;
    const cl = clips(el);
    const seen = rects.map((r) => visiblePart(r, cl)).find(Boolean);
    if (seen && covered(el, seen)) continue;
    const worst = Math.max(...rects.map((r) => cutOf(r, cl, el)));
    if (worst > 1) clipped.push({ kind: 'text', el: name(el), text: clean(n.nodeValue).slice(0, 80), cut: Math.round(worst), box: rel(rects[0]) });
    const vis = rects.map((r) => visiblePart(r, cl)).filter(Boolean);
    if (vis.length) items.push({ el, rects: vis, label: `text "${clean(n.nodeValue).slice(0, 40)}"` });
  }
  // Controls and anchors.
  for (const el of root.querySelectorAll(`${CONTROL},h1,h2,h3,[data-mock-id]`)) {
    if (!shown(el) || el.closest('svg')) continue;
    const r = el.getBoundingClientRect();
    if (r.width <= 2 || r.height <= 2) continue; // visually hidden inputs
    const cl = clips(el.parentElement);
    const seen = visiblePart(r, cl);
    if (seen && covered(el, seen)) continue;
    if (isControl(el)) {
      const worst = cutOf(r, cl, el);
      if (worst > 1) clipped.push({ kind: 'control', el: name(el), text: ctlName(el).slice(0, 80), cut: Math.round(worst), box: rel(r) });
      const v = visiblePart(r, cl);
      const field = el.matches('input,textarea,[role=textbox],[contenteditable=""],[contenteditable=true]');
      if (v && !el.querySelector(CONTROL)) items.push({ el, rects: [v], label: `${name(el)} "${ctlName(el).slice(0, 40)}"`, empty: field && !clean(el.value ?? el.innerText) });
    }
    if (!visiblePart(r, cl)) continue;
    const role = el.getAttribute('data-mock-id') ? `id:${el.getAttribute('data-mock-id')}` : /^H\d$/.test(el.tagName) ? 'heading' : el.getAttribute('role') || el.tagName.toLowerCase();
    const label = role.startsWith('id:') ? '' : (role === 'heading' ? clean(el.innerText) : ctlName(el)).replace(/\d+/g, '#').replace(/…$/, '').slice(0, 40);
    anchors.push({ key: `${role}:${label}`, box: rel(r) });
  }
  // Horizontal overflow: content that spills out of its box or scrolls sideways.
  for (const el of [root, ...root.querySelectorAll('*')]) {
    if (el.closest('svg') || !el.clientWidth || !shown(el)) continue;
    if (el.scrollWidth <= el.clientWidth + 2) continue; // icon negative margins spill a pixel or two
    const cs = getComputedStyle(el);
    if (cs.textOverflow === 'ellipsis' || covered(el, el.getBoundingClientRect())) continue;
    // A table or code block that scrolls sideways is a deliberate scroll region.
    const kind = cs.overflowX === 'visible' ? 'spill' : SCROLL.includes(cs.overflowX) && !el.matches('pre,table') && !el.querySelector('pre,table') ? 'hscroll' : null;
    if (kind) overflow.push({ kind, node: el, el: name(el), by: el.scrollWidth - el.clientWidth, text: clean(el.innerText).slice(0, 60), box: rel(el.getBoundingClientRect()) });
  }
  const se = document.scrollingElement;
  if (isBody && se.scrollWidth > se.clientWidth + 1) overflow.push({ kind: 'page', el: 'page', by: se.scrollWidth - se.clientWidth, text: '', box: { x: 0, y: 0, w: se.scrollWidth, h: 0 } });
  // Keep the innermost spill: an ancestor overflows because its child does.
  const ov = overflow.filter((o) => !o.node || !overflow.some((p) => p !== o && p.node && o.node.contains(p.node))).map(({ node, ...o }) => o);
  // Overlap within a layer, between items that are not nested.
  const overlap = [];
  const layers = items.map((it) => layerOf(it.el));
  for (let i = 0; i < items.length; i += 1) for (let j = i + 1; j < items.length; j += 1) {
    const a = items[i]; const b = items[j];
    if (layers[i] !== layers[j] || a.el === b.el || a.el.contains(b.el) || b.el.contains(a.el)) continue;
    if (a.empty || b.empty) continue; // a placeholder drawn over its empty field
    const hit = a.rects.some((p) => b.rects.some((q) => Math.min(p.right, q.right) - Math.max(p.left, q.left) > 2 && Math.min(p.bottom, q.bottom) - Math.max(p.top, q.top) > 2));
    if (hit) overlap.push({ a: a.label, b: b.label, box: rel(a.rects[0]) });
  }
  return { overflow: ov, clipped, overlap, anchors, size: { w: Math.round(R.right - R.left), h: Math.round(R.bottom - R.top) } };
}

/** Anchors that moved (top or both side edges) by more than TOL between two measurements of the same
 *  structure. States whose named controls and headings differ are different layouts, not a shift. */
export function shifts(a, b) {
  const out = [];
  const keys = (l) => [...new Set(l.anchors.map((x) => x.key))].sort().join('\n');
  if (keys(a) !== keys(b)) return out;
  // Keys that occur more than once on either side are ambiguous and skipped.
  const index = (list) => { const m = new Map(); const dup = new Set(); for (const x of list) { if (m.has(x.key)) dup.add(x.key); m.set(x.key, x.box); } for (const k of dup) m.delete(k); return m; };
  const A = index(a.anchors); const B = index(b.anchors);
  for (const [k, p] of A) {
    const q = B.get(k);
    if (!q) continue;
    const dy = q.y - p.y; const dl = q.x - p.x; const dr = (q.x + q.w) - (p.x + p.w);
    const movedX = Math.abs(dl) > TOL && Math.abs(dr) > TOL && Math.sign(dl) === Math.sign(dr);
    if (Math.abs(dy) > TOL || movedX) out.push({ anchor: k, dx: movedX ? Math.round((dl + dr) / 2) : 0, dy });
  }
  return out;
}

/** Measures one open page; strings come back email-masked. */
export async function checkPage(page, rootSel) {
  const m = await page.evaluate(measureLayout, rootSel || null);
  const mask = (o) => ({ ...o, ...(o.text !== undefined ? { text: maskText(o.text) } : {}), ...(o.a ? { a: maskText(o.a), b: maskText(o.b) } : {}) });
  return { ...m, overflow: m.overflow.map(mask), clipped: m.clipped.map(mask), overlap: m.overlap.map(mask), anchors: m.anchors.map((x) => ({ ...x, key: maskText(x.key) })) };
}

export const describe = {
  overflow: (o) => `${o.kind} ${o.el} by ${o.by}px${o.text ? ` "${o.text}"` : ''}`,
  clipped: (c) => `${c.kind} cut ${c.cut}px: ${c.el} "${c.text}" at ${c.box.x},${c.box.y}`,
  overlap: (o) => `${o.a} over ${o.b} at ${o.box.x},${o.box.y}`,
  shift: (s) => `${s.anchor} moved ${s.dx ? `x ${s.dx > 0 ? '+' : ''}${s.dx}px ` : ''}${s.dy ? `y ${s.dy > 0 ? '+' : ''}${s.dy}px ` : ''}(${s.from} → ${s.to})`,
};

async function main() {
  const argv = process.argv.slice(2);
  const flags = {}; const pos = [];
  for (let i = 0; i < argv.length; i += 1) {
    if (argv[i].startsWith('--')) { flags[argv[i].slice(2)] = argv[i + 1]; i += 1; } else pos.push(argv[i]);
  }
  const die = (m) => { console.error(`❌ ${m}`); process.exit(2); };
  const target = pos[0] || die('usage: layout-check.mjs <mock.html | url> [--size compact] [--theme dark] [--states "q1;q2"] [--fix k=v] [--shift axis] [--steps steps.mjs] [--root sel] [--json out]');
  const size = flags.size || 'compact';
  const theme = flags.theme || 'dark';
  if (!SIZES[size]) die(`unknown size ${size}`);
  const [w, h] = SIZES[size];
  // A saved page that is not a mock (mock-parity.mjs snapshot) is checked like the app.
  const isUrl = /^(https?|file):\/\//.test(target) || (existsSync(resolve(target)) && !isMockFile(resolve(target)));
  const url = /^(https?|file):\/\//.test(target) ? target : pathToFileURL(resolve(target)).href;
  const started = Date.now();
  const { chromium } = await loadPlaywright(isUrl ? process.cwd() : dirname(resolve(target))).catch((e) => die(e.message));
  const browser = await chromium.launch();
  const results = []; // { state, group, m }

  if (!isUrl) {
    const file = resolve(target);
    if (!existsSync(file)) die(`no such file ${file}`);
    const mock = readMock(file);
    const shiftAxis = flags.shift ?? ((mock.axes || []).some(([k]) => k === 'state') ? 'state' : '');
    let states;
    if (flags.states) states = flags.states.split(';').map(parseState);
    else {
      const fixed = parseState(flags.fix || '');
      states = combos(mock, fixed, ['theme']).filter((s) => !Object.values(s).some((v) => v === 'before' || v === 'both'));
    }
    const page = await browser.newPage({ viewport: { width: 1400, height: 900 } });
    for (const s of states) {
      await openMock(page, file, s, { theme, size });
      const m = await checkPage(page, flags.root || '#stage');
      const group = stateQuery(Object.fromEntries(Object.entries(s).filter(([k]) => k !== shiftAxis)));
      results.push({ state: stateQuery(s), group, m });
    }
  } else {
    const ctx = await browser.newContext({ viewport: { width: w, height: h }, colorScheme: theme });
    const page = await ctx.newPage();
    await page.goto(url);
    await page.addStyleTag({ content: HIDE_TOASTS });
    const measure = async (name) => {
      await page.addStyleTag({ content: HIDE_TOASTS });
      const m = await checkPage(page, flags.root);
      results.push({ state: name, group: name.includes(':') ? name.split(':')[0] : name, m });
    };
    if (flags.steps) {
      const steps = await import(pathToFileURL(resolve(flags.steps)).href);
      Object.assign(process.env, JSON.parse(flags.env || '{}'));
      if (steps.ready) await page.getByText(steps.ready).first().waitFor({ timeout: 60_000 });
      await steps.default({
        page,
        shot: async (name, wait = 2000) => { await page.waitForTimeout(wait); await measure(name); },
        click: async (re) => page.getByRole('button', { name: re }).last().click(),
      });
    } else {
      await page.waitForLoadState('networkidle').catch(() => {});
      await page.waitForTimeout(2000);
      await measure('page');
    }
  }
  await browser.close();

  // Findings, merged across states: one line per defect with the states it shows in.
  const found = { overflow: new Map(), clipped: new Map(), overlap: new Map(), shift: new Map() };
  const add = (kind, item, state) => {
    const line = describe[kind](item);
    const key = line.replace(/ at -?\d+,-?\d+$/, '').replace(/\(.*\)$/, '');
    const e = found[kind].get(key) || { line, item, states: [] };
    e.states.push(state);
    found[kind].set(key, e);
  };
  for (const r of results) for (const k of ['overflow', 'clipped', 'overlap']) for (const x of r.m[k]) add(k, x, r.state);
  const groups = new Map();
  for (const r of results) groups.set(r.group, [...(groups.get(r.group) || []), r]);
  for (const list of groups.values()) for (let i = 1; i < list.length; i += 1)
    for (const s of shifts(list[0].m, list[i].m)) add('shift', { ...s, from: list[0].state, to: list[i].state }, list[i].state);

  const seconds = Math.round((Date.now() - started) / 100) / 10;
  const total = Object.values(found).reduce((n, m) => n + m.size, 0);
  const report = { target: isUrl ? target : resolve(target), size, theme, states: results.length, seconds,
    findings: Object.fromEntries(Object.entries(found).map(([k, m]) => [k, [...m.values()].map((e) => ({ ...e.item, line: e.line, states: e.states }))])) };
  if (flags.json) writeFileSync(resolve(flags.json), `${JSON.stringify(report, null, 1)}\n`);
  console.log(`${total ? '❌' : '✅'} layout ${total ? `${total} finding(s)` : 'clean'} (${results.length} states, ${size} ${theme}, ${seconds}s)`);
  for (const [k, m] of Object.entries(found)) for (const e of m.values())
    console.log(`   - ${k}: ${e.line} · ${e.states.length} state(s), e.g. ${e.states[0]}`);
  process.exit(total ? 1 : 0);
}

if (import.meta.url === pathToFileURL(process.argv[1] || '').href) await main();
