#!/usr/bin/env node
// mock-parity.mjs <parity.json> [--url <app>] [--snapshots <dir>] [--themes dark,light] [--sizes compact,regular]
//                 [--screens a,b] [--out <dir>]
// mock-parity.mjs snapshot <parity.json> --url <app> --out <dir> [--themes ..] [--sizes ..]
// Checks the built UI against the approved mock by measurement: each mock block is mapped to the app by
// a selector pair, both are rendered at the same window size, theme and fixture data, and every block's
// box, text extent, style and the gaps to its neighbours are compared. Deltas over 2px fail unless the map lists
// them as deliberate deviations with a written reason. Writes side-by-side and diff images per screen.
// Why: on 2026-12-12 built screens were only compared with mocks by eye, and drift went unnoticed.
//
// parity.json (kept in the product repo's ignored specs/ next to the mock, never in ~/.claude):
//   { "app":  { "url": "http://localhost:5900/", "steps": "<capture steps file>", "env": { "K": "v" } },
//     "frame": { "mock": "#stage", "app": "" },                     // app "" = the window
//     "screens": { "<shot name>": { "mock": "../index.html", "state": "step=ready&os=web",
//                  "blocks": { "<id>": ["<mock selector>", "<app selector>", { "text": false }?] } } },
//     "deviations": [ { "screen": "<name>|*", "block": "<id>", "props": ["y"], "reason": "why it differs on purpose" } ] }
// Selectors are Playwright selectors (CSS, role=button[name="Back"], text=…); the first visible match
// with a box counts. Prefer roles, names and data-slot; add data-mock-id to product code only when nothing stable
// exists. The steps file is the repo capture format (`export default async ({ page, shot, click })`);
// each shot(name) that names a screen is measured.
// Props: x, y (only for a block with no mapped block left of it / above it; otherwise the gap says it),
// tier (filled, outlined or plain), radius, font-size, font-weight, font (the family the first text run
// actually renders in, so a web font missing on one side shows up),
// w, h, tw/th (width/height of the block's text; { "text": false } skips them, e.g. an input whose mock
// draws the placeholder as text), gap↓<id> and gap→<id> (neighbours taken from the mock).
// snapshot: saves each screen as a self-contained HTML copy (<screen>-<theme>-<size>.html: CSS, fonts
// and images inlined, scripts removed), so tests can inject drift without a running app.
// Emails are masked in the page before every capture and again by OCR in the saved app images.
// Exit: 0 match, 1 drift or a missing block, 2 usage or setup error.
import { existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { SIZES, loadPlaywright, maskEmailsInPage, maskImage, openMock, parseState } from './mock-lib.mjs';
import { HIDE_TOASTS } from './layout-check.mjs';

const TOL = 2;
const argv = process.argv.slice(2);
const cmd = argv[0] === 'snapshot' ? argv.shift() : 'check';
const flags = {}; const pos = [];
for (let i = 0; i < argv.length; i += 1) {
  if (argv[i].startsWith('--')) { flags[argv[i].slice(2)] = argv[i + 1]; i += 1; } else pos.push(argv[i]);
}
const die = (m) => { console.error(`❌ ${m}`); process.exit(2); };
const mapFile = resolve(pos[0] || die('usage: mock-parity.mjs [snapshot] <parity.json> [--url ..] [--snapshots dir] [--themes ..] [--sizes ..] [--out dir]'));
const P = JSON.parse(readFileSync(mapFile, 'utf8'));
const base = dirname(mapFile);
const themes = (flags.themes || 'dark').split(',');
const sizes = (flags.sizes || 'compact,regular').split(',');
for (const s of sizes) if (!SIZES[s]) die(`unknown size ${s}`);
const only = flags.screens ? flags.screens.split(',') : null;
const screens = Object.entries(P.screens || {}).filter(([n]) => !only || only.includes(n));
if (!screens.length) die('no screens in the map');
const url = flags.url || P.app?.url;
const snapDir = flags.snapshots ? resolve(flags.snapshots) : null;
if (!snapDir && !url) die('give --url (running app) or --snapshots (saved copies)');
const out = resolve(flags.out || join(base, 'parity-out'));
mkdirSync(out, { recursive: true });
const frameSel = { mock: P.frame?.mock || '#stage', app: P.frame?.app || '' };

// Deviations: only entries with a written reason count.
const devs = []; const badDevs = [];
for (const d of P.deviations || []) (typeof d.reason === 'string' && d.reason.trim().length >= 10 ? devs : badDevs).push(d);
const excused = (screen, block, prop) => devs.find((d) => (d.screen === '*' || d.screen === screen || !d.screen)
  && d.block === block && (!d.props || d.props.some((p) => p === prop || (p === 'gap' && prop.startsWith('gap')))));

/** Box and text extent of each block, relative to the frame (in page coordinates when frame is ''). */
async function measure(page, frame, blocks) {
  let origin = { x: 0, y: 0 };
  if (frame) {
    const b = await page.locator(frame).first().boundingBox();
    if (!b) throw new Error(`frame ${frame} not found`);
    origin = b;
  }
  const res = {};
  const cdp = await page.context().newCDPSession(page);
  await cdp.send('DOM.enable'); await cdp.send('CSS.enable');
  for (const [id, sel] of blocks) {
    const loc = page.locator(sel);
    let el = null;
    for (let i = 0, n = await loc.count(); i < n && !el; i += 1) {
      const b = (await loc.nth(i).isVisible()) && (await loc.nth(i).boundingBox());
      if (b && b.width > 0 && b.height > 0) el = loc.nth(i); // display: contents wrappers have no box
    }
    if (!el) { res[id] = null; continue; }
    const m = await el.evaluate((node) => {
      const r = node.getBoundingClientRect();
      let l = Infinity; let t = Infinity; let rr = -Infinity; let bb = -Infinity;
      const w = document.createTreeWalker(node, NodeFilter.SHOW_TEXT);
      for (let n = w.nextNode(); n; n = w.nextNode()) {
        if (!n.nodeValue.trim() || !n.parentElement?.checkVisibility?.({ checkOpacity: true, checkVisibilityCSS: true })) continue;
        const range = document.createRange(); range.selectNodeContents(n);
        for (const q of range.getClientRects()) { if (q.width < 0.5) continue; l = Math.min(l, q.left); t = Math.min(t, q.top); rr = Math.max(rr, q.right); bb = Math.max(bb, q.bottom); }
      }
      // Style of the box (tier: filled, outlined or plain; corner radius) and of its first text run.
      const cs = getComputedStyle(node);
      const alpha = (c) => { const v = c.match(/[\d.]+/g); return !v ? 0 : c.startsWith('rgba') || v.length > 3 ? Number(v[3] ?? 1) : 1; };
      // A ring is a visible border or a box-shadow with spread; transparent ones (ghost buttons) do not count.
      const ring = (parseFloat(cs.borderTopWidth) > 0 && alpha(cs.borderTopColor) > 0.02)
        || (cs.boxShadow.match(/rgba?\([^)]*\)[^,]*/g) || []).some((sh) => { const px = sh.replace(/rgba?\([^)]*\)/, '').match(/-?[\d.]+px/g) || []; return alpha(sh) > 0.02 && parseFloat(px[3] || 0) >= 1; });
      const tier = alpha(cs.backgroundColor) > 0.02 || cs.backgroundImage !== 'none' ? 'filled' : ring ? 'outlined' : 'plain';
      let tcs = null;
      const w2 = document.createTreeWalker(node, NodeFilter.SHOW_TEXT);
      for (let n = w2.nextNode(); n && !tcs; n = w2.nextNode()) if (n.nodeValue.trim() && n.parentElement?.checkVisibility?.({ checkOpacity: true, checkVisibilityCSS: true })) { tcs = getComputedStyle(n.parentElement); n.parentElement.setAttribute('data-parity-probe', ''); }
      const font = tcs ? { fs: parseFloat(tcs.fontSize), fw: Number(tcs.fontWeight) } : null;
      return { x: r.left, y: r.top, w: r.width, h: r.height, tw: rr > l ? rr - l : 0, th: bb > t ? bb - t : 0, tier, radius: Math.min(parseFloat(cs.borderTopLeftRadius) || 0, Math.min(r.width, r.height) / 2), font };
    });
    // The font the text actually renders in (a missing web font falls back silently).
    if (m.font) {
      const { root } = await cdp.send('DOM.getDocument', { depth: 0 });
      const { nodeId } = await cdp.send('DOM.querySelector', { nodeId: root.nodeId, selector: '[data-parity-probe]' });
      if (nodeId) {
        const { fonts } = await cdp.send('CSS.getPlatformFontsForNode', { nodeId });
        m.font.family = fonts.reduce((p, f) => (!p || f.glyphCount > p.glyphCount ? f : p), null)?.familyName || '?';
      }
      await page.evaluate(() => document.querySelectorAll('[data-parity-probe]').forEach((n) => n.removeAttribute('data-parity-probe')));
    }
    res[id] = { x: m.x - origin.x, y: m.y - origin.y, w: m.w, h: m.h, tw: m.tw, th: m.th, tier: m.tier, radius: m.radius, font: m.font };
  }
  await cdp.detach();
  return { blocks: res, origin };
}

