// Screenshot and layout check for the audit view prototype (S-50).
//
// Usage:  node shot.js
//   Writes shots/<width>-<light|dark>.png (6 files, default filter "last 7 days" = 10 of 12 rows,
//   focus on the decision filter)
//   and prints one result line per image plus a summary.
//
// Optional, for reviewing the empty state without touching shots/:
//   node shot.js empty /some/other/dir
//
// Uses the preinstalled Playwright only. Nothing is installed or downloaded.
'use strict';

const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');

const VARIANT = process.argv[2] === 'empty' ? 'empty' : 'default';
const OUT_DIR = process.argv[3] ? path.resolve(process.argv[3]) : path.join(__dirname, 'shots');
const PAGE_URL = 'file://' + path.join(__dirname, 'index.html');
const VIEWPORTS = [
  { width: 1280, height: 800 },
  { width: 768, height: 1024 },
  { width: 390, height: 844 },
];
const SCHEMES = ['light', 'dark'];
// Strict limit: 400 KB = 400 000 bytes (stays below the limit whether KB means 1000 or 1024 bytes).
const MAX_BYTES = 400 * 1000;
const FOCUS_TARGET = 'f-entscheidung';
const DECISIONS = ['erlaubt', 'pseudonymisiert', 'redigiert', 'blockiert', 'Fehler'];

