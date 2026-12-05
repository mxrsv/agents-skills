// Read real box positions and styles from a live page (and optionally screenshot it) in headless Chrome.
//
// Run: node page.mjs URL [--size 1280x800] [--dpr 1] [--wait SELECTOR] [--boxes SELECTOR] [--shot OUT.png]
//
//   --boxes  CSS selector; prints JSON per match: x, y, w, h, padding, margin, gap, radius, border,
//            font (size/weight/line-height), color, background. Default: none (screenshot only).
//   --wait   wait until this selector exists (up to 20 s); always waits for load, fonts and 2 frames.
//   --shot   save a PNG of the viewport. Dev overlays (Next.js, Vite, webpack) are hidden first.
//   --dpr    device pixel ratio; with --dpr 2 the PNG is 2x and box numbers stay in CSS px.
// No window opens. Needs Node 22+ (global WebSocket) and Google Chrome.
import { spawn } from 'node:child_process';
import { mkdtempSync, writeFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const args = process.argv.slice(2);
const url = args[0];
const opt = k => { const i = args.indexOf(k); return i > 0 ? args[i + 1] : undefined; };
if (!url || url === '--help' || url === '-h') {
  console.log('node page.mjs URL [--size 1280x800] [--dpr 1] [--wait SELECTOR] [--boxes SELECTOR] [--shot OUT.png]');
  process.exit(url ? 0 : 1);
}
const [W, H] = (opt('--size') || '1280x800').split('x').map(Number);
const dpr = Number(opt('--dpr') || 1);
const CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const port = 9300 + Math.floor(Math.random() * 600);
const profile = mkdtempSync(join(tmpdir(), 'kva-chrome-'));
const chrome = spawn(CHROME, ['--headless=new', '--disable-gpu', '--hide-scrollbars', `--remote-debugging-port=${port}`,
  `--user-data-dir=${profile}`, 'about:blank'], { stdio: 'ignore' });
const sleep = ms => new Promise(r => setTimeout(r, ms));
const done = async code => {
  try { chrome.kill(); } catch {}
  await new Promise(r => { if (chrome.exitCode !== null) r(); else { chrome.once('exit', r); setTimeout(r, 3000); } });
  try { rmSync(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }); } catch {}
  process.exit(code);
};

let ws;
for (let i = 0; i < 75 && !ws; i++) {
  try {
    const page = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find(t => t.type === 'page');
    if (page) ws = new WebSocket(page.webSocketDebuggerUrl);
  } catch {}
  if (!ws) await sleep(200);
}
if (!ws) { console.error('Chrome did not start'); await done(1); }
await new Promise(r => { ws.onopen = r; });
let id = 0; const pending = {};
ws.onmessage = e => { const m = JSON.parse(e.data); if (m.id && pending[m.id]) { pending[m.id](m); delete pending[m.id]; } };
const send = (method, params = {}) => new Promise(r => { const i = ++id; pending[i] = r; ws.send(JSON.stringify({ id: i, method, params })); });
const evaluate = async expr => (await send('Runtime.evaluate', { expression: expr, returnByValue: true, awaitPromise: true })).result.result?.value;

await send('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: dpr, mobile: false });
await send('Page.enable');
await send('Page.navigate', { url });
const wait = opt('--wait');
for (let i = 0; i < 100; i++) {
  const ready = await evaluate(`document.readyState === 'complete' && ${wait ? `!!document.querySelector(${JSON.stringify(wait)})` : 'true'}`);
  if (ready) break;
  if (i === 99) { console.error(`timed out waiting for ${wait || 'load'}`); await done(1); }
  await sleep(200);
}
await evaluate(`document.fonts.ready.then(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))))`);
await evaluate(`for (const s of ['nextjs-portal', '[data-nextjs-toast]', 'vite-error-overlay', '#webpack-dev-server-client-overlay'])
  document.querySelectorAll(s).forEach(e => e.style.setProperty('display', 'none', 'important'))`);

const sel = opt('--boxes');
if (sel) {
  // Colours come back as lab()/oklch(); a 1x1 canvas turns them into rgba() that oklch.py reads.
  const boxes = await evaluate(`(() => { const cx = document.createElement('canvas').getContext('2d', { willReadFrequently: true });
    const rgb = v => { cx.clearRect(0, 0, 1, 1); cx.fillStyle = '#000'; cx.fillStyle = v; cx.fillRect(0, 0, 1, 1);
      const [r, g, b, a] = cx.getImageData(0, 0, 1, 1).data; return a === 255 ? 'rgb(' + r + ' ' + g + ' ' + b + ')' : 'rgba(' + r + ' ' + g + ' ' + b + ' / ' + (a / 255).toFixed(2) + ')'; };
    return [...document.querySelectorAll(${JSON.stringify(sel)})].map(e => {
    const r = e.getBoundingClientRect(), c = getComputedStyle(e);
    const four = p => [c[p + 'Top'], c[p + 'Right'], c[p + 'Bottom'], c[p + 'Left']].map(v => parseFloat(v)).join(' ');
    return { el: e.tagName.toLowerCase() + (e.id ? '#' + e.id : '') + (e.classList.length ? '.' + [...e.classList].slice(0, 3).join('.') : ''),
      x: Math.round(r.left * 10) / 10, y: Math.round(r.top * 10) / 10, w: Math.round(r.width * 10) / 10, h: Math.round(r.height * 10) / 10,
      padding: four('padding'), margin: four('margin'), gap: c.gap, radius: c.borderRadius,
      border: c.borderTopWidth + ' ' + c.borderTopStyle + ' ' + rgb(c.borderTopColor),
      font: c.fontSize + '/' + c.lineHeight + ' ' + c.fontWeight, color: rgb(c.color), background: rgb(c.backgroundColor) };
  }); })()`);
  console.log(JSON.stringify(boxes, null, 1));
}
const shot = opt('--shot');
if (shot) {
  const s = await send('Page.captureScreenshot', { format: 'png' });
  writeFileSync(shot, Buffer.from(s.result.data, 'base64'));
  console.error(`saved ${shot} (${W * dpr}x${H * dpr})`);
}
ws.close();
await done(0);
