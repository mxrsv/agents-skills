// Shared by page.mjs and axis-lint.mjs: open a URL in headless Chrome and evaluate JavaScript in it. No window opens.
// Needs Node 22+ (global WebSocket) and Google Chrome.
import { spawn } from 'node:child_process';
import { mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
const sleep = ms => new Promise(r => setTimeout(r, ms));

export const argv = args => k => { const i = args.indexOf(k); return i > 0 ? args[i + 1] : undefined; };

// Returns { send, evaluate, close }. Waits for load, `wait` (a selector, up to 20 s), fonts and 2 frames; hides dev overlays.
export async function openPage(url, { width = 1280, height = 800, dpr = 1, wait } = {}) {
  const port = 9300 + Math.floor(Math.random() * 600);
  const profile = mkdtempSync(join(tmpdir(), 'kva-chrome-'));
  const chrome = spawn(CHROME, ['--headless=new', '--disable-gpu', '--hide-scrollbars', `--remote-debugging-port=${port}`,
    `--user-data-dir=${profile}`, 'about:blank'], { stdio: 'ignore' });
  let ws;
  const close = async () => {
    try { ws?.close(); } catch {}
    try { chrome.kill(); } catch {}
    await new Promise(r => { if (chrome.exitCode !== null) r(); else { chrome.once('exit', r); setTimeout(r, 3000); } });
    try { rmSync(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }); } catch {}
  };
  for (let i = 0; i < 75 && !ws; i++) {
    try {
      const page = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find(t => t.type === 'page');
      if (page) ws = new WebSocket(page.webSocketDebuggerUrl);
    } catch {}
    if (!ws) await sleep(200);
  }
  if (!ws) { await close(); throw new Error('Chrome did not start'); }
  await new Promise(r => { ws.onopen = r; });
  let id = 0; const pending = {};
  ws.onmessage = e => { const m = JSON.parse(e.data); if (m.id && pending[m.id]) { pending[m.id](m); delete pending[m.id]; } };
  const send = (method, params = {}) => new Promise(r => { const i = ++id; pending[i] = r; ws.send(JSON.stringify({ id: i, method, params })); });
  const evaluate = async expr => {
    const r = (await send('Runtime.evaluate', { expression: expr, returnByValue: true, awaitPromise: true })).result;
    if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text);
    return r.result?.value;
  };

  await send('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: dpr, mobile: false });
  await send('Page.enable');
  await send('Page.navigate', { url });
  for (let i = 0; i < 100; i++) {
    const ready = await evaluate(`document.readyState === 'complete' && ${wait ? `!!document.querySelector(${JSON.stringify(wait)})` : 'true'}`);
    if (ready) break;
    if (i === 99) { await close(); throw new Error(`timed out waiting for ${wait || 'load'}`); }
    await sleep(200);
  }
  await evaluate(`document.fonts.ready.then(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))))`);
  await evaluate(`for (const s of ['nextjs-portal', '[data-nextjs-toast]', 'vite-error-overlay', '#webpack-dev-server-client-overlay'])
    document.querySelectorAll(s).forEach(e => e.style.setProperty('display', 'none', 'important'))`);
  return { send, evaluate, close };
}
