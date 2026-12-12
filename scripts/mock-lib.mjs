// Shared helpers for the mock gate scripts (mock-inventory, mock-gate, mock-stamp checks).
// Plain Node, no dependencies; Playwright is borrowed from the repo the mock lives in.
import { createHash } from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { existsSync, mkdirSync, readFileSync, readdirSync, statSync } from 'node:fs';
import { createRequire } from 'node:module';
import { homedir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import vm from 'node:vm';

export const HERE = dirname(fileURLToPath(import.meta.url));
// Window sizes of the mock shell (S / M / L), same as the repo mock kits.
export const SIZES = { compact: [720, 520], regular: [1000, 640], wide: [1240, 760] };

// Emails: masked in every capture before it is saved or sent to another model.
export const EMAIL_RE = /[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/g;
export const EMAIL_MASK = '•••@•••';
export const maskText = (s) => String(s ?? '').replace(EMAIL_RE, EMAIL_MASK);

/** The MOCK declaration of a shell v2 mock, evaluated in a sandbox (render is not called). */
export function readMock(file) {
  const html = readFileSync(file, 'utf8');
  const start = html.indexOf('/* ---------- MOCK: declaration');
  const end = html.indexOf('/* ---------- SHELL (do not edit) ---------- */', start);
  if (start < 0 || end < 0) throw new Error(`${file}: no MOCK declaration block`);
  return vm.runInNewContext(`${html.slice(start, end)}\n;MOCK`, {}, { timeout: 2000 });
}

export const isMockFile = (file) => /<html[^>]*data-mock-shell=/.test(readFileSync(file, 'utf8').slice(0, 4000));
export const mockHash = (file) => createHash('sha256').update(readFileSync(file)).digest('hex').slice(0, 16);

/** "page=agents" → { page: 'agents' } */
export const parseState = (q) => Object.fromEntries(new URLSearchParams(q || ''));
export const stateQuery = (s) => new URLSearchParams(s).toString();

/** Every combination of the mock's axes with `fixed` held, minus the axes in `skip`. */
export function combos(mock, fixed = {}, skip = []) {
  const axes = (mock.axes || []).filter(([k]) => !(k in fixed) && !skip.includes(k));
  let out = [{ ...fixed }];
  for (const [k, , opts] of axes) out = out.flatMap((s) => opts.map(([v]) => ({ ...s, [k]: v })));
  return out;
}

/** Playwright from $PLAYWRIGHT_DIR, or the repo around the mock or the working directory (node_modules or apps/<x>/node_modules). */
export async function loadPlaywright(startDir) {
  const tries = [];
  if (process.env.PLAYWRIGHT_DIR) tries.push(process.env.PLAYWRIGHT_DIR);
  for (const start of [startDir, process.cwd()])
    for (let d = resolve(start); ; d = dirname(d)) {
      tries.push(join(d, 'node_modules', 'playwright'));
      const apps = join(d, 'apps');
      if (existsSync(apps)) for (const a of readdirSync(apps)) tries.push(join(apps, a, 'node_modules', 'playwright'));
      if (dirname(d) === d) break;
    }
  for (const t of tries) {
    if (!existsSync(join(t, 'package.json'))) continue;
    const req = createRequire(join(t, 'package.json'));
    const mod = await import(pathToFileURL(req.resolve('playwright')).href);
    return mod.chromium ? mod : mod.default;
  }
  throw new Error(`playwright not found above ${startDir} or ${process.cwd()}; set PLAYWRIGHT_DIR=<path to node_modules/playwright>`);
}

/** Opens a mock page in a state; resolves when the shell says it is ready. */
export async function openMock(page, file, state, { theme, size } = {}) {
  const q = { capture: '1', fit: '0', ...state };
  if (theme) q.theme = theme;
  if (size) q.size = size;
  await page.goto(`${pathToFileURL(resolve(file)).href}?${stateQuery(q)}`);
  await page.waitForSelector('html[data-ready]');
  await page.evaluate(() => document.fonts.ready);
}

/** Replaces emails in every text node, input value and labelling attribute of the page. */
export async function maskEmailsInPage(page) {
  await page.evaluate(([src, mask]) => {
    const re = new RegExp(src, 'g');
    const fix = (v) => (v && re.test(v) ? v.replace(re, mask) : v);
    const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    for (let n = w.nextNode(); n; n = w.nextNode()) { re.lastIndex = 0; const v = fix(n.nodeValue); if (v !== n.nodeValue) n.nodeValue = v; }
    for (const el of document.querySelectorAll('input,textarea')) { re.lastIndex = 0; el.value = fix(el.value); }
    for (const a of ['placeholder', 'title', 'aria-label', 'alt'])
      for (const el of document.querySelectorAll(`[${a}]`)) { re.lastIndex = 0; el.setAttribute(a, fix(el.getAttribute(a))); }
  }, [EMAIL_RE.source, EMAIL_MASK]);
}

// Image masking: Vision OCR finds email-like text and paints over it (macOS). Built once into ~/.cache.
const OCR_SRC = join(HERE, 'ocr-mask.swift');
const OCR_BIN = join(homedir(), '.cache', 'claude-scripts', 'ocr-mask');
function ocrBinary() {
  if (existsSync(OCR_BIN) && statSync(OCR_BIN).mtimeMs >= statSync(OCR_SRC).mtimeMs) return OCR_BIN;
  mkdirSync(dirname(OCR_BIN), { recursive: true });
  execFileSync('swiftc', ['-O', OCR_SRC, '-o', OCR_BIN], { stdio: 'pipe' });
  return OCR_BIN;
}
/** Writes a copy of `src` with email-like text painted over; returns how many boxes were painted. Throws when OCR is unavailable. */
export function maskImage(src, dest) {
  const out = execFileSync(ocrBinary(), [src, dest], { encoding: 'utf8' });
  const m = out.match(/masked (\d+)/);
  if (!m) throw new Error(`ocr-mask gave no count for ${src}`);
  return Number(m[1]);
}
