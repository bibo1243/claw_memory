// Playwright smoke-test harness for personal apps that call an external JSON API.
// Usage: copy into /tmp/pw-test/, edit MOCKS + BASE + assertions, then `node this.mjs`.
// Requires: mkdir -p /tmp/pw-test && cd /tmp/pw-test && npm i playwright && npx playwright install chromium
import { chromium } from 'playwright';
import fs from 'fs';

const BASE = 'http://localhost:8924/<app-dir>/';   // python3 -m http.server 8924 in ams-source/public
const errors = [];

// ---- EDIT: mock responses keyed by URL substring --------------------------
const MOCKS = {
  '/note/list?limit=1': { success: true, data: { notes: [], has_more: false, cursor: '', total: 0 } }, // conn test
  '/note/list':        { success: true, data: { notes: [
      // EDIT: realistic note objects (note_id, title, note_type, created_at 'YYYY-MM-DD HH:mm:ss', content, tags:[{id,name}])
    ], has_more: false, cursor: '', total: 1 } },
  '/note/detail':      { success: true, data: { note: /* EDIT full note incl. audio.original */ {} } },
};

const browser = await chromium.launch();
const ctx = await browser.newContext({ locale: 'zh-TW', acceptDownloads: true });
const page = await ctx.newPage();
page.on('pageerror', (e) => errors.push('pageerror: ' + e.message));
page.on('console', (m) => { if (m.type() === 'error') errors.push('console: ' + m.text()); });

await page.route('**/your.api.host/**', async (route) => {           // EDIT host
  const url = new URL(route.request().url());
  for (const [needle, body] of Object.entries(MOCKS)) {
    if (url.pathname.endsWith(needle.split('?')[0]) && (!needle.includes('?') || url.search.includes(needle.split('?')[1]))) {
      return route.fulfill({ contentType: 'application/json', body: JSON.stringify(body) });
    }
  }
  return route.fulfill({ status: 404, body: '{}' });
});

await page.goto(BASE, { waitUntil: 'domcontentloaded' });

// ---- EDIT: drive the app -------------------------------------------------
await page.click('#settingsToggle');
await page.fill('#apiKeyInput', 'TESTKEY');
await page.fill('#clientIdInput', 'cli_test');
await page.click('#saveSettingsBtn');
await page.waitForSelector('.note-card', { timeout: 8000 });          // EDIT selectors

// Download assertion pattern (close overlays first — clicks under a modal time out):
// await page.click('#closeViewerBtn');
// await page.waitForSelector('#viewerOverlay.hidden', { state: 'attached' }); // attached, not visible!
// const [dl] = await Promise.all([page.waitForEvent('download'), page.click('.note-card .note-dl')]);
// await dl.saveAs('/tmp/pw-test/dl.md');
// const md = fs.readFileSync('/tmp/pw-test/dl.md', 'utf8');
// if (!md.includes('期望內容')) throw new Error('MD 內容錯誤');

await page.waitForTimeout(450); // let modal/slide animations finish BEFORE screenshots
await page.screenshot({ path: '/tmp/pw-test/app.png', fullPage: true });

if (errors.length) { console.error('PAGE ERRORS:\n' + errors.join('\n')); process.exit(1); }
console.log('SMOKE PASS — zero pageerrors');
await browser.close();
