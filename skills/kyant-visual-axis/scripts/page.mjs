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
import { writeFileSync } from 'node:fs';
import { argv, openPage } from './cdp.mjs';

const args = process.argv.slice(2);
const url = args[0];
const opt = argv(args);
if (!url || url === '--help' || url === '-h') {
  console.log('node page.mjs URL [--size 1280x800] [--dpr 1] [--wait SELECTOR] [--boxes SELECTOR] [--shot OUT.png]');
  process.exit(url ? 0 : 1);
}
const [W, H] = (opt('--size') || '1280x800').split('x').map(Number);
const dpr = Number(opt('--dpr') || 1);
let page;
try { page = await openPage(url, { width: W, height: H, dpr, wait: opt('--wait') }); } catch (e) { console.error(e.message); process.exit(1); }

const sel = opt('--boxes');
if (sel) {
  // Colours come back as lab()/oklch(); a 1x1 canvas turns them into rgba() that oklch.py reads.
  const boxes = await page.evaluate(`(() => { const cx = document.createElement('canvas').getContext('2d', { willReadFrequently: true });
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
  const s = await page.send('Page.captureScreenshot', { format: 'png' });
  writeFileSync(shot, Buffer.from(s.result.data, 'base64'));
  console.error(`saved ${shot} (${W * dpr}x${H * dpr})`);
}
await page.close();
process.exit(0);
