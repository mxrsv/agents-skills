#!/usr/bin/env node
// mock-gate.mjs <mock.html> [--spec spec.md] [--map JSON] [--themes dark,light] [--sizes regular,compact] [--model M] [--out gate.json]
// Before/after gate: a different model than the one that drew the mock (Gemini through the
// Antigravity CLI `agy`, the route the first before/after review used) compares today's screen with
// the mock per screen × theme × size on grouping, ownership, hierarchy and finish, with the fixed
// brief in mock-gate-brief.md. Writes gate.json next to the mock: verdict better | same | worse,
// the mock hash it judged, and the evidence. "worse" needs major evidence from both images.
// Why: on 2026-12-12 a Settings mock that was worse than the old screen passed every other check;
// only a before/after comparison by another model caught it.
//
// The nearest DESIGN.md above the mock (or --design) goes into the brief as the app's design system.
// Approved changes the judge must not count as worse: --spec <spec.md> (its "## Decisions" lines),
// replaces.dropped entries with "owner OK", and replaces.kept ("control → where it lives now").
// Pairs come from MOCK.replaces.map ({ "page=agents": ["accounts", "providers"] }) or --map.
// BEFORE images: <mockdir>/before/<old screen>-<theme>-<size>.png (the repo capture tool).
// AFTER images: shot here from the mock (state = first preset + the map's state).
// Every image is copied and email-masked with Vision OCR before it leaves the machine; when OCR
// is unavailable the gate refuses to send.
// Exit: 0 better or same, 1 worse, 2 setup error (no pairs, missing images, model failure).
import { execFile } from 'node:child_process';
import { copyFileSync, existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { homedir, tmpdir } from 'node:os';
import { basename, dirname, join, resolve } from 'node:path';
import { promisify } from 'node:util';
import { HERE, SIZES, loadPlaywright, maskEmailsInPage, maskImage, mockHash, openMock, parseState, readMock } from './mock-lib.mjs';

const run = promisify(execFile);
const argv = process.argv.slice(2);
const flags = {}; const pos = [];
for (let i = 0; i < argv.length; i += 1) {
  if (argv[i].startsWith('--')) { flags[argv[i].slice(2)] = argv[i + 1]; i += 1; } else pos.push(argv[i]);
}
const die = (m) => { console.error(`❌ ${m}`); process.exit(2); };
const file = resolve(pos[0] || die('usage: mock-gate.mjs <mock.html> [--map JSON] [--themes ..] [--sizes ..] [--model ..]'));
const dir = dirname(file);
const model = flags.model || process.env.MOCK_GATE_MODEL || 'gemini-4-neon';
const drawnBy = flags['drawn-by'] || 'claude';
// The judge must not be the model family that drew the mock.
const family = (m) => (/claude|opus|sonnet|haiku|fable/i.test(m) ? 'claude' : /gemini/i.test(m) ? 'gemini' : /gpt|codex|o\d/i.test(m) ? 'openai' : m);
if (family(model) === family(drawnBy)) die(`gate model ${model} is the same family as the drawer (${drawnBy}); use a different model`);
const agy = flags.agy || process.env.AGY_BIN || join(homedir(), '.gemini', 'bin', 'agy');
if (!existsSync(agy)) die(`Antigravity CLI not found at ${agy} (set AGY_BIN)`);
const themes = (flags.themes || 'dark,light').split(',');
const sizes = (flags.sizes || 'regular,compact').split(',');
for (const s of sizes) if (!SIZES[s]) die(`unknown size ${s}`);

const mock = readMock(file);
const map = flags.map ? JSON.parse(flags.map) : mock.replaces?.map;
if (!map || !Object.keys(map).length) die('no pairs: set MOCK.replaces.map ({ "page=agents": ["accounts"] }) or pass --map');
const base = { ...(mock.presets?.[0]?.[1] || {}) };
delete base.theme; delete base.size;

const work = mkdtempSync(join(tmpdir(), 'mock-gate-'));
const started = Date.now();
const screens = [];
const missing = [];
for (const [q, olds] of Object.entries(map)) {
  const pairs = [];
  for (const theme of themes) for (const size of sizes) {
    const before = olds.map((o) => join(dir, 'before', `${o}-${theme}-${size}.png`));
    before.filter((b) => !existsSync(b)).forEach((b) => missing.push(b));
    pairs.push({ state: q, olds, theme, size, before });
  }
  screens.push({ state: q, olds, pairs });
}
if (missing.length) { rmSync(work, { recursive: true, force: true }); die(`missing BEFORE images (capture them first):\n   ${missing.join('\n   ')}`); }

// AFTER shots, then mask every image into the work folder.
const { chromium } = await loadPlaywright(dir).catch((e) => { rmSync(work, { recursive: true, force: true }); die(e.message); });
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1400, height: 900 }, deviceScaleFactor: 2 });
let n = 0;
for (const sc of screens) for (const p of sc.pairs) {
  n += 1;
  p.id = `p${n}`;
  await openMock(page, file, { ...base, ...parseState(sc.state) }, { theme: p.theme, size: p.size });
  await maskEmailsInPage(page);
  const raw = join(work, `${p.id}-after.raw.png`);
  await page.locator('#stage').screenshot({ path: raw });
  p.afterFile = `${p.id}-after.png`;
  p.masked = maskImage(raw, join(work, p.afterFile));
  rmSync(raw);
  p.beforeFiles = p.before.map((b, i) => {
    const name = `${p.id}-before-${p.olds[i]}.png`;
    p.masked += maskImage(b, join(work, name));
    return name;
  });
}
await browser.close();