// Neighbours from the mock layout: the nearest block below (overlapping columns) and to the right (overlapping rows).
function neighbours(B) {
  const ids = Object.keys(B).filter((k) => B[k]);
  const inside = (a, b) => a.x >= b.x - 1 && a.y >= b.y - 1 && a.x + a.w <= b.x + b.w + 1 && a.y + a.h <= b.y + b.h + 1;
  const res = {};
  for (const a of ids) {
    const A = B[a]; let below = null; let right = null; let hasLeft = false; let hasAbove = false;
    for (const b of ids) {
      if (a === b) continue;
      const Q = B[b];
      if (inside(A, Q) || inside(Q, A)) continue;
      const xo = Math.min(A.x + A.w, Q.x + Q.w) - Math.max(A.x, Q.x);
      const yo = Math.min(A.y + A.h, Q.y + Q.h) - Math.max(A.y, Q.y);
      if (xo > 0 && Q.y >= A.y + A.h - 1 && (!below || Q.y < B[below].y)) below = b;
      if (yo > 0 && Q.x >= A.x + A.w - 1 && (!right || Q.x < B[right].x)) right = b;
      if (yo > 0 && Q.x + Q.w <= A.x + 1) hasLeft = true;
      if (xo > 0 && Q.y + Q.h <= A.y + 1) hasAbove = true;
    }
    res[a] = { below, right, hasLeft, hasAbove };
  }
  // The closest block above / left of each block (largest bottom / right edge).
  for (const a of ids) {
    for (const [dir, edge] of [['below', (q) => B[q].y + B[q].h], ['right', (q) => B[q].x + B[q].w]]) {
      const from = ids.filter((q) => res[q][dir] === a);
      if (from.length) res[a][dir === 'below' ? 'above' : 'left'] = from.reduce((p, q) => (edge(q) > edge(p) ? q : p));
    }
  }
  return res;
}

