// Headless checks of the web build: loads it in Chrome, drives it through window.ns, saves screenshots.
//   node web/tools/check.cjs <script.js> [outDir]     (the script runs in the page: async (ns, shot) => {...})
// Needs the server (web/tools/serve.cjs) on :8093, Chrome, and puppeteer-core (installed, or PUPPETEER_DIR=<its folder>).
const fs = require('fs'), path = require('path');
const puppeteer = require(process.env.PUPPETEER_DIR || 'puppeteer-core');   // PUPPETEER_DIR = a puppeteer-core folder if it isn't installed here
(async () => {
  const script = fs.readFileSync(process.argv[2], 'utf8');
  const out = process.argv[3] || path.join(__dirname, '..', '..', 'Saved', 'web-shots');
  fs.mkdirSync(out, { recursive: true });
  const b = await puppeteer.launch({ executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe', headless: true,
    args: ['--enable-gpu', '--ignore-gpu-blocklist', '--use-angle=d3d11', '--autoplay-policy=no-user-gesture-required', '--mute-audio'],
    defaultViewport: { width: +(process.env.W || 1600), height: +(process.env.H || 900) } });
  const pg = await b.newPage();
  pg.on('pageerror', (e) => console.log('PAGE ERROR', e.message));
  pg.on('console', (m) => { if (['error', 'warning'].includes(m.type()) || process.env.LOG) console.log('console.' + m.type() + ':', m.text()); });
  await pg.goto('http://localhost:8093/' + (process.env.Q || ''), { waitUntil: 'load', timeout: 120000 });
  await pg.waitForFunction('window.ns && window.ns.G && window.ns.G.player && !document.getElementById("start").hidden || !document.getElementById("error").hidden', { timeout: 180000 });
  const err = await pg.evaluate(() => document.getElementById('error').hidden ? null : document.getElementById('error').textContent);
  if (err) { console.log(err); await b.close(); process.exit(1); }
  await pg.exposeFunction('__shot', async (name) => { await pg.screenshot({ path: path.join(out, name + '.png') }); return name; });
  const t0 = Date.now();
  const res = await pg.evaluate(`(async () => { const ns = window.ns; const shot = (n) => { ns.G.render(); return window.__shot(n); }; ${script} })()`);
  if (res !== undefined) console.log(JSON.stringify(res, null, 1));
  console.log('done in', ((Date.now() - t0) / 1000).toFixed(1), 's');
  await b.close();
})().catch((e) => { console.error(e); process.exit(1); });
