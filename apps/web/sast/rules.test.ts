import { describe, expect, it } from "vitest";
import { scanSource, type FindingRule } from "./rules";

function rules(code: string, file = "src/example.tsx"): FindingRule[] {
  return scanSource(file, code).findings.map((finding) => finding.rule);
}

describe("browser-storage (INV-17)", () => {
  it.each([
    "localStorage.setItem('draft', text);",
    "window.sessionStorage.getItem('draft');",
    "const request = indexedDB.open('chat');",
    "navigator.serviceWorker.register('/sw.js');",
    "window.caches.open('v1');",
    "caches.match(request);",
    "window['localStorage'].clear();",
    "const { localStorage } = window;",
    "save(win.localStorage);",
  ])("reports %s", (code) => {
    expect(rules(code)).toEqual(["browser-storage"]);
  });

  it.each([
    "interface Host { readonly localStorage: Storage }",
    "const caches = new Map<string, string>(); caches.get('x');",
    "const label = 'localStorage';",
    "// localStorage is not used here\nconst draft = '';",
    "const memory = { draft: '' };",
  ])("ignores %s", (code) => {
    expect(rules(code)).toEqual([]);
  });
});

describe("html-injection (INV-18)", () => {
  it.each([
    "const view = <div dangerouslySetInnerHTML={{ __html: text }} />;",
    "const view = <iframe srcDoc={text} />;",
    "createElement('div', { dangerouslySetInnerHTML: { __html: text } });",
    "element.innerHTML = text;",
    "element.outerHTML += text;",
    "frame.srcdoc = text;",
    "element.insertAdjacentHTML('beforeend', text);",
    "range.createContextualFragment(text);",
    "document.write(text);",
  ])("reports %s", (code) => {
    expect(rules(code)).toEqual(["html-injection"]);
  });

  it.each([
    "const view = <p>{text}</p>;",
    "const html = element.innerHTML;",
    "element.textContent = text;",
    "stream.write(text);",
  ])("ignores %s", (code) => {
    expect(rules(code)).toEqual([]);
  });
});

describe("code-execution", () => {
  it.each([
    "eval(code);",
    "window.eval(code);",
    "const run = new Function('a', code);",
    "setTimeout('tick()', 10);",
    "window.setInterval(`tick(${count})`, 10);",
  ])("reports %s", (code) => {
    expect(rules(code)).toEqual(["code-execution"]);
  });

  it.each([
    "setTimeout(() => tick(), 10);",
    "parser.eval(expression);",
    "const twice = (value: number) => value * 2;",
  ])("ignores %s", (code) => {
    expect(rules(code)).toEqual([]);
  });
});

describe("javascript-url (INV-18)", () => {
  it.each([
    'const link = <a href="javascript:void(0)">Weiter</a>;',
    "anchor.href = ` JavaScript:${code}`;",
  ])("reports %s", (code) => {
    expect(rules(code)).toEqual(["javascript-url"]);
  });

  it.each([
    'const link = <a href="/hilfe">Hilfe</a>;',
    "const hint = 'JavaScript ist deaktiviert';",
  ])("ignores %s", (code) => {
    expect(rules(code)).toEqual([]);
  });
});

describe("allow comments", () => {
  const reason = "stores only the look name, never content";

  it("allow a finding with a reason on the line above", () => {
    const result = scanSource(
      "src/look.ts",
      `// sast-allow browser-storage: ${reason}\nconst storage = window.localStorage;\n`,
    );
    expect(result.findings).toEqual([]);
    expect(result.allowed.map((item) => [item.finding.line, item.reason])).toEqual([[2, reason]]);
  });

  it("allow a finding with a trailing comment on the same line", () => {
    const code = `const storage = window.localStorage; // sast-allow browser-storage: ${reason}\n`;
    expect(scanSource("src/look.ts", code).findings).toEqual([]);
  });

  it("do not cover another rule and are reported as unused", () => {
    const code = `// sast-allow html-injection: ${reason}\nconst storage = window.localStorage;\n`;
    expect(rules(code, "src/look.ts")).toEqual(["allow-comment", "browser-storage"]);
  });

  it("do not reach beyond the next line", () => {
    const code = `// sast-allow browser-storage: ${reason}\n\nconst storage = window.localStorage;\n`;
    expect(rules(code, "src/look.ts")).toEqual(["allow-comment", "browser-storage"]);
  });

  it("after code cover only their own line", () => {
    const code = `load(); // sast-allow browser-storage: ${reason}\nconst storage = window.localStorage;\n`;
    expect(rules(code, "src/look.ts")).toEqual(["allow-comment", "browser-storage"]);
  });

  it.each([
    "// sast-allow browser-storage: short\nwindow.localStorage;",
    "// sast-allow storage: stores only the look name, never content\nwindow.localStorage;",
    "// sast-allow browser-storage\nwindow.localStorage;",
  ])("need a known rule and a reason: %s", (code) => {
    expect(rules(code, "src/look.ts")).toEqual(["allow-comment", "browser-storage"]);
  });

  it("without a finding are reported", () => {
    expect(rules(`// sast-allow browser-storage: ${reason}\nconst a = 1;\n`)).toEqual([
      "allow-comment",
    ]);
  });
});

it("reports position and rule text", () => {
  const [finding] = scanSource("src/x.ts", "const a = 1;\n  eval(code);\n").findings;
  expect(finding).toMatchObject({ file: "src/x.ts", line: 2, column: 3, rule: "code-execution" });
  expect(finding?.message).toContain("no code from strings");
});
