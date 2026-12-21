#!/usr/bin/env node
// mock-gate.mjs <mock.html> [--spec spec.md] [--map JSON] [--themes dark,light] [--sizes regular,compact] [--model M]
//               [--no-model] [--out gate.json]
// Gate between drawing a mock and showing it, judged by a different model than the one that drew it
// (Gemini through the Antigravity CLI `agy`) with a fixed brief, per screen × theme × size, with evidence.
//   Redesign (MOCK.replaces set): BEFORE (today's screen) against AFTER (the mock) on grouping, ownership,
//     hierarchy and finish, brief mock-gate-brief.md; verdict better | same | worse.
//     Why: on 2026-12-12 a Settings mock worse than the old screen passed every other check.
//   New screen (MOCK.replaces null): the mock against MOCK.siblings, the 1-2 existing screens closest in
//     kind, on density, button tiers, spacing and grouping, brief mock-gate-fit-brief.md; verdict fits | differs.
//     With no sibling (the first screen of a new app) MOCK.reference must name an external reference
//     ({ name, src }); without one the gate stops and the owner is asked for it.
//     Coverage, checked in the DOM before any model call: MOCK.covers ([what, state, selector]) must map every
//     requirement line of the spec (its "## Requirements", else "## Decisions") and the states empty, loading,
//     error, many and long to an element drawn in that state. "what" is a fragment of the requirement line
//     (8+ characters) or the state name. A missing or undrawn one fails the gate. A state the screen can never
//     show is covered as ['empty', 'n/a: <why>', null] and listed in gate.json.
// Clipping is measured, not judged: layout-check.mjs runs on every AFTER/MOCK shot and its clipped text and
// controls go into the brief with the pair.
// The nearest DESIGN.md above the mock (or --design) goes into the brief. Approved changes the judge must not
// count: --spec "## Decisions" lines, replaces.dropped entries with "owner OK", replaces.kept.
// Pairs: MOCK.replaces.map ({ "page=agents": ["accounts"] }) or --map; for a new screen the default is the
// first preset's state against every sibling. Old-screen images: <mockdir>/before/<name>-<theme>-<size>.png;
// sibling images: <mockdir>/siblings/<name>-<theme>-<size>.png (the repo capture tool).
// Every image is copied and email-masked with Vision OCR before it leaves the machine; without OCR the gate
// refuses to send. --no-model runs only the measured parts (coverage, clipping).
// Incremental: each pair's key (sha256 of the AFTER and BEFORE/sibling image bytes, the brief, the shared context,
// the pair's clipping and the model id) is stored in gate.json; a later run reuses every pair whose key matches and
// sends only changed pairs, still grouped by screen; nothing changed → no model call. A changed brief, context or
// model, or --full, re-judges every pair. --brief <file> uses another brief (tests).
// Flip guard: a newly judged pair that comes back worse (new screen: differs) is judged twice more, alone, and
// the majority of the three verdicts is kept and cached (gate.json: votes, rechecked, recheckSeconds).
// Exit: 0 better, same or fits; 1 worse, differs or coverage missing; 2 setup error or the owner must name a reference.
import { execFile } from 'node:child_process';
import { createHash } from 'node:crypto';
import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { homedir, tmpdir } from 'node:os';
import { basename, dirname, join, resolve } from 'node:path';
import { promisify } from 'node:util';
import { HERE, SIZES, loadPlaywright, maskEmailsInPage, maskImage, mockHash, openMock, parseState, readMock, stateQuery } from './mock-lib.mjs';
import { checkPage } from './layout-check.mjs';