// Runs in the page: layout, control size, contrast and content measurements.
function measure(decisions) {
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
    return r.width > 1 && r.height > 1 && getComputedStyle(el).visibility !== 'hidden' && !el.closest('[hidden]');
  }

  let minContrast = { ratio: 99, text: '' };
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (walker.nextNode()) {
    const text = walker.currentNode.textContent.trim();
    const el = walker.currentNode.parentElement;
    if (!text || !el || el.closest('script, style, option, .nur-vorlesen, .sprung, thead') || !visible(el)) { continue; }
    const fg = parse(getComputedStyle(el).color);
    const l1 = luminance(fg);
    const l2 = luminance(background(el));
    const ratio = (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
    if (ratio < minContrast.ratio) { minContrast = { ratio: Math.round(ratio * 100) / 100, text: text.slice(0, 40) }; }
  }
  // Column headers are visually hidden below 960px; measure them only where they are shown.
  if (window.innerWidth >= 960) {
    document.querySelectorAll('thead th').forEach((el) => {
      const l1 = luminance(parse(getComputedStyle(el).color));
      const l2 = luminance(background(el));
      const ratio = (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
      if (ratio < minContrast.ratio) { minContrast = { ratio: Math.round(ratio * 100) / 100, text: el.textContent.trim() }; }
    });
  }

  let minControl = { height: 9999, name: '' };
  document.querySelectorAll('button, select, input, a[href]').forEach((el) => {
    if (el.closest('.sprung') || !visible(el)) { return; }
    const h = Math.round(el.getBoundingClientRect().height * 10) / 10;
    if (h < minControl.height) { minControl = { height: h, name: (el.textContent || el.id).trim().slice(0, 30) }; }
  });

  const labelsOk = Array.from(document.querySelectorAll('select, input')).every((el) => {
    const lab = document.querySelector('label[for="' + el.id + '"]');
    return lab && visible(lab) && lab.textContent.trim().length > 0;
  });

  const rows = Array.from(document.querySelectorAll('#tabelle tbody tr'));
  const bodyText = document.body.innerText;
  const root = document.documentElement;
  const active = document.activeElement;
  const outline = getComputedStyle(active);
  return {
    overflowX: root.scrollWidth > root.clientWidth,
    // The table must stay inside its card (no clipped or overhanging columns).
    tableFits: document.getElementById('tabelle').getBoundingClientRect().right <= document.getElementById('tabelle-fuss').getBoundingClientRect().right + 0.5,
    scrollWidth: root.scrollWidth,
    minContrast,
    minControl,
    labelsOk,
    focusId: active.id,
    focusRing: outline.outlineStyle + ' ' + outline.outlineWidth,
    fontFamily: getComputedStyle(document.body).fontFamily.split(',')[0].trim(),
    rows: rows.length,
    visibleRows: rows.filter(visible).length,
    // Semantics: caption, every column header and every row header carry scope.
    semanticsOk: !!document.querySelector('#tabelle > caption')
      && document.querySelectorAll('#tabelle thead th[scope="col"]').length === 7
      && rows.every((tr) => tr.querySelector('th[scope="row"]') && tr.querySelectorAll('td').length === 6),
    decisionsOk: decisions.every((d) => rows.some((tr) => tr.querySelector('.entscheid').textContent.trim() === d)),
    refOk: rows.every((tr) => /^req_[A-Za-z0-9]{1,40}$/.test(tr.querySelector('.ref').textContent.trim())),
    actorOk: rows.every((tr) => /^act_[0-9a-f]{4}$/.test(tr.querySelector('.akteur').textContent.trim())),
    emptyVisible: visible(document.getElementById('leer')),
    // Content rules: no sharp s, no e-mail addresses, the page states the metadata-only rule.
    sharpS: /\u00df/.test(bodyText),
    email: /[A-Za-z0-9._-]+@[A-Za-z0-9.-]+/.test(bodyText),
    statesNoRaw: /Prompt-Hashes/.test(bodyText) && /Treffertexte/.test(bodyText),
    exportOk: /Exportieren \(CSV\)/.test(bodyText) && /90 Tagen/.test(bodyText) && /Berechtigung/.test(bodyText),
  };
}

// Drives the filters like a user and checks that every filter narrows the rows as expected.
async function filterChecks(page) {
  const results = [];
  async function run(range, decision, route, expected) {
    await page.selectOption('#f-zeitraum', range);
    await page.selectOption('#f-entscheidung', decision);
    await page.selectOption('#f-route', route);
    await page.click('#anwenden');
    const shown = await page.$$eval('#tabelle tbody tr', (trs) => trs.filter((tr) => !tr.hidden).length);
    const empty = await page.$eval('#leer', (el) => !el.hidden);
    results.push({ name: range + '/' + decision + '/' + route, ok: shown === expected && empty === (expected === 0), shown, expected });
  }
  await run('90', 'alle', 'alle', 12);
  await run('heute', 'alle', 'alle', 6);
  await run('7', 'alle', 'alle', 10);
  await run('30', 'alle', 'alle', 11);
  await run('90', 'blockiert', 'alle', 2);
  await run('90', 'alle', 'approved-summary', 3);
  await run('90', 'fehler', 'local-general', 0);
  await page.click('#leer-zuruecksetzen');
  const afterReset = await page.$$eval('#tabelle tbody tr', (trs) => trs.filter((tr) => !tr.hidden).length);
  results.push({ name: 'reset to default (last 7 days)', ok: afterReset === 10, shown: afterReset, expected: 10 });
  return results;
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

      if (VARIANT === 'empty') {
        await page.selectOption('#f-entscheidung', 'fehler');
        await page.selectOption('#f-route', 'local-general');
        await page.click('#anwenden');
        await page.mouse.click(1, 1);
      }

      // Reach the decision filter by keyboard only, so the image documents the focus ring.
      for (let i = 0; i < 20; i += 1) {
        await page.keyboard.press('Tab');
        if (await page.evaluate((id) => document.activeElement.id === id, FOCUS_TARGET)) { break; }
      }

      const file = path.join(OUT_DIR, viewport.width + '-' + scheme + '.png');
      // Full page first. If the PNG exceeds the size limit (text-heavy card layout at narrow widths),
      // cut the image after the last whole table row that fits; the cut is reported, never hidden.
      await page.screenshot({ path: file, fullPage: true });
      let clipNote = 'full page';
      if (fs.statSync(file).size >= MAX_BYTES) {
        const rowBottoms = await page.$$eval('#tabelle tbody tr', (trs) => trs.filter((tr) => !tr.hidden)
          .map((tr) => Math.ceil(tr.getBoundingClientRect().bottom + window.scrollY)));
        const pageHeight = await page.evaluate(() => document.documentElement.scrollHeight);
        for (let k = rowBottoms.length - 2; k >= 0; k -= 1) {
          const height = rowBottoms[k] + 24;
          await page.screenshot({ path: file, fullPage: true, clip: { x: 0, y: 0, width: viewport.width, height } });
          clipNote = 'cut after row ' + (k + 1) + ' of ' + rowBottoms.length + ' (' + height + ' of ' + pageHeight + ' px)';
          if (fs.statSync(file).size < MAX_BYTES) { break; }
        }
      }
      const m = await page.evaluate(measure, DECISIONS);
      const filters = VARIANT === 'default' ? await filterChecks(page) : [];
      const filtersOk = filters.every((f) => f.ok);
      const bytes = fs.statSync(file).size;
      const external = requests.filter((url) => !url.startsWith('file://'));
      const expectedRows = VARIANT === 'empty' ? 0 : 10; // default filter: last 7 days
      const ok = bytes < MAX_BYTES && !m.overflowX && m.tableFits && m.minContrast.ratio >= 4.5 && m.minControl.height >= 48
        && m.labelsOk && m.focusId === FOCUS_TARGET && m.focusRing === 'solid 3px' && external.length === 0
        && m.rows >= 10 && m.visibleRows === expectedRows && m.emptyVisible === (VARIANT === 'empty')
        && m.semanticsOk && m.decisionsOk && m.refOk && m.actorOk
        && !m.sharpS && !m.email && m.statesNoRaw && m.exportOk && filtersOk;
      failed = failed || !ok;
      console.log([
        ok ? 'OK  ' : 'FAIL',
        path.basename(file).padEnd(15),
        (Math.round(bytes / 100) / 10 + ' KB').padStart(9),
        clipNote,
        'overflowX=' + m.overflowX + ' (scrollWidth ' + m.scrollWidth + ')',
        'tableFits=' + m.tableFits,
        'minContrast=' + m.minContrast.ratio + ' "' + m.minContrast.text + '"',
        'minControl=' + m.minControl.height + 'px "' + m.minControl.name + '"',
        'labels=' + m.labelsOk,
        'focus=' + m.focusId + ' [' + m.focusRing + ']',
        'font=' + m.fontFamily,
        'external=' + external.length,
        'rows=' + m.visibleRows + '/' + m.rows,
        'semantics=' + m.semanticsOk,
        'decisions=' + m.decisionsOk,
        'refOk=' + m.refOk,
        'actorOk=' + m.actorOk,
        'empty=' + m.emptyVisible,
        'sharpS=' + m.sharpS,
        'email=' + m.email,
        'noRawNote=' + m.statesNoRaw,
        'export=' + m.exportOk,
        'filters=' + (VARIANT === 'default' ? filters.filter((f) => f.ok).length + '/' + filters.length : 'n/a'),
      ].join(' | '));
      filters.filter((f) => !f.ok).forEach((f) => console.log('     filter FAIL ' + f.name + ': shown ' + f.shown + ', expected ' + f.expected));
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
