// Screenshot and layout check for the "request blocked" prototype screen.
//
// Usage:  node shot.js
//   Writes shots/<width>-<light|dark>.png (6 files, default variant POLICY_BLOCKED)
//   and prints one result line per image plus a summary.
//
// Optional, for reviewing the second variant without touching shots/:
//   node shot.js unavailable /some/other/dir
//
// Uses the preinstalled Playwright only. Nothing is installed or downloaded.
'use strict';

const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');

const VARIANT = process.argv[2] === 'unavailable' ? 'unavailable' : 'policy';
const OUT_DIR = process.argv[3] ? path.resolve(process.argv[3]) : path.join(__dirname, 'shots');
const PAGE_URL = 'file://' + path.join(__dirname, 'index.html') + (VARIANT === 'unavailable' ? '#unavailable' : '');
const VIEWPORTS = [
  { width: 1280, height: 800 },
  { width: 768, height: 1024 },
  { width: 390, height: 844 },
];
const SCHEMES = ['light', 'dark'];
const MAX_BYTES = 400 * 1024;
const FOCUS_TARGET = 'bearbeiten-' + VARIANT;

// Runs in the page: layout, control size and text contrast measurements.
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
    return { r: 255, g: 255, b: 255, a: 1 };
  }
  function visible(el) {
    const r = el.getBoundingClientRect();
    return r.width > 1 && r.height > 1 && getComputedStyle(el).visibility !== 'hidden';
  }

  let minContrast = { ratio: 99, text: '' };
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (walker.nextNode()) {
    const text = walker.currentNode.textContent.trim();
    const el = walker.currentNode.parentElement;
    if (!text || !el || el.closest('script, style, [hidden], .nur-vorlesen, .sprung') || !visible(el)) { continue; }
    const fg = parse(getComputedStyle(el).color);
    const l1 = luminance(fg);
    const l2 = luminance(background(el));
    const ratio = (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
    if (ratio < minContrast.ratio) { minContrast = { ratio: Math.round(ratio * 100) / 100, text: text.slice(0, 40) }; }
  }

  let minControl = { height: 9999, name: '' };
  document.querySelectorAll('button, select, textarea, label.wahl, a[href]').forEach((el) => {
    if (el.closest('[hidden], .sprung') || !visible(el)) { return; }
    const h = Math.round(el.getBoundingClientRect().height * 10) / 10;
    if (h < minControl.height) { minControl = { height: h, name: (el.textContent || el.id).trim().slice(0, 30) }; }
  });

  const root = document.documentElement;
  const active = document.activeElement;
  const outline = getComputedStyle(active);
  return {
    overflowX: root.scrollWidth > root.clientWidth,
    scrollWidth: root.scrollWidth,
    minContrast,
    minControl,
    focusId: active.id,
    focusRing: outline.outlineStyle + ' ' + outline.outlineWidth,
    fontFamily: getComputedStyle(document.body).fontFamily.split(',')[0].trim(),
    fieldLength: document.getElementById('nachricht').value.length,
    alert: Array.from(document.querySelectorAll('[role="alert"]')).filter((el) => !el.closest('[hidden]')).length,
    // No bypass control may exist, and the request id must match ^req_[A-Za-z0-9]{1,40}$ (docs/design/api/fehlerkatalog.md).
    bypass: Array.from(document.querySelectorAll('button, a, input')).filter((el) => /trotzdem|ausnahme|umgehen/i.test(el.textContent + ' ' + (el.value || ''))).length,
    refOk: Array.from(document.querySelectorAll('[id^="ref-"]')).every((el) => /^req_[A-Za-z0-9]{1,40}$/.test(el.textContent.trim())),
  };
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

      // Reach the primary action by keyboard only, so the image documents the focus ring.
      for (let i = 0; i < 20; i += 1) {
        await page.keyboard.press('Tab');
        if (await page.evaluate((id) => document.activeElement.id === id, FOCUS_TARGET)) { break; }
      }

      const file = path.join(OUT_DIR, viewport.width + '-' + scheme + '.png');
      await page.screenshot({ path: file, fullPage: true });
      const m = await page.evaluate(measure);
      const bytes = fs.statSync(file).size;
      const external = requests.filter((url) => !url.startsWith('file://'));
      const ok = bytes < MAX_BYTES && !m.overflowX && m.minContrast.ratio >= 4.5 && m.minControl.height >= 48
        && m.focusId === FOCUS_TARGET && m.focusRing === 'solid 3px' && external.length === 0
        && m.fieldLength > 0 && m.alert === 1 && m.bypass === 0 && m.refOk;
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
        'fieldChars=' + m.fieldLength,
        'alerts=' + m.alert,
        'bypass=' + m.bypass,
        'refOk=' + m.refOk,
      ].join(' | '));
      await context.close();
    }
  }

  await browser.close();
  console.log(failed ? 'RESULT: FAIL' : 'RESULT: OK (' + VIEWPORTS.length * SCHEMES.length + ' images, variant ' + VARIANT + ', ' + OUT_DIR + ')');
  process.exit(failed ? 1 : 0);
})().catch((error) => {
  console.error(error);
  process.exit(1);
});