const schema = {
  type: 'object',
  properties: {
    pairs: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          id: { type: 'string' },
          verdict: { type: 'string', enum: ['better', 'same', 'worse'] },
          axes: {
            type: 'object',
            properties: Object.fromEntries(['grouping', 'ownership', 'hierarchy', 'finish'].map((a) => [a, { type: 'string', enum: ['better', 'same', 'worse'] }])),
            required: ['grouping', 'ownership', 'hierarchy', 'finish'],
          },
          evidence: {
            type: 'array',
            items: {
              type: 'object',
              properties: {
                axis: { type: 'string', enum: ['grouping', 'ownership', 'hierarchy', 'finish'] },
                direction: { type: 'string', enum: ['better', 'worse'] },
                severity: { type: 'string', enum: ['major', 'minor'] },
                before: { type: 'string' },
                after: { type: 'string' },
              },
              required: ['axis', 'direction', 'severity', 'before', 'after'],
            },
          },
        },
        required: ['id', 'verdict', 'axes', 'evidence'],
      },
    },
  },
  required: ['pairs'],
};
const schemaFile = join(work, 'schema.json');
writeFileSync(schemaFile, JSON.stringify(schema));
const approved = [];
if (flags.spec) {
  const spec = readFileSync(resolve(flags.spec), 'utf8');
  const sec = spec.split(/^## /m).find((x) => /^Decisions\b/.test(x)) || '';
  approved.push(...sec.split('\n').filter((l) => /^- /.test(l)).map((l) => l.slice(2).trim()));
}
for (const d of mock.replaces?.dropped || []) if (/owner OK|chủ OK/i.test(d)) approved.push(`Dropped: ${d}`);
for (const k of mock.replaces?.kept || []) approved.push(`Kept or moved: ${k}`);
// The repo's design system, so its own patterns (ghost buttons, neutral switches) are not read as defects.
let designFile = flags.design ? resolve(flags.design) : null;
for (let d = dir; !designFile && d !== dirname(d); d = dirname(d)) if (existsSync(join(d, 'DESIGN.md'))) designFile = join(d, 'DESIGN.md');
const design = designFile ? readFileSync(designFile, 'utf8') : 'None given.';
const brief = readFileSync(join(HERE, 'mock-gate-brief.md'), 'utf8')
  .replace('{{APPROVED}}', approved.length ? approved.map((a) => `- ${a}`).join('\n') : '- None.')
  .replace('{{DESIGN}}', design);

async function judge(sc) {
  const list = sc.pairs.map((p) => `- ${p.id} (${p.theme}, ${p.size}): BEFORE ${p.beforeFiles.join(' + ')}; AFTER ${p.afterFile}`).join('\n');
  const prompt = brief.replace('{{PAIRS}}', `Images are in ${work}.\n${list}`);
  let last = '';
  for (let attempt = 1; attempt <= 2; attempt += 1) {
    try {
      const { stdout } = await run(agy, ['-p', prompt, '--model', model, '--effort', 'high', '--mode', 'plan', '--add-dir', work,
        '--output-format', 'json', '--json-schema', schemaFile, '--print-timeout', '600s'], { cwd: work, maxBuffer: 32 << 20, timeout: 660_000 });
      const out = JSON.parse(stdout);
      const so = out.structured_output || JSON.parse(out.response);
      const byId = new Map((so.pairs || []).map((x) => [x.id, x]));
      if (sc.pairs.every((p) => byId.has(p.id))) return { byId, usage: out.usage, seconds: out.duration_seconds };
      last = `answer lacks pairs ${sc.pairs.filter((p) => !byId.has(p.id)).map((p) => p.id).join(', ')}`;
    } catch (e) { last = String(e.message || e).slice(0, 300); }
  }
  throw new Error(`model call failed for ${sc.state}: ${last}`);
}

let results;
try { results = await Promise.all(screens.map(judge)); } catch (e) { rmSync(work, { recursive: true, force: true }); die(e.message); }

// The script, not the model, applies the rule: only findings that describe both images count, and a pair is
// worse when its major worse findings outnumber its major better ones (better the other way, else same).
const has = (s) => typeof s === 'string' && s.trim().length > 3;
const pairsOut = [];
screens.forEach((sc, i) => sc.pairs.forEach((p) => {
  const a = results[i].byId.get(p.id);
  const ev = (a.evidence || []).filter((e) => has(e.before) && has(e.after));
  const majorWorse = ev.filter((e) => e.direction === 'worse' && e.severity === 'major');
  const majorBetter = ev.filter((e) => e.direction === 'better' && e.severity === 'major');
  const net = majorWorse.length - majorBetter.length;
  const verdict = net > 0 ? 'worse' : net < 0 ? 'better' : 'same';
  pairsOut.push({ state: p.state, before: p.olds, theme: p.theme, size: p.size, verdict, modelVerdict: a.verdict, axes: a.axes, evidence: ev, masked: p.masked });
}));
const verdict = pairsOut.some((p) => p.verdict === 'worse') ? 'worse'
  : pairsOut.filter((p) => p.verdict === 'better').length * 2 >= pairsOut.length ? 'better' : 'same';
const seconds = Math.round((Date.now() - started) / 1000);
const report = { mock: basename(file), hash: mockHash(file), verdict, model, drawnBy, brief: 'mock-gate-brief.md', approved: approved.length, design: designFile ? basename(dirname(designFile)) + '/DESIGN.md' : null, ranAt: new Date().toISOString(), seconds, pairs: pairsOut };
const outFile = resolve(flags.out || join(dir, 'gate.json'));
writeFileSync(outFile, `${JSON.stringify(report, null, 1)}\n`);
rmSync(work, { recursive: true, force: true });

const icon = { better: '✅', same: '✅', worse: '❌' }[verdict];
console.log(`${icon} gate ${verdict} (${model}, ${pairsOut.length} pairs, ${seconds}s) → ${outFile}`);
for (const p of pairsOut) {
  console.log(`   ${p.verdict.padEnd(6)} ${p.state} vs ${p.before.join('+')} · ${p.theme} ${p.size}`);
  for (const e of p.evidence.filter((x) => x.direction === 'worse' && x.severity === 'major').slice(0, 3))
    console.log(`      - ${e.axis}: BEFORE ${e.before.slice(0, 110)} | AFTER ${e.after.slice(0, 110)}`);
}
process.exit(verdict === 'worse' ? 1 : 0);
