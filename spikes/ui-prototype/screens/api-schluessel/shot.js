// Screenshots, layout measurements and a keyboard walk-through for the "API keys" prototype screen.
//
// Usage:  node shot.js
//   Writes shots/<width>-<light|dark>.png (6 files): key list with the "create key" form opened
//   by keyboard and a name typed in. Prints one line per image, the flow checks and a summary.
//
// Optional, for reviewing other states without touching shots/:
//   node shot.js dialog  /some/other/dir   one-time key display
//   node shot.js widerruf /some/other/dir  revoke confirmation
//
// Uses the preinstalled Playwright only. Nothing is installed or downloaded.
'use strict';

const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');

const STATE = ['dialog', 'widerruf'].includes(process.argv[2]) ? process.argv[2] : 'formular';
const OUT_DIR = process.argv[3] ? path.resolve(process.argv[3]) : path.join(__dirname, 'shots');
const PAGE_URL = 'file://' + path.join(__dirname, 'index.html');
const VIEWPORTS = [
  { width: 1280, height: 800 },
  { width: 768, height: 1024 },
  { width: 390, height: 844 },
];
const SCHEMES = ['light', 'dark'];
const MAX_BYTES = 400 * 1024;
const SECRET_START = ['BEISPIEL', 'NICHT', 'GUELTIG'].join('-') + '-';

// Runs in the page: overflow, smallest control, lowest text contrast (inside the open dialog if any).
function measure() {
  function parse(color) {
    const m = color.match(/rgba?\(([^)]+)\)/);
    if (!m) { return null; }
    const p = m[1].split(/[,\s/]+/).filter(Boolean).map(Number);
    return { r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1 };
  }
  function luminance(c) {
    const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
    return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b);
  }
  function background(el) {
    for (let node = el; node; node = node.parentElement) {
      const c = parse(getComputedStyle(node).backgroundColor);
      if (c && c.a === 1) { return c; }
    }
    return parse(getComputedStyle(document.body).backgroundColor);
  }
  function visible(el) {
    const r = el.getBoundingClientRect();
    return r.width > 1 && r.height > 1 && getComputedStyle(el).visibility !== 'hidden';
  }
  const dialog = Array.from(document.querySelectorAll('.schleier')).find((d) => !d.hidden);
  const scope = dialog || document.body;

  let minContrast = { ratio: 99, text: '' };
  const walker = document.createTreeWalker(scope, NodeFilter.SHOW_TEXT);
  while (walker.nextNode()) {
    const text = walker.currentNode.textContent.trim();
    const el = walker.currentNode.parentElement;
    if (!text || !el || el.closest('script, style, [hidden], .nur-vorlesen, .sprung') || !visible(el)) { continue; }
    const ratioOf = (fg, bg) => { const a = luminance(fg); const b = luminance(bg); return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05); };
    const ratio = ratioOf(parse(getComputedStyle(el).color), background(el));
    if (ratio < minContrast.ratio) { minContrast = { ratio: Math.round(ratio * 100) / 100, text: text.slice(0, 40) }; }
  }

  let minControl = { height: 9999, name: '' };
  scope.querySelectorAll('button, select, input[type="text"], label.wahl, label.bestaetigung, a[href]').forEach((el) => {
    if (el.closest('[hidden], .sprung, .fehlerliste') || !visible(el)) { return; }
    const h = Math.round(el.getBoundingClientRect().height * 10) / 10;
    if (h < minControl.height) { minControl = { height: h, name: (el.textContent || el.id).trim().slice(0, 30) }; }
  });

  const root = document.documentElement;
  const active = document.activeElement;
  const ring = getComputedStyle(active.closest('label.wahl, label.bestaetigung') || active);
  return {
    overflowX: root.scrollWidth > root.clientWidth,
    scrollWidth: root.scrollWidth,
    minContrast,
    minControl,
    focusId: active.id || active.textContent.trim().slice(0, 20),
    focusRing: ring.outlineStyle + ' ' + ring.outlineWidth,
    fontFamily: getComputedStyle(document.body).fontFamily.split(',')[0].trim(),
    rows: document.querySelectorAll('#schluessel tr').length,
    statuses: Array.from(document.querySelectorAll('#schluessel .status')).map((s) => s.textContent.trim()),
  };
}

