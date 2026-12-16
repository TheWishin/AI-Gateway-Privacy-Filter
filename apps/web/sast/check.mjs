#!/usr/bin/env node
// Web SAST (SEC-01, stage S4c): project security rules for INV-17 and INV-18 over the
// shipped sources in src/ (tests and test helpers excluded). Rules and allow comments:
// sast/rules.ts. Run from apps/web: npm run sast. Needs Node 22.18 or newer, which runs
// the TypeScript rules module directly (type stripping).
// Exit codes: 0 no findings, 1 findings, 2 no source files found.
import { readdirSync, readFileSync } from "node:fs";
import { join, relative } from "node:path";
import { fileURLToPath } from "node:url";
import { scanSource } from "./rules.ts";

const WEB_ROOT = fileURLToPath(new URL("..", import.meta.url));
const SOURCE_ROOT = join(WEB_ROOT, "src");
const SOURCE_FILE = /\.tsx?$/;
const TEST_FILE = /\.test\.tsx?$/;

function sourceFiles(directory) {
  const files = [];
  for (const entry of readdirSync(directory, { withFileTypes: true })) {
    const path = join(directory, entry.name);
    if (entry.isDirectory()) {
      if (path !== join(SOURCE_ROOT, "test")) {
        files.push(...sourceFiles(path));
      }
    } else if (SOURCE_FILE.test(entry.name) && !TEST_FILE.test(entry.name)) {
      files.push(path);
    }
  }
  return files.sort();
}

const files = sourceFiles(SOURCE_ROOT);
if (files.length === 0) {
  console.log("Web SAST could not run: no source files in src/");
  process.exit(2);
}
const findings = [];
const allowed = [];
for (const path of files) {
  const result = scanSource(relative(WEB_ROOT, path), readFileSync(path, "utf8"));
  findings.push(...result.findings);
  allowed.push(...result.allowed);
}
console.log(
  `Web SAST: ${files.length} files scanned; ${findings.length} finding(s), ` +
    `${allowed.length} allowed with a reason.`,
);
for (const { finding, reason } of allowed) {
  console.log(`  allowed: ${finding.file}:${finding.line} ${finding.rule} (${reason})`);
}
if (findings.length > 0) {
  console.log("Findings:");
  for (const finding of findings) {
    console.log(`  - ${finding.file}:${finding.line}:${finding.column} ${finding.rule}: ${finding.message}`);
  }
  console.log(
    "Fix: render text instead of HTML and keep data in memory. A justified exception " +
      'needs "// sast-allow <rule>: <reason>" (docs/infrastructure/lieferketten-gate.md).',
  );
  process.exit(1);
}
console.log("Web SAST passed.");
