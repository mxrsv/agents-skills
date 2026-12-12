#!/usr/bin/env node
// mock-inventory.mjs: what the old screen offers versus what the mock still offers.
// Lists named controls (role + accessible name) and displayed info (status indicators, versions,
// usage numbers) and fails on anything the old screen had that the mock lacks and that
// MOCK.replaces.dropped does not name. Why: a Settings redesign silently lost six features
// (2026-12-12) and only a before/after screenshot comparison caught it.
//
//   old   --url <running app> --steps <steps.mjs> --out <mockdir>/inventory-old.json [--root main] [--size regular]
//         Runs the same steps file as the repo's capture tool; every shot(name) records that screen.
//   check <mock.html> [--old <inventory-old.json>] [--json <report.json>]
//         Renders the mock (all axis combinations of the states in replaces.map) and compares.
//         replaces.map: { "page=agents": ["accounts", "providers"] } pairs mock states with old screens;
//         without it the whole mock is compared with every old screen.
//
// Matching: an old control is kept when the mock has a control of the same kind (action, toggle,
// choice, select, input) whose name, minus agent/entity names and numbers, contains or is contained
// in the old one. Toggles also match by owner (the entity row they sit in). Info is matched per
// owner: "usage (Codex)" is missing when Codex shows no usage anywhere in the mock.
// Owner = the last entity title read before the item. Entities = names that appear in two or more
// old control names ("Enable Codex", "Reorder Codex") and stand alone as text on the old screen.
// Exit: 0 nothing missing, 1 missing features, 2 usage or setup error.
import { readFileSync, writeFileSync, existsSync, mkdirSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { SIZES, combos, loadPlaywright, maskText, openMock, parseState, readMock } from './mock-lib.mjs';

const [cmd, ...rest] = process.argv.slice(2);
const flags = {}; const pos = [];
for (let i = 0; i < rest.length; i += 1) {
  if (rest[i].startsWith('--')) { flags[rest[i].slice(2)] = rest[i + 1]; i += 1; } else pos.push(rest[i]);
}
const die = (m) => { console.error(m); process.exit(2); };

// Runs inside the page: the document-order sequence of short texts, controls and info under `rootSel`.
function collect(rootSel) {
  const root = document.querySelector(rootSel) || document.body;
  const ROLES = ['button', 'link', 'switch', 'checkbox', 'radio', 'tab', 'menuitem', 'combobox', 'textbox', 'searchbox', 'slider', 'option'];
  // Visible on screen; controls must also be exposed to assistive tech, info need not be (status dots are aria-hidden).
  const shown = (el) => {
    const r = el.getBoundingClientRect();
    if (r.width <= 0 || r.height <= 0) return false;
    const cs = getComputedStyle(el);
    return cs.visibility !== 'hidden' && cs.display !== 'none';
  };
  const roleOf = (el) => {
    const r = el.getAttribute('role');
    if (r && ROLES.includes(r)) return r;
    if (el.dataset.role && ROLES.includes(el.dataset.role)) return el.dataset.role;
    const tag = el.tagName.toLowerCase();
    if (tag === 'button' || tag === 'summary') return 'button';
    if (tag === 'a' && el.hasAttribute('href')) return 'link';
    if (tag === 'select') return 'combobox';
    if (tag === 'textarea') return 'textbox';
    if (tag === 'input') {
      if (el.closest('[role=switch],[role=checkbox],[role=radio]')) return null;
      const t = (el.getAttribute('type') || 'text').toLowerCase();
      if (t === 'hidden') return null;
      return { checkbox: 'checkbox', radio: 'radio', range: 'slider', button: 'button', submit: 'button' }[t] || 'textbox';
    }
    // Mock-kit vocabulary: drawn controls that are not real elements.
    const c = ` ${el.className && el.className.baseVal === undefined ? el.className : ''} `;
    if (/ sw /.test(c)) return 'switch';
    if (/ (btn|iconbtn|ibtn) /.test(c)) return 'button';
    if (/ (sel|select) /.test(c)) return 'combobox';
    if (/ (chk|checkbox) /.test(c)) return 'checkbox';
    if (/ (grip|drag) /.test(c)) return 'button';
    if (/ (fld|field|input) /.test(c)) return 'textbox';
    if (el.parentElement && / seg /.test(` ${el.parentElement.className} `) && el.tagName !== 'svg') return 'radio';
    return null;
  };
  const iconName = (el) => {
    for (const n of [el, ...el.querySelectorAll('svg,[data-icon],[data-slot=central-icon],span')]) {
      const cls = n.getAttribute && (n.getAttribute('class') || '');
      const m = /tabler-icon-([a-z0-9-]+)/.exec(cls) || /\b(?:lucide|hugeicon)-([a-z0-9-]+)/.exec(cls);
      if (m) return m[1];
      if (n.dataset && n.dataset.icon) return n.dataset.icon;
      const st = n.getAttribute && n.getAttribute('style');
      const u = st && /\/([a-z0-9-]+)\.svg/.exec(st);
      if (u) return u[1];
    }
    return '';
  };
  const nameOf = (el) => {
    const lab = el.getAttribute('aria-label');
    if (lab) return lab;
    const by = el.getAttribute('aria-labelledby');
    if (by) return by.split(/\s+/).map((id) => document.getElementById(id)?.textContent || '').join(' ');
    const txt = (el.textContent || '').replace(/\s+/g, ' ').trim();
    if (txt) return txt;
    if (el.getAttribute('title')) return el.getAttribute('title');
    const ic = iconName(el);
    return ic ? `[icon ${ic}]` : '';
  };
  const isDot = (el) => {
    if ((el.textContent || '').trim()) return false;
    const r = el.getBoundingClientRect();
    if (r.width < 3 || r.width > 12 || Math.abs(r.width - r.height) > 2) return false;
    const cs = getComputedStyle(el);
    const bg = cs.backgroundColor;
    return parseFloat(cs.borderTopLeftRadius) >= r.width / 2 - 1 && bg && !/rgba\(0, 0, 0, 0\)|transparent/.test(bg);
  };
  const STATUS_CLASS = /(^|[\s_-])(status|dot|warnc?|state-dot|indicator)([\s_-]|$)/i;
  const VERSION = /\bv\d+(?:\.\d+)+|\b\d+\.\d+\.\d+\b/;
  const USAGE = /\d+(?:\.\d+)?\s?%/;
  const seq = [];
  const w = document.createTreeWalker(root, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT);
  for (let n = w.currentNode; n; n = w.nextNode()) {
    if (n.nodeType === 3) {
      const v = n.nodeValue.replace(/\s+/g, ' ').trim();
      if (!v || !n.parentElement || !shown(n.parentElement)) continue;
      seq.push({ t: 'text', v });
      if (VERSION.test(v)) seq.push({ t: 'info', type: 'version', v });
      if (USAGE.test(v)) seq.push({ t: 'info', type: 'usage', v });
      continue;
    }
    const el = n;
    if (el === root || !shown(el)) continue;
    const role = el.closest('[aria-hidden="true"]') ? null : roleOf(el);
    if (role) seq.push({ t: 'control', role, name: nameOf(el) });
    const cls = el.getAttribute('class') || '';
    if (el.getAttribute('role') === 'status' || el.hasAttribute('data-status') || isDot(el) || (!role && STATUS_CLASS.test(cls)))
      seq.push({ t: 'info', type: 'status', v: cls.slice(0, 40) });
    if (el.getAttribute('role') === 'progressbar' || el.tagName === 'METER' || /(^|\s)meter(\s|$)/.test(cls))
      seq.push({ t: 'info', type: 'usage', v: 'meter' });
  }
  return seq;
}

const KIND = { button: 'action', link: 'action', menuitem: 'action', switch: 'toggle', checkbox: 'toggle', radio: 'choice', tab: 'choice', option: 'choice', combobox: 'select', textbox: 'input', searchbox: 'input', slider: 'input' };
const STOP = new Set(['to', 'the', 'a', 'an', 'of', 'for', 'and', 'or', 'your', 'this', 'that', 'with', 'on', 'off']);
const escapeRe = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

function entitiesOf(oldSeqs) {
  const names = oldSeqs.flat().filter((e) => e.t === 'control').map((e) => e.name);
  const texts = new Set(oldSeqs.flat().filter((e) => e.t === 'text').map((e) => e.v));
  return [...texts].filter((t) => t.length <= 24 && /^[A-Z]/.test(t)
    && names.filter((n) => n !== t && new RegExp(`(^|\\W)${escapeRe(t)}(\\W|$)`).test(n)).length >= 2);
}

// Gives every control and info an owner and a label with entity names and numbers taken out.
function annotate(seq, entities) {
  const byLen = [...entities].sort((a, b) => b.length - a.length);
  const findEntity = (s) => byLen.find((e) => new RegExp(`(^|\\W)${escapeRe(e)}(\\W|$)`).test(s));
  let owner = null;
  const out = [];
  for (const e of seq) {
    if (e.t === 'text') { if (entities.includes(e.v)) owner = e.v; continue; }
    const named = e.t === 'control' ? findEntity(e.name) : findEntity(e.v || '');
    const item = { ...e, owner: named || owner };
    if (e.t === 'control') {
      let label = e.name;
      for (const en of byLen) label = label.replace(new RegExp(`(^|\\W)${escapeRe(en)}(?=\\W|$)`, 'g'), '$1…');
      label = label.replace(/\bv?\d+(\.\d+)+\S*/g, '').replace(/\d+/g, '').replace(/\s+/g, ' ').trim();
      item.label = label;
      item.kind = KIND[e.role] || 'action';
      item.tokens = label.toLowerCase().replace(/[^a-z\s[\]]/g, ' ').split(/\s+/).filter((x) => x && !STOP.has(x) && x !== '…');
    }
    out.push(item);
  }
  return out;
}

const subset = (a, b) => a.length > 0 && a.every((x) => b.includes(x));

function compare(oldItems, mockItems, entities, dropped) {
  const shared = entities.filter((en) => mockItems.some((m) => m.owner === en));
  const missing = [];
  // controls, deduped by kind + label
  const seen = new Map();
  for (const c of oldItems.filter((i) => i.t === 'control')) {
    const key = `${c.kind}|${c.label}`;
    if (!seen.has(key)) seen.set(key, []);
    seen.get(key).push(c);
  }
  const mockControls = mockItems.filter((i) => i.t === 'control');
  for (const [key, list] of seen) {
    const [kind, label] = key.split('|');
    const ok = list.some((c) => mockControls.some((m) => m.kind === c.kind && (
      subset(c.tokens, m.tokens) || subset(m.tokens, c.tokens)
      || (kind === 'toggle' && c.owner && m.owner === c.owner))));
    if (!ok) missing.push({ what: 'control', kind, label: label || `[unnamed ${list[0].role}]`, role: list[0].role, owners: [...new Set(list.map((c) => c.owner).filter(Boolean))] });
  }
  // displayed info, per owner
  for (const type of ['status', 'version', 'usage']) {
    const olds = oldItems.filter((i) => i.t === 'info' && i.type === type);
    if (!olds.length) continue;
    const mocks = mockItems.filter((i) => i.t === 'info' && i.type === type);
    const ownersOld = [...new Set(olds.map((i) => i.owner).filter((o) => o && shared.includes(o)))];
    const lost = ownersOld.filter((o) => !mocks.some((m) => m.owner === o));
    if (!ownersOld.length && !mocks.length) missing.push({ what: 'info', kind: type, label: INFO_LABEL[type], owners: [] });
    else if (lost.length) missing.push({ what: 'info', kind: type, label: INFO_LABEL[type], owners: lost });
  }
  // excused by replaces.dropped ("Import directory → owner OK 2026-12-12")
  for (const m of missing) m.excusedBy = namedIn(dropped, m);
  return { shared, missing };
}
/** The replaces entry (left of "→") that names this item, or null. */
function namedIn(entries, m) {
  const words = m.label.toLowerCase().replace(/[^a-z\s]/g, ' ').split(/\s+/).filter((x) => x && !STOP.has(x));
  if (!words.length) return null;
  return (entries || []).find((d) => { const left = String(d).split('→')[0].toLowerCase(); return words.every((w) => left.includes(w)); }) || null;
}
const INFO_LABEL = { status: 'status indicator', version: 'version', usage: 'usage numbers' };

async function inventoryOld() {
  const url = flags.url || die('old: --url <running app> required');
  const stepsFile = resolve(flags.steps || die('old: --steps <steps.mjs> required'));
  const out = resolve(flags.out || die('old: --out <inventory-old.json> required'));
  const rootSel = flags.root || 'main';
  const [width, height] = SIZES[flags.size || 'regular'] || die('unknown --size');
  const { chromium } = await loadPlaywright(process.cwd());
  const steps = await import(pathToFileURL(stepsFile).href);
  const browser = await chromium.launch();
  const page = await (await browser.newContext({ viewport: { width, height }, colorScheme: 'dark' })).newPage();
  await page.goto(url);
  await page.waitForFunction(() => (document.getElementById('root')?.childElementCount ?? document.body.childElementCount) > 0, null, { timeout: 60_000 });
  if (steps.ready) await page.getByText(steps.ready).first().waitFor({ timeout: 60_000 });
  const screens = {};
  const shot = async (name, wait = 2000) => {
    await page.waitForTimeout(wait);
    const seq = await page.evaluate(collect, rootSel);
    screens[name] = seq.map((e) => ({ ...e, ...(e.v !== undefined && { v: maskText(e.v) }), ...(e.name !== undefined && { name: maskText(e.name) }) }));
    console.log(`${name}: ${seq.filter((e) => e.t === 'control').length} controls, ${seq.filter((e) => e.t === 'info').length} info`);
  };
  const click = async (re) => page.getByRole('button', { name: re }).last().click();
  await steps.default({ page, shot, click, theme: 'dark', size: flags.size || 'regular' });
  await browser.close();
  mkdirSync(dirname(out), { recursive: true });
  writeFileSync(out, `${JSON.stringify({ capturedAt: new Date().toISOString(), root: rootSel, screens }, null, 1)}\n`);
  console.log(`→ ${out}`);
}

async function check() {
  const file = resolve(pos[0] || die('check: <mock.html> required'));
  const oldFile = resolve(flags.old || join(dirname(file), 'inventory-old.json'));
  if (!existsSync(oldFile)) die(`check: no old inventory at ${oldFile}; run "mock-inventory.mjs old" against the running app first`);
  const old = JSON.parse(readFileSync(oldFile, 'utf8'));
  const mock = readMock(file);
  const rep = mock.replaces;
  if (!rep) die(`check: ${file} has replaces: null (a new surface); nothing to compare`);
  const map = rep.map && Object.keys(rep.map).length ? rep.map : { '': Object.keys(old.screens) };
  const entities = entitiesOf(Object.values(old.screens));
  const { chromium } = await loadPlaywright(dirname(file));
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1600, height: 1000 } });
  const report = { mock: file, old: oldFile, entities, groups: [] };
  let bad = 0;
  let wholeMock = null;
  for (const [q, screens] of Object.entries(map)) {
    const unknown = screens.filter((s) => !old.screens[s]);
    if (unknown.length) die(`check: replaces.map names old screens not in ${oldFile}: ${unknown.join(', ')}`);
    const fixed = parseState(q);
    const states = combos(mock, fixed, ['theme', 'size']);
    let mockSeq = [];
    for (const s of states) {
      await openMock(page, file, s);
      const root = (await page.$('#stage main')) ? '#stage main' : '#stage';
      mockSeq = mockSeq.concat(await page.evaluate(collect, root), [{ t: 'text', v: '\u0000' }]);
    }
    const oldItems = screens.flatMap((s) => annotate(old.screens[s], entities));
    const mockItems = annotate(mockSeq, entities);
    const { shared, missing } = compare(oldItems, mockItems, entities, rep.dropped);
    // An item that replaces.kept says moved elsewhere ("Restore defaults → System page") must show up somewhere in the mock.
    for (const m of missing.filter((x) => !x.excusedBy && namedIn(rep.kept, x))) {
      if (!wholeMock) {
        let seq = [];
        for (const s of combos(mock, {}, ['theme', 'size'])) {
          await openMock(page, file, s);
          seq = seq.concat(await page.evaluate(collect, '#stage'), [{ t: 'text', v: '\u0000' }]);
        }
        wholeMock = annotate(seq, entities);
      }
      const elsewhere = compare(oldItems, wholeMock, entities, []).missing;
      if (!elsewhere.some((x) => x.what === m.what && x.kind === m.kind && x.label === m.label)) m.excusedBy = `kept: ${namedIn(rep.kept, m)}`;
      else m.note = `replaces.kept says "${namedIn(rep.kept, m)}" but no mock state shows it`;
    }
    report.groups.push({ mockState: q || '(all)', oldScreens: screens, statesRendered: states.length, shared, missing });
    const open = missing.filter((m) => !m.excusedBy);
    bad += open.length;
    console.log(`${open.length ? '❌' : '✅'} mock ${q || '(all states)'} (${states.length} states) vs old ${screens.join(' + ')}: ${open.length} missing, ${missing.length - open.length} dropped or moved as declared`);
    for (const m of missing) {
      const who = m.owners.length ? ` (${m.owners.join(', ')})` : '';
      const tag = m.excusedBy ? (m.excusedBy.startsWith('kept: ') ? '  [moved, found elsewhere]' : '  [replaces.dropped]') : m.note ? `  [${m.note}]` : '';
      console.log(`   ${m.excusedBy ? '·' : '-'} ${m.what === 'control' ? `${m.role} "${m.label}"` : m.label}${who}${tag}`);
    }
  }
  await browser.close();
  if (flags.json) writeFileSync(resolve(flags.json), `${JSON.stringify(report, null, 1)}\n`);
  if (bad) console.log(`   Fix: put each back in the mock, or list it in replaces.dropped with "→ owner OK YYYY-MM-DD" / "→ hỏi".`);
  process.exit(bad ? 1 : 0);
}

try {
  if (cmd === 'old') await inventoryOld();
  else if (cmd === 'check') await check();
  else die('usage: mock-inventory.mjs old --url URL --steps steps.mjs --out inventory-old.json | check <mock.html> [--old file] [--json out]');
} catch (e) { die(`mock-inventory: ${e.message}`); }