const run = promisify(execFile);
const argv = process.argv.slice(2);
const flags = {}; const pos = [];
for (let i = 0; i < argv.length; i += 1) {
  if (argv[i] === '--no-model' || argv[i] === '--full') { flags[argv[i].slice(2)] = true; continue; }
  if (argv[i].startsWith('--')) { flags[argv[i].slice(2)] = argv[i + 1]; i += 1; } else pos.push(argv[i]);
}
const die = (m) => { console.error(`❌ ${m}`); process.exit(2); };
const file = resolve(pos[0] || die('usage: mock-gate.mjs <mock.html> [--spec ..] [--map JSON] [--themes ..] [--sizes ..] [--model ..] [--no-model]'));
if (!existsSync(file)) die(`no such file ${file}`);
const dir = dirname(file);
const live = !flags['no-model'];
const model = flags.model || process.env.MOCK_GATE_MODEL || 'gemini-4-neon';
const drawnBy = flags['drawn-by'] || 'claude';
// The judge must not be the model family that drew the mock.
const family = (m) => (/claude|opus|sonnet|haiku|fable/i.test(m) ? 'claude' : /gemini/i.test(m) ? 'gemini' : /gpt|codex|o\d/i.test(m) ? 'openai' : m);
if (live && family(model) === family(drawnBy)) die(`gate model ${model} is the same family as the drawer (${drawnBy}); use a different model`);
const agy = flags.agy || process.env.AGY_BIN || join(homedir(), '.gemini', 'bin', 'agy');
if (live && !existsSync(agy)) die(`Antigravity CLI not found at ${agy} (set AGY_BIN)`);
// `agy -p` on a signed-out CLI opens Google sign-in in the browser on every call; `agy models` only exits
// with "Please sign in", so check it first and stop instead of looping the OAuth page.
if (live) {
  const signedOut = await run(agy, ['models'], { timeout: 30000 }).then(
    () => false,
    (e) => /please sign in|not signed in|authentication required/i.test(`${e.stderr || ''}${e.stdout || ''}`),
  );
  if (signedOut) die('Antigravity CLI is signed out: run `agy` once in a terminal to sign in, or pass --no-model');
}
const themes = (flags.themes || 'dark,light').split(',');
const sizes = (flags.sizes || 'regular,compact').split(',');
for (const s of sizes) if (!SIZES[s]) die(`unknown size ${s}`);

const mock = readMock(file);
const isNew = mock.replaces === null;
const base = { ...(mock.presets?.[0]?.[1] || {}) };
delete base.theme; delete base.size;
const spec = flags.spec ? readFileSync(resolve(flags.spec), 'utf8') : '';
const section = (name) => (spec.split(/^## /m).find((x) => new RegExp(`^${name}\\b`).test(x)) || '').split('\n').filter((l) => /^- /.test(l)).map((l) => l.slice(2).trim());

// Pairs and the images they are judged against.
let map = flags.map ? JSON.parse(flags.map) : mock.replaces?.map;
let refDir = 'before';
let reference = null;
if (isNew) {
  const sib = Array.isArray(mock.siblings) ? mock.siblings : [];
  if (sib.length > 2) die('MOCK.siblings names one or two existing screens, closest in kind');
  if (sib.length) refDir = 'siblings';
  else if (mock.reference?.name && mock.reference?.src) reference = resolve(dir, mock.reference.src);
  else die('new screen with no sibling: ask the owner for a named external reference, then set MOCK.reference = { name, src, keep }');
  if (reference && live && !existsSync(reference)) die(`reference image not found: ${reference}`);
  map ||= { [stateQuery(base)]: sib.length ? sib : [mock.reference.name] };
}
if (!map || !Object.keys(map).length) die('no pairs: set MOCK.replaces.map ({ "page=agents": ["accounts"] }) or pass --map');

const screens = []; const missing = [];
for (const [q, olds] of Object.entries(map)) {
  const pairs = [];
  for (const theme of themes) for (const size of sizes) {
    const before = olds.map((o) => reference || join(dir, refDir, `${o}-${theme}-${size}.png`));
    before.filter((b) => !existsSync(b)).forEach((b) => missing.push(b));
    pairs.push({ state: q, olds, theme, size, before });
  }
  screens.push({ state: q, olds, pairs });
}
if (missing.length && live) die(`missing ${isNew ? 'sibling' : 'BEFORE'} images (capture them first):\n   ${missing.join('\n   ')}`);

const work = mkdtempSync(join(tmpdir(), 'mock-gate-'));
const cleanup = () => rmSync(work, { recursive: true, force: true });
const started = Date.now();
const { chromium } = await loadPlaywright(dir).catch((e) => { cleanup(); die(e.message); });
const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1400, height: 900 }, deviceScaleFactor: 2 });