function compare(screen, M, A, opts = {}) {
  const deltas = []; const missing = [];
  const nb = neighbours(M);
  const push = (block, prop, m, a) => {
    const d = Math.round(a - m);
    if (Math.abs(a - m) <= TOL) return;
    const dev = excused(screen, block, prop);
    deltas.push({ block, prop, mock: Math.round(m), app: Math.round(a), delta: d, ...(dev ? { deviation: dev.reason } : {}) });
  };
  for (const [id, m] of Object.entries(M)) {
    const a = A[id];
    if (!m) continue;
    if (!a) { const dev = excused(screen, id, 'missing'); missing.push({ block: id, ...(dev ? { deviation: dev.reason } : {}) }); continue; }
    if (!nb[id].hasLeft) push(id, 'x', m.x, a.x);
    if (!nb[id].hasAbove) push(id, 'y', m.y, a.y);
    push(id, 'w', m.w, a.w); push(id, 'h', m.h, a.h);
    if (opts[id]?.text !== false && (m.tw || a.tw)) { push(id, 'tw', m.tw, a.tw); push(id, 'th', m.th, a.th); }
    // Style: button tier, corner radius, and the text's size, weight and family.
    const same = (block, prop, mv, av) => { if (mv === av) return; const dev = excused(screen, block, prop); deltas.push({ block, prop, mock: mv, app: av, ...(dev ? { deviation: dev.reason } : {}) }); };
    same(id, 'tier', m.tier, a.tier);
    // Radius shows only on a filled or outlined box; a pill is any radius of half the height or more.
    if (m.tier !== 'plain' && a.tier !== 'plain' && Math.abs(m.radius - a.radius) > 1) same(id, 'radius', `${Math.round(m.radius)}px`, `${Math.round(a.radius)}px`);
    if (m.font && a.font && opts[id]?.text !== false) {
      if (Math.abs(m.font.fs - a.font.fs) > 0.5) same(id, 'font-size', `${m.font.fs}px`, `${a.font.fs}px`);
      same(id, 'font-weight', m.font.fw, a.font.fw);
      same(id, 'font', m.font.family, a.font.family);
    }
    const { below, right } = nb[id];
    // Each gap is reported once: from the neighbour that sits closest above (left of) the next block.
    if (below && A[below] && nb[below].above === id) push(id, `gap↓${below}`, M[below].y - (m.y + m.h), A[below].y - (a.y + a.h));
    if (right && A[right] && nb[right].left === id) push(id, `gap→${right}`, M[right].x - (m.x + m.w), A[right].x - (a.x + a.w));
  }
  return { deltas, missing };
}