async function tabTo(page, test, max = 60) {
  for (let i = 0; i < max; i += 1) {
    await page.keyboard.press('Tab');
    if (await page.evaluate(test)) { return true; }
  }
  return false;
}

async function openForm(page) {
  await tabTo(page, () => document.activeElement.id === 'neu-knopf');
  await page.keyboard.press('Enter');
  await page.keyboard.type('Webshop Anbindung');
}

// Keyboard-only walk-through of create, one-time display, revoke and rotate. Returns [name, ok] pairs.
async function flowChecks(page) {
  const checks = [];
  const inDialog = () => page.evaluate(() => { const d = Array.from(document.querySelectorAll('.schleier')).find((x) => !x.hidden); return !!d && d.contains(document.activeElement); });
  const activeId = () => page.evaluate(() => document.activeElement.id);
  const add = (name, ok) => checks.push([name, !!ok]);

  await page.goto(PAGE_URL);
  add('four or more synthetic keys listed', (await page.evaluate(() => document.querySelectorAll('#schluessel tr').length)) >= 4);
  add('statuses as text (Aktiv, Läuft bald ab, Widerrufen)', await page.evaluate(() => ['Aktiv', 'Läuft bald ab', 'Widerrufen'].every((t) => Array.from(document.querySelectorAll('#schluessel .status')).some((s) => s.textContent.trim() === t))));
  add('rotate and revoke on every non-revoked row', await page.evaluate(() => Array.from(document.querySelectorAll('#schluessel tr:not(.widerrufen)')).every((r) => r.querySelector('[data-aktion="rotieren"]') && r.querySelector('[data-aktion="widerrufen"]'))));
  add('no full example secret in the file', !fs.readFileSync(path.join(__dirname, 'index.html'), 'utf8').includes(SECRET_START));

  // Empty submit shows the error summary
  await tabTo(page, () => document.activeElement.id === 'neu-knopf');
  await page.keyboard.press('Enter');
  add('form opens, focus in name field', (await activeId()) === 'name');
  await page.keyboard.press('Enter');
  add('empty name -> error summary focused', (await activeId()) === 'fehlerliste' && await page.evaluate(() => document.getElementById('name').getAttribute('aria-invalid') === 'true'));

  await page.focus('#name');
  await page.keyboard.type('Webshop Anbindung');
  await page.keyboard.press('Enter');
  add('one-time dialog open, focus inside', await inDialog());
  const secret = await page.textContent('#geheim-wert');
  add('example secret obviously fake', secret.startsWith(SECRET_START) && !/^(sk|pk|rk|gh|xox|AKIA|AIza)/i.test(secret));
  let trapped = true;
  for (let i = 0; i < 14; i += 1) { await page.keyboard.press(i % 3 === 2 ? 'Shift+Tab' : 'Tab'); trapped = trapped && await inDialog(); }
  add('Tab / Shift+Tab stay in dialog', trapped);
  await page.keyboard.press('Escape');
  add('Escape does not close, asks back', (await page.isVisible('#dlg-geheim')) && (await page.isVisible('#gesichert-fehler')) && (await activeId()) === 'gesichert');
  await page.focus('#schliessen-knopf');
  await page.keyboard.press('Enter');
  add('close without confirmation refused', await page.isVisible('#dlg-geheim'));
  await page.focus('#kopieren-knopf');
  await page.keyboard.press('Enter');
  await page.waitForFunction(() => document.getElementById('kopieren-status').textContent.length > 0);
  add('copy gives feedback', true);
  await page.focus('#gesichert');
  await page.keyboard.press('Space');
  await page.focus('#schliessen-knopf');
  await page.keyboard.press('Enter');
  add('closes after confirmation, focus back on trigger', !(await page.isVisible('#dlg-geheim')) && (await activeId()) === 'neu-knopf');
  add('new key row added', (await page.evaluate(() => document.querySelectorAll('#schluessel tr').length)) === 5);
  add('secret gone from DOM after close', !(await page.evaluate((s) => document.body.textContent.includes(s), secret)));

  // Revoke: cancel returns focus, confirm revokes
  const revoke = '#schluessel tr[data-id="BSP-K7M2"] [data-aktion="widerrufen"]';
  await page.focus(revoke);
  await page.keyboard.press('Enter');
  add('revoke asks for confirmation, focus on cancel', (await page.isVisible('#dlg-widerruf')) && await page.evaluate(() => document.activeElement.textContent.trim() === 'Abbrechen'));
  await page.keyboard.press('Escape');
  add('cancel returns focus to revoke button', !(await page.isVisible('#dlg-widerruf')) && await page.evaluate((sel) => document.activeElement === document.querySelector(sel), revoke));
  await page.keyboard.press('Enter');
  await page.keyboard.press('Tab');
  await page.keyboard.press('Enter');
  add('revoked after confirmation', await page.evaluate(() => document.querySelector('#schluessel tr[data-id="BSP-K7M2"]').classList.contains('widerrufen')));

  // Rotate: new key shown once, old key annotated, focus back on rotate button
  const rotate = '#schluessel tr[data-id="BSP-R4T8"] [data-aktion="rotieren"]';
  await page.focus(rotate);
  await page.keyboard.press('Enter');
  await page.keyboard.press('Tab');
  await page.keyboard.press('Enter');
  add('rotation shows one-time dialog', await page.isVisible('#dlg-geheim') && await inDialog());
  await page.focus('#gesichert');
  await page.keyboard.press('Space');
  await page.focus('#schliessen-knopf');
  await page.keyboard.press('Enter');
  add('rotation: focus back on rotate button, old key annotated', await page.evaluate((sel) => document.activeElement === document.querySelector(sel)
    && /Ersetzt durch/.test(document.querySelector('#schluessel tr[data-id="BSP-R4T8"]').textContent), rotate));
  return checks;
}