// Coverage (new screens): every requirement and required state maps to an element drawn in its state.
const REQUIRED_STATES = ['empty', 'loading', 'error', 'many', 'long'];
const coverage = { missing: [], undrawn: [] };
if (isNew) {
  const covers = Array.isArray(mock.covers) ? mock.covers : [];
  const norm = (t) => String(t).toLowerCase().replace(/[`*_]/g, '').replace(/\s+/g, ' ');
  const reqs = section('Requirements').length ? section('Requirements') : section('Decisions');
  for (const r of reqs) if (!covers.some(([what]) => String(what).length >= 8 && norm(r).includes(norm(what)))) coverage.missing.push(`requirement: ${r.slice(0, 100)}`);
  for (const st of REQUIRED_STATES) if (!covers.some(([what]) => what === st)) coverage.missing.push(`state: ${st}`);
  for (const [what, q, sel] of covers) {
    // ['empty', 'n/a: why this screen never shows it', null]: a state that cannot occur, with the reason.
    if (sel === null && /^n\/a:\s*\S.{8,}/.test(String(q))) { coverage.notApplicable = [...(coverage.notApplicable || []), `${what}: ${q.slice(4).trim()}`]; continue; }
    const st = parseState(q);
    await openMock(page, file, { ...base, ...st }, { theme: st.theme || themes[0], size: st.size || sizes[0] });
    const shown = await page.evaluate((s) => { const el = document.querySelector(`#stage ${s}`) || document.querySelector(s); if (!el) return false; const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0; }, sel).catch(() => false);
    if (!shown) coverage.undrawn.push(`${String(what).slice(0, 60)} → ${q} ${sel}`);
  }
}

// AFTER shots with measured clipping. Images are hashed here and masked later, only for pairs sent to the model.
const sha = (x) => createHash('sha256').update(x).digest('hex');
let n = 0;
for (const sc of screens) for (const p of sc.pairs) {
  n += 1;
  p.id = `p${n}`;
  await openMock(page, file, { ...base, ...parseState(sc.state) }, { theme: p.theme, size: p.size });
  p.clipped = (await checkPage(page, '#stage')).clipped;
  await maskEmailsInPage(page);
  if (!live) continue;
  p.raw = join(work, `${p.id}-after.raw.png`);
  await page.locator('#stage').screenshot({ path: p.raw, animations: 'disabled', caret: 'hide' });
  p.afterSha = sha(readFileSync(p.raw));
  p.beforeShas = p.before.map((b) => sha(readFileSync(b)));
}
await browser.close();
function maskPair(p) {
  p.afterFile = `${p.id}-after.png`;
  p.masked = maskImage(p.raw, join(work, p.afterFile));
  p.beforeFiles = p.before.map((b, i) => {
    const name = `${p.id}-${isNew ? 'sibling' : 'before'}-${p.olds[i]}.png`;
    p.masked += maskImage(b, join(work, name));
    return name;
  });
}

const AXES = isNew ? ['density', 'tiers', 'spacing', 'grouping'] : ['grouping', 'ownership', 'hierarchy', 'finish'];
const VERDICTS = isNew ? ['fits', 'differs'] : ['better', 'same', 'worse'];
const SIDES = isNew ? ['sibling', 'mock'] : ['before', 'after'];
const evidence = { axis: { type: 'string', enum: AXES }, severity: { type: 'string', enum: ['major', 'minor'] }, [SIDES[0]]: { type: 'string' }, [SIDES[1]]: { type: 'string' } };
if (!isNew) evidence.direction = { type: 'string', enum: ['better', 'worse'] };
const schema = {
  type: 'object',
  properties: { pairs: { type: 'array', items: { type: 'object', required: ['id', 'verdict', 'axes', 'evidence'], properties: {
    id: { type: 'string' },
    verdict: { type: 'string', enum: VERDICTS },
    axes: { type: 'object', properties: Object.fromEntries(AXES.map((a) => [a, { type: 'string', enum: isNew ? ['fits', 'differs'] : ['better', 'same', 'worse'] }])), required: AXES },
    evidence: { type: 'array', items: { type: 'object', properties: evidence, required: Object.keys(evidence) } },
  } } } },
  required: ['pairs'],
};

const approved = [...section('Decisions')];
for (const d of mock.replaces?.dropped || []) if (/owner OK|chủ OK/i.test(d)) approved.push(`Dropped: ${d}`);
for (const k of mock.replaces?.kept || []) approved.push(`Kept or moved: ${k}`);
// The repo's design system, so its own patterns (ghost buttons, neutral switches) are not read as defects.
let designFile = flags.design ? resolve(flags.design) : null;
for (let d = dir; !designFile && d !== dirname(d); d = dirname(d)) if (existsSync(join(d, 'DESIGN.md'))) designFile = join(d, 'DESIGN.md');
const design = designFile ? readFileSync(designFile, 'utf8') : 'None given.';
const briefFile = flags.brief ? resolve(flags.brief) : join(HERE, isNew ? 'mock-gate-fit-brief.md' : 'mock-gate-brief.md');
const briefText = readFileSync(briefFile, 'utf8');
const brief = briefText
  .replace('{{APPROVED}}', approved.length ? approved.map((a) => `- ${a}`).join('\n') : '- None.')
  .replace('{{DESIGN}}', design);
// Cache (incremental gate): a pair is judged again only when its key changes. The key covers everything the model
// sees for that pair: both images' bytes, the brief, the shared context (approved changes, DESIGN.md, schema, mode),
// the pair's measured clipping and the model id. Exact keys only.
const briefSha = sha(briefText);
const contextSha = sha(JSON.stringify({ mode: isNew ? 'new-screen' : 'redesign', approved, design, schema }));
const outFile = resolve(flags.out || join(dir, 'gate.json'));
let prev = null;
try { prev = existsSync(outFile) ? JSON.parse(readFileSync(outFile, 'utf8')) : null; } catch { prev = null; }
const prevPairs = new Map((prev?.pairs || []).filter((x) => x.key).map((x) => [`${x.state}|${x.theme}|${x.size}`, x]));
const fullReason = flags.full ? '--full' : !prev ? 'no earlier gate.json' : prev.briefSha !== briefSha ? 'brief changed'
  : prev.contextSha !== contextSha ? 'shared context changed' : prev.model !== model ? 'model changed' : null;
for (const sc of screens) for (const p of sc.pairs) {
  if (!live) continue;
  p.key = sha(JSON.stringify({ after: p.afterSha, before: p.beforeShas, briefSha, contextSha, clipped: p.clipped, model }));
  const old = prevPairs.get(`${p.state}|${p.theme}|${p.size}`);
  p.cached = !fullReason && old?.key === p.key ? old : null;
  if (!p.cached) maskPair(p);
}
const clipLine = (p) => (p.clipped.length ? p.clipped.map((c) => `${c.kind} "${c.text}" cut ${c.cut}px`).join('; ') : 'none');

async function judge(sc) {
  if (!sc.pairs.length) return { byId: new Map() };
  modelCalls += 1;
  const [A, B] = isNew ? ['SIBLING', 'MOCK'] : ['BEFORE', 'AFTER'];
  const list = sc.pairs.map((p) => `- ${p.id} (${p.theme}, ${p.size}): ${A} ${p.beforeFiles.join(' + ')}; ${B} ${p.afterFile}; clipped in ${B}: ${clipLine(p)}`).join('\n');
  const prompt = brief.replace('{{PAIRS}}', `Images are in ${work}.\n${list}`);
  const schemaFile = join(work, 'schema.json');
  writeFileSync(schemaFile, JSON.stringify(schema));
  let last = '';
  for (let attempt = 1; attempt <= 2; attempt += 1) {
    try {
      const { stdout } = await run(agy, ['-p', prompt, '--model', model, '--effort', 'high', '--mode', 'plan', '--add-dir', work,
        '--output-format', 'json', '--json-schema', schemaFile, '--print-timeout', '600s'], { cwd: work, maxBuffer: 32 << 20, timeout: 660_000 });
      const out = JSON.parse(stdout);
      const so = out.structured_output || JSON.parse(out.response);
      const byId = new Map((so.pairs || []).map((x) => [x.id, x]));
      if (sc.pairs.every((p) => byId.has(p.id))) return { byId };
      last = `answer lacks pairs ${sc.pairs.filter((p) => !byId.has(p.id)).map((p) => p.id).join(', ')}`;
    } catch (e) { last = String(e.message || e).slice(0, 300); }
  }
  throw new Error(`model call failed for ${sc.state}: ${last}`);
}

// Only changed pairs go to the model, still one call per screen.
let results = [];
let modelCalls = 0;
if (live) {
  try { results = await Promise.all(screens.map((sc) => judge({ ...sc, pairs: sc.pairs.filter((p) => !p.cached) }))); } catch (e) { cleanup(); die(e.message); }
}
const judgedAt = new Date().toISOString();

// The script, not the model, applies the rule: only findings that describe both images count.
// Redesign: a pair is worse when its major worse findings outnumber its major better ones.
// New screen: a pair differs when a major misfit stands.
const has = (s) => typeof s === 'string' && s.trim().length > 3;
const ruleVerdict = (a) => {
  const ev = (a?.evidence || []).filter((e) => has(e[SIDES[0]]) && has(e[SIDES[1]]));
  if (isNew) return ev.some((e) => e.severity === 'major') ? 'differs' : 'fits';
  const net = ev.filter((e) => e.direction === 'worse' && e.severity === 'major').length - ev.filter((e) => e.direction === 'better' && e.severity === 'major').length;
  return net > 0 ? 'worse' : net < 0 ? 'better' : 'same';
};
// Flip guard (owner, 2026-12-12): a newly judged pair that comes back worse (or differs) is judged twice more,
// only that pair, and the majority of the three verdicts is kept and cached. Ties cannot happen with three.
const BAD = isNew ? 'differs' : 'worse';
let recheckSeconds = 0; let rechecked = 0;
if (live) {
  const flagged = screens.map((sc, i) => sc.pairs.filter((p) => !p.cached && ruleVerdict(results[i].byId.get(p.id)) === BAD));
  rechecked = flagged.flat().length;
  if (rechecked) {
    const t0 = Date.now();
    let extra;
    try {
      extra = await Promise.all([1, 2].map(() => Promise.all(screens.map((sc, i) => judge({ ...sc, pairs: flagged[i] })))));
    } catch (e) { cleanup(); die(e.message); }
    recheckSeconds = Math.round((Date.now() - t0) / 1000);
    screens.forEach((sc, i) => flagged[i].forEach((p) => {
      const runs = [results[i].byId.get(p.id), extra[0][i].byId.get(p.id), extra[1][i].byId.get(p.id)];
      const votes = runs.map(ruleVerdict);
      const count = (v) => votes.filter((x) => x === v).length;
      const keep = votes.reduce((best, v) => (count(v) > count(best) ? v : best), votes[0]);
      results[i].byId.set(p.id, { ...runs[votes.indexOf(keep)], votes });
    }));
  }
}
const pairsOut = [];
screens.forEach((sc, i) => sc.pairs.forEach((p) => {
  const a = p.cached || (live ? results[i].byId.get(p.id) : null);
  const ev = (a?.evidence || []).filter((e) => has(e[SIDES[0]]) && has(e[SIDES[1]]));
  const verdict = a ? ruleVerdict(a) : null;
  pairsOut.push({ state: p.state, [isNew ? 'siblings' : 'before']: p.olds, theme: p.theme, size: p.size, verdict, ...(a?.votes ? { votes: a.votes } : {}),
    modelVerdict: p.cached ? p.cached.modelVerdict : a?.verdict, axes: a?.axes, evidence: ev, clipped: p.clipped,
    ...(live ? { key: p.key, cached: !!p.cached, judgedAt: p.cached ? p.cached.judgedAt : judgedAt, masked: p.cached ? p.cached.masked : p.masked } : {}) });
}));
const covered = !coverage.missing.length && !coverage.undrawn.length;
let verdict;
if (!live) verdict = isNew && !covered ? 'differs' : 'unjudged';
else if (isNew) verdict = !covered || pairsOut.some((p) => p.verdict === 'differs') ? 'differs' : 'fits';
else verdict = pairsOut.some((p) => p.verdict === 'worse') ? 'worse' : pairsOut.filter((p) => p.verdict === 'better').length * 2 >= pairsOut.length ? 'better' : 'same';
const seconds = Math.round((Date.now() - started) / 1000);
const cachedN = pairsOut.filter((p) => p.cached).length;
const report = { mock: basename(file), hash: mockHash(file), mode: isNew ? 'new-screen' : 'redesign', verdict, model: live ? model : null, drawnBy,
  brief: basename(briefFile), briefSha, contextSha, modelCalls, cachedPairs: cachedN, fullRun: fullReason, rechecked, recheckSeconds, approved: approved.length, design: designFile ? `${basename(dirname(designFile))}/DESIGN.md` : null,
  ...(isNew ? { coverage, reference: reference ? mock.reference.name : null } : {}), ranAt: new Date().toISOString(), seconds, pairs: pairsOut };
if (live) writeFileSync(outFile, `${JSON.stringify(report, null, 1)}\n`);
cleanup();

const bad = ['worse', 'differs'].includes(verdict);
console.log(`${bad ? '❌' : '✅'} gate ${verdict} (${isNew ? 'new screen' : 'redesign'}, ${live ? model : 'no model'}, ${pairsOut.length} pairs, ${seconds}s)${live ? ` → ${outFile}` : ''}`);
if (live) console.log(`   ${cachedN} cached, ${pairsOut.length - cachedN} judged, ${modelCalls} model call(s)${fullReason ? ` (full run: ${fullReason})` : ''}${rechecked ? `; ${rechecked} ${BAD} pair(s) judged twice more, +${recheckSeconds}s` : ''}`);
for (const m of coverage.missing) console.log(`   - not covered: ${m}`);
for (const m of coverage.undrawn) console.log(`   - covered but not drawn: ${m}`);
for (const p of pairsOut) {
  const clip = p.clipped.length ? ` · clipped: ${p.clipped.map((c) => `"${c.text.slice(0, 30)}"`).join(', ')}` : '';
  console.log(`   ${String(p.verdict ?? '-').padEnd(7)} ${p.cached ? 'cached ' : live ? 'judged ' : ''}${p.state} vs ${(p.before || p.siblings).join('+')} · ${p.theme} ${p.size}${clip}${p.votes ? ` (votes ${p.votes.join('/')})` : ''}`);
  for (const e of p.evidence.filter((x) => x.severity === 'major' && (isNew || x.direction === 'worse')).slice(0, 3))
    console.log(`      - ${e.axis}: ${SIDES[0].toUpperCase()} ${e[SIDES[0]].slice(0, 110)} | ${SIDES[1].toUpperCase()} ${e[SIDES[1]].slice(0, 110)}`);
}
process.exit(bad ? 1 : 0);