// Images: side by side with drifting blocks outlined, and a pixel diff with both outlines.
async function images(browser, name, mockPng, appPng, M, A, bad) {
  const page = await browser.newPage({ viewport: { width: 1600, height: 900 } });
  const data = (f) => `data:image/png;base64,${readFileSync(f).toString('base64')}`;
  const box = (b, c) => (b ? `<i style="left:${b.x}px;top:${b.y}px;width:${b.w}px;height:${b.h}px;border-color:${c}"></i>` : '');
  const ids = [...new Set(bad)];
  const label = (b, id, c) => (b ? `<em style="left:${b.x}px;top:${Math.max(0, b.y - 14)}px;background:${c}">${id}</em>` : '');
  const css = `body{margin:0;background:#202124;font:12px system-ui;color:#eee}.f{position:relative;display:inline-block;margin:8px;vertical-align:top}
    .f img{display:block;width:var(--w)}.f i{position:absolute;border:2px solid;box-sizing:border-box}.f em{position:absolute;font:600 10px system-ui;color:#000;padding:0 3px;font-style:normal}
    h4{margin:8px 8px 0}`;
  const dims = await page.evaluate(async (src) => { const i = new Image(); i.src = src; await i.decode(); return [i.naturalWidth, i.naturalHeight]; }, data(mockPng));
  const W = dims[0] / 2;
  await page.setContent(`<style>${css}</style><div style="--w:${W}px">
    <div class="f"><h4>Mock</h4><div style="position:relative"><img src="${data(mockPng)}">${ids.map((id) => box(M[id], '#00d0ff') + label(M[id], id, '#00d0ff')).join('')}</div></div>
    <div class="f"><h4>App</h4><div style="position:relative"><img src="${data(appPng)}">${ids.map((id) => box(A[id], '#ff3b5c') + label(A[id], id, '#ff3b5c')).join('')}</div></div></div>`);
  await page.locator('body > div').screenshot({ path: join(out, `${name}-side.png`) });
  const diffUrl = await page.evaluate(async ([a, b]) => {
    const load = async (s) => { const i = new Image(); i.src = s; await i.decode(); return i; };
    const [ia, ib] = await Promise.all([load(a), load(b)]);
    const w = Math.min(ia.naturalWidth, ib.naturalWidth); const h = Math.min(ia.naturalHeight, ib.naturalHeight);
    const c = document.createElement('canvas'); c.width = w; c.height = h; const x = c.getContext('2d');
    x.drawImage(ia, 0, 0); const da = x.getImageData(0, 0, w, h); x.drawImage(ib, 0, 0); const db = x.getImageData(0, 0, w, h);
    const o = x.createImageData(w, h);
    for (let i = 0; i < da.data.length; i += 4) {
      const d = Math.abs(da.data[i] - db.data[i]) + Math.abs(da.data[i + 1] - db.data[i + 1]) + Math.abs(da.data[i + 2] - db.data[i + 2]);
      const g = (db.data[i] + db.data[i + 1] + db.data[i + 2]) / 9;
      if (d > 48) { o.data[i] = 255; o.data[i + 1] = 0; o.data[i + 2] = 200; } else { o.data[i] = g; o.data[i + 1] = g; o.data[i + 2] = g; }
      o.data[i + 3] = 255;
    }
    x.putImageData(o, 0, 0); return c.toDataURL('image/png');
  }, [data(mockPng), data(appPng)]);
  await page.setContent(`<style>${css}</style><div style="--w:${W}px"><div class="f"><h4>Diff (magenta = pixels differ; blue = mock box, red = app box)</h4><div style="position:relative"><img src="${diffUrl}">
    ${ids.map((id) => box(M[id], '#00d0ff') + box(A[id], '#ff3b5c') + label(A[id], id, '#ff3b5c')).join('')}</div></div></div>`);
  await page.locator('body > div').screenshot({ path: join(out, `${name}-diff.png`) });
  await page.close();
}