(async () => {
  fs.mkdirSync(OUT_DIR, { recursive: true });
  const browser = await chromium.launch();
  let failed = false;

  for (const viewport of VIEWPORTS) {
    for (const scheme of SCHEMES) {
      const context = await browser.newContext({ viewport, deviceScaleFactor: 1, colorScheme: scheme });
      const page = await context.newPage();
      const requests = [];
      page.on('request', (request) => requests.push(request.url()));
      await page.goto(PAGE_URL);

      if (STATE === 'formular') {
        await openForm(page);
      } else if (STATE === 'dialog') {
        await openForm(page);
        await page.keyboard.press('Enter');
      } else {
        await page.focus('#schluessel tr[data-id="BSP-R4T8"] [data-aktion="widerrufen"]');
        await page.keyboard.press('Enter');
        await page.keyboard.press('Tab');
      }

      const file = path.join(OUT_DIR, viewport.width + '-' + scheme + '.png');
      // Dialog states: viewport only, the dialog scrolls inside itself.
      await page.screenshot({ path: file, fullPage: STATE === 'formular' });
      const m = await page.evaluate(measure);
      const bytes = fs.statSync(file).size;
      const external = requests.filter((url) => !url.startsWith('file://'));
      const ok = bytes < MAX_BYTES && !m.overflowX && m.minContrast.ratio >= 4.5 && m.minControl.height >= 48
        && m.focusRing === 'solid 3px' && external.length === 0;
      failed = failed || !ok;
      console.log([
        ok ? 'OK  ' : 'FAIL',
        path.basename(file).padEnd(15),
        (Math.round(bytes / 102.4) / 10 + ' KB').padStart(9),
        'overflowX=' + m.overflowX + ' (scrollWidth ' + m.scrollWidth + ')',
        'minContrast=' + m.minContrast.ratio + ' "' + m.minContrast.text + '"',
        'minControl=' + m.minControl.height + 'px "' + m.minControl.name + '"',
        'focus=' + m.focusId + ' [' + m.focusRing + ']',
        'font=' + m.fontFamily,
        'external=' + external.length,
        'rows=' + m.rows,
      ].join(' | '));
      await context.close();
    }
  }

  const context = await browser.newContext({ viewport: VIEWPORTS[0], deviceScaleFactor: 1 });
  const checks = await flowChecks(await context.newPage());
  checks.forEach(([name, ok]) => { failed = failed || !ok; console.log((ok ? 'OK  ' : 'FAIL') + ' flow: ' + name); });
  await context.close();

  await browser.close();
  console.log(failed ? 'RESULT: FAIL' : 'RESULT: OK (' + VIEWPORTS.length * SCHEMES.length + ' images, state ' + STATE + ', ' + checks.length + ' flow checks, ' + OUT_DIR + ')');
  process.exit(failed ? 1 : 0);
})().catch((error) => {
  console.error(error);
  process.exit(1);
});
