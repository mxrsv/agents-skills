#!/usr/bin/env node
// check-mock-css.mjs <mock.html>
// Lints the CSS a shell v2 mock adds (the "MOCK: stage CSS" block) against rules/frontend.md (Universal requirements)
// and the common DESIGN.md "Don't" list. Fails on:
//   hex  — a hex or rgb()/hsl() colour outside a custom property definition (--name: …). Read a token instead.
//   radius — a border-radius in px/rem that is not 0, a var(), or a calc() of a var(). Use the radius scale.
//   space — padding/margin/gap/inset px values off the spacing scale.
//   size — a hand-typed px/rem/em width or height (also min-/max-, flex-basis) above 2px. Use a size token
//          (control, icon, row, window), a calc() of one, a percentage or let the content size it.
//   accent — an accent token as the background of a large region (row, card, panel, section, page, tile, list,
//            banner, header, hero, bar). Accent marks one action, the selection and focus only.
// Spacing scale: 0 1 2 4 8 12 16 24 32 48 64 by default (1-2px = border compensation, optical nudges);
// a mock may name its own with a CSS comment `/* mock-scale: space 4 8 12 16 24 */`.
// Escape hatch: `/* mock-lint: allow <reason> */` on the same line as the declaration, or alone on the line
// before it. The reason is required; cite explicit project decisions for overrides of global visual defaults.
import { readFileSync } from 'node:fs';

const file = process.argv[2];
if (!file) { console.error('dùng: check-mock-css.mjs <mock.html>'); process.exit(2); }
const html = readFileSync(file, 'utf8');
const mark = '/* ---------- MOCK: stage CSS';
const start = html.indexOf(mark);
const end = html.indexOf('</style>', start);
if (start < 0 || end < 0) { console.log(`❌ ${file}: không tìm thấy khối MOCK: stage CSS`); process.exit(1); }
const block = html.slice(start, end);
const baseLine = html.slice(0, start).split('\n').length;

const scaleDecl = block.match(/mock-scale:\s*space\s+([\d\s]+)/);
const SPACE = new Set(['0', '1', '2', ...(scaleDecl ? scaleDecl[1].trim().split(/\s+/) : ['4', '8', '12', '16', '24', '32', '48', '64'])]);
const ACCENT = /var\(\s*--(acc|acc-hover|tint|tint-hover|primary|primary-hover|primary-tint|primary-tint-hover|color-text-accent|color-background-accent|color-background-button-primary)\s*[,)]/;
const LARGE = /(^|[\s.#>+~_-])(row|rows|card|panel|section|page|tile|tiles|list|banner|header|hero|bar|grp|group|main|side|sidebar|body|pane)(\b|[.:\[\s,{>+~_-]|$)/i;

const errors = [];
const lines = block.split('\n');
let selector = '';
let pending = '';
for (let i = 0; i < lines.length; i += 1) {
  const raw = lines[i];
  const lineNo = baseLine + i;
  const allowedHere = /mock-lint:\s*allow\s+[^*\s]/.test(raw) || /mock-lint:\s*allow\s+[^*\s]/.test(lines[i - 1] || '') && /^\s*\/\*.*\*\/\s*$/.test(lines[i - 1]);
  // strip comments for analysis
  let text = raw.replace(/\/\*.*?\*\//g, '');
  // walk rules on this line: "sel{decl;decl}" possibly several per line
  let rest = pending + text;
  pending = '';
  while (rest.length) {
    const open = rest.indexOf('{');
    const close = rest.indexOf('}');
    if (open >= 0 && (close < 0 || open < close)) {
      const before = rest.slice(0, open).trim();
      if (before.startsWith('@')) { selector = ''; } else if (before) selector = before;
      rest = rest.slice(open + 1);
      continue;
    }
    const body = close >= 0 ? rest.slice(0, close) : rest;
    for (const decl of body.split(';')) {
      const m = decl.match(/^\s*([-a-z]+)\s*:\s*(.+?)\s*$/i);
      if (!m || allowedHere) continue;
      const [, prop, value] = m;
      const where = `dòng ${lineNo}: ${selector || '?'} { ${prop}: ${value.slice(0, 60)} }`;
      if (prop.startsWith('--')) continue; // token definitions may hold literal values
      // mask alpha (#000 → transparent) is not a colour choice
      if (/#[0-9a-f]{3,8}\b|\b(rgb|rgba|hsl|hsla)\(/i.test(value) && !/^(-webkit-)?mask(-image)?$/.test(prop))
        errors.push(`hex   ${where} (đọc màu từ token)`);
      if (/^border(-[a-z]+)*-radius$/.test(prop)) {
        const bad = value.replace(/calc\([^)]*var\([^)]*\)[^)]*\)|var\([^)]*\)/g, '').match(/\b(?!0(px)?\b)\d+(\.\d+)?(px|rem|em)\b/);
        if (bad) errors.push(`radius ${where} (dùng thang bo góc, không gõ tay)`);
      }
      if (/^(padding|margin|gap|row-gap|column-gap|inset)(-[a-z]+)*$/.test(prop)) {
        const vals = [...value.replace(/var\([^)]*\)/g, '').matchAll(/(-?\d+(?:\.\d+)?)px/g)].map((x) => String(Math.abs(Number(x[1]))));
        const off = vals.filter((v) => !SPACE.has(v));
        if (off.length) errors.push(`space ${where} (ngoài thang khoảng cách: ${off.join(', ')}px)`);
      }
      // Why: the 2026-12-12 Settings mock clipped text at the compact size behind typed widths.
      if (/^((min|max)-)?(width|height)$|^flex-basis$|^(inline|block)-size$/.test(prop)) {
        const bad = value.replace(/calc\([^)]*var\([^)]*\)[^)]*\)|var\([^)]*\)/g, '').match(/(?<![\w.-])(\d+(?:\.\d+)?)(px|rem|em)\b/g);
        const off = (bad || []).filter((x) => !(/px$/.test(x) && parseFloat(x) <= 2));
        if (off.length) errors.push(`size  ${where} (hand-typed size: ${off.join(', ')}; use a size token or let the content size it)`);
      }
      if (/^background(-color)?$/.test(prop) && ACCENT.test(value) && LARGE.test(selector))
        errors.push(`accent ${where} (màu nhấn tô vùng lớn; dùng fill trung tính)`);
    }
    rest = close >= 0 ? rest.slice(close + 1) : '';
    if (close < 0) break;
  }
}

if (errors.length) {
  console.log(`❌ ${file}: ${errors.length} lỗi CSS mock (rules/frontend.md, DESIGN.md Don't). Bỏ qua có lý do: /* mock-lint: allow <lý do> */`);
  errors.slice(0, 20).forEach((e) => console.log('   - ' + e));
  if (errors.length > 20) console.log(`   … và ${errors.length - 20} lỗi nữa`);
  process.exit(1);
}
console.log(`✅ ${file} (CSS mock sạch)`);