/** Runs in the app page: the page as one self-contained HTML file (CSS, fonts, images inlined; no scripts). */
async function serialize() {
  const toData = async (u) => { const r = await fetch(u); if (!r.ok) throw new Error(u); const b = await r.blob(); return new Promise((ok) => { const f = new FileReader(); f.onload = () => ok(f.result); f.readAsDataURL(b); }); };
  let css = '';
  for (const sh of [...document.styleSheets, ...(document.adoptedStyleSheets || [])]) {
    let t;
    try { t = [...sh.cssRules].map((r) => r.cssText).join('\n'); } catch { // cross-origin sheet (web fonts): fetch its text
      try { t = await (await fetch(sh.href)).text(); } catch { continue; }
    }
    const at = sh.href || location.href;
    for (const u of new Set([...t.matchAll(/url\("?([^")]+)"?\)/g)].map((m) => m[1]).filter((x) => !x.startsWith('data:') && !x.startsWith('#')))) {
      try { t = t.split(u).join(await toData(new URL(u, at).href)); } catch { /* unreachable asset: leave the link */ }
    }
    css += `${t}\n`;
  }
  const clone = document.documentElement.cloneNode(true);
  const live = document.querySelectorAll('input,textarea'); const copies = clone.querySelectorAll('input,textarea');
  live.forEach((el, i) => { if (el.type === 'checkbox' || el.type === 'radio') { if (el.checked) copies[i].setAttribute('checked', ''); } else copies[i].setAttribute('value', el.value); });
  clone.querySelectorAll('script,style,link[rel=stylesheet],link[rel=modulepreload],link[rel=preload]').forEach((n) => n.remove());
  for (const img of clone.querySelectorAll('img[src]')) { try { img.setAttribute('src', await toData(new URL(img.getAttribute('src'), location.href).href)); } catch { /* keep */ } }
  const style = document.createElement('style'); style.textContent = css; clone.querySelector('head').appendChild(style);
  return `<!doctype html>\n${clone.outerHTML}`;
}

const started = Date.now();
const { chromium } = await loadPlaywright(base).catch((e) => die(e.message));
const browser = await chromium.launch();
const results = [];
const shotsDir = join(out, 'shots'); mkdirSync(shotsDir, { recursive: true });

// App side: walk the steps once per theme × size, measure (or snapshot) each named screen.
const app = {}; // `${screen}|${theme}|${size}` -> { blocks, png }
const appBlocks = (sc) => Object.entries(sc.blocks).map(([id, [, sel]]) => [id, sel]);
async function appCapture(page, screen, theme, size) {
  const sc = P.screens[screen];
  await page.mouse.move(0, 0); // the last click leaves the pointer over a button; hover is not the resting look
  await page.waitForTimeout(300);
  await page.addStyleTag({ content: HIDE_TOASTS });
  await maskEmailsInPage(page);
  const key = `${screen}-${theme}-${size}`;
  if (cmd === 'snapshot') { writeFileSync(join(out, `${key}.html`), await page.evaluate(serialize)); return; }
  const m = await measure(page, frameSel.app, appBlocks(sc));
  const raw = join(shotsDir, `${key}-app.raw.png`);
  if (frameSel.app) await page.locator(frameSel.app).first().screenshot({ path: raw }); else await page.screenshot({ path: raw });
  const png = join(shotsDir, `${key}-app.png`);
  maskImage(raw, png);
  rmSync(raw); // keep no unmasked copy
  app[`${screen}|${theme}|${size}`] = { blocks: m.blocks, png };
}
for (const theme of themes) for (const size of sizes) {
  const [w, h] = SIZES[size];
  const ctx = await browser.newContext({ viewport: { width: w, height: h }, colorScheme: theme, deviceScaleFactor: 2 });
  const page = await ctx.newPage();
  if (snapDir) {
    for (const [screen] of screens) {
      const f = join(snapDir, `${screen}-${theme}-${size}.html`);
      if (!existsSync(f)) die(`missing snapshot ${f}`);
      await page.goto(pathToFileURL(f).href);
      await page.evaluate(() => document.fonts.ready);
      await appCapture(page, screen, theme, size);
    }
  } else {
    const stepsFile = P.app?.steps ? resolve(base, P.app.steps) : null;
    if (!stepsFile || !existsSync(stepsFile)) die(`app.steps not found: ${stepsFile}`);
    Object.assign(process.env, P.app.env || {});
    const steps = await import(pathToFileURL(stepsFile).href);
    await page.goto(url);
    await page.addStyleTag({ content: HIDE_TOASTS });
    if (steps.ready) await page.getByText(steps.ready).first().waitFor({ timeout: 60_000 });
    const wanted = new Set(screens.map(([n]) => n));
    await steps.default({
      page,
      shot: async (name, wait = 2000) => { await page.waitForTimeout(wait); if (wanted.has(name)) await appCapture(page, name, theme, size); },
      click: async (re) => page.getByRole('button', { name: re }).last().click(),
    });
  }
  await ctx.close();
}
if (cmd === 'snapshot') {
  await browser.close();
  console.log(`✅ snapshots → ${out} (${screens.length} screens × ${themes.length} themes × ${sizes.length} sizes, ${Math.round((Date.now() - started) / 1000)}s)`);
  process.exit(0);
}

// Mock side and comparison.
const page = await browser.newPage({ viewport: { width: 1600, height: 1000 }, deviceScaleFactor: 2 });
for (const [screen, sc] of screens) for (const theme of themes) for (const size of sizes) {
  const a = app[`${screen}|${theme}|${size}`];
  const key = `${screen}-${theme}-${size}`;
  if (!a) { results.push({ screen, theme, size, error: 'the app steps never reached this screen' }); continue; }
  const mockFile = resolve(base, sc.mock);
  await openMock(page, mockFile, parseState(sc.state), { theme, size });
  await maskEmailsInPage(page);
  const m = await measure(page, frameSel.mock, Object.entries(sc.blocks).map(([id, [sel]]) => [id, sel]));
  const unmapped = Object.entries(m.blocks).filter(([, v]) => !v).map(([id]) => id);
  if (unmapped.length) die(`${screen}: mock selector matches nothing for ${unmapped.join(', ')} (fix the map)`);
  const mockPng = join(shotsDir, `${key}-mock.png`);
  await page.locator(frameSel.mock).first().screenshot({ path: mockPng });
  const r = compare(screen, m.blocks, a.blocks, Object.fromEntries(Object.entries(sc.blocks).map(([id, [, , o]]) => [id, o || {}])));
  const bad = [...r.deltas.filter((d) => !d.deviation).map((d) => d.block), ...r.missing.filter((d) => !d.deviation).map((d) => d.block)];
  await images(browser, key, mockPng, a.png, m.blocks, a.blocks, bad.length ? bad : []);
  results.push({ screen, theme, size, ...r, side: join(out, `${key}-side.png`), diff: join(out, `${key}-diff.png`) });
}
await browser.close();

const seconds = Math.round((Date.now() - started) / 1000);
const failing = results.filter((r) => r.error || r.deltas?.some((d) => !d.deviation) || r.missing?.some((d) => !d.deviation));
const report = { map: mapFile, app: snapDir || url, themes, sizes, seconds, ranAt: new Date().toISOString(), invalidDeviations: badDevs, results };
writeFileSync(join(out, 'parity-report.json'), `${JSON.stringify(report, null, 1)}\n`);
console.log(`${failing.length ? '❌' : '✅'} parity ${failing.length ? `drift in ${failing.length}/${results.length}` : 'match'} (${results.length} screen × theme × size, ${seconds}s) → ${out}`);
for (const d of badDevs) console.log(`   ! deviation without a written reason is ignored: ${d.screen || '*'} ${d.block}`);
for (const r of results) {
  const live = (r.deltas || []).filter((d) => !d.deviation); const gone = (r.missing || []).filter((d) => !d.deviation);
  const ok = (r.deltas || []).length - live.length + (r.missing || []).length - gone.length;
  console.log(`   ${r.error || live.length || gone.length ? '✗' : '✓'} ${r.screen} · ${r.theme} ${r.size}${ok ? ` (${ok} listed deviation(s))` : ''}${r.error ? `: ${r.error}` : ''}`);
  for (const g of gone) console.log(`      - missing in app: ${g.block}`);
  for (const d of live) console.log(`      - ${d.block}.${d.prop}: mock ${d.mock} app ${d.app}${d.delta === undefined ? '' : ` (${d.delta > 0 ? '+' : ''}${d.delta}px)`}`);
}
process.exit(failing.length ? 1 : 0);
