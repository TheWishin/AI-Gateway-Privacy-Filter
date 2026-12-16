/**
 * Project security rules for the web UI (SEC-01, SAST stage S4c).
 *
 * The rules enforce INV-17 (the browser keeps raw text in memory only) and INV-18
 * (output is shown as text, never executed) on the shipped sources in src/. They read
 * the TypeScript syntax tree of one file at a time; no type information is needed, so
 * the check runs offline with the pinned TypeScript compiler and no extra package.
 *
 * A finding can be allowed with a comment on its own line or on the line directly
 * above: `// sast-allow <rule>: <reason>`. The reason must explain the use. An allow
 * comment without a matching finding is reported itself, so stale exceptions do not
 * accumulate.
 */
import ts from "typescript";

export const RULES = {
  "browser-storage":
    "INV-17: no browser storage (localStorage, sessionStorage, IndexedDB, Cache Storage, service worker)",
  "html-injection":
    "INV-18: no HTML from strings (dangerouslySetInnerHTML, innerHTML, outerHTML, srcdoc, insertAdjacentHTML, document.write)",
  "code-execution": "no code from strings (eval, Function, string arguments to setTimeout or setInterval)",
  "javascript-url": "INV-18: no javascript: URLs",
} as const;

export type RuleId = keyof typeof RULES;
export type FindingRule = RuleId | "allow-comment";

export interface Finding {
  readonly file: string;
  /** 1-based line. */
  readonly line: number;
  /** 1-based column. */
  readonly column: number;
  readonly rule: FindingRule;
  readonly message: string;
}

export interface AllowedFinding {
  readonly finding: Finding;
  readonly reason: string;
}

export interface ScanResult {
  readonly findings: readonly Finding[];
  readonly allowed: readonly AllowedFinding[];
}

export const MIN_REASON_LENGTH = 15;

const STORAGE_NAMES = new Set(["localStorage", "sessionStorage", "indexedDB", "serviceWorker"]);
/** `caches` is a common variable name: flagged only on a global object or when undeclared. */
const CACHE_STORAGE = "caches";
const GLOBAL_OBJECTS = new Set(["window", "self", "globalThis"]);
const HTML_PROPERTIES = new Set(["innerHTML", "outerHTML", "srcdoc"]);
const HTML_JSX_PROPS = new Set(["dangerouslySetInnerHTML", "srcDoc"]);
const HTML_METHODS = new Set(["insertAdjacentHTML", "createContextualFragment", "setHTMLUnsafe"]);
const DOCUMENT_WRITES = new Set(["write", "writeln"]);
const TIMERS = new Set(["setTimeout", "setInterval"]);
const JAVASCRIPT_URL = /^\s*javascript:/i;
const ALLOW_COMMENT = /\/\/\s*sast-allow\b(.*)$/;
const ALLOW_BODY = /^\s+([a-z-]+):\s*(.*?)\s*$/;

interface AllowComment {
  readonly line: number;
  readonly ownLine: boolean;
  readonly rule: RuleId;
  readonly reason: string;
  used: boolean;
}

function isRuleId(value: string): value is RuleId {
  return Object.hasOwn(RULES, value);
}

function propertyName(node: ts.Expression): string | undefined {
  if (ts.isPropertyAccessExpression(node)) {
    return node.name.text;
  }
  if (ts.isElementAccessExpression(node) && ts.isStringLiteralLike(node.argumentExpression)) {
    return node.argumentExpression.text;
  }
  return undefined;
}

function objectName(node: ts.Expression): string | undefined {
  if (ts.isPropertyAccessExpression(node) || ts.isElementAccessExpression(node)) {
    const target = node.expression;
    if (ts.isIdentifier(target)) {
      return target.text;
    }
    if (ts.isPropertyAccessExpression(target)) {
      return target.name.text;
    }
  }
  return undefined;
}

function isGlobalObject(node: ts.Expression): boolean {
  return ts.isIdentifier(node) && GLOBAL_OBJECTS.has(node.text);
}

/** Names the file declares itself (variables, parameters, functions, imports). */
function declaredNames(source: ts.SourceFile): Set<string> {
  const names = new Set<string>();
  const visit = (node: ts.Node): void => {
    if (
      (ts.isVariableDeclaration(node) ||
        ts.isParameter(node) ||
        ts.isFunctionDeclaration(node) ||
        ts.isClassDeclaration(node) ||
        ts.isBindingElement(node) ||
        ts.isImportSpecifier(node) ||
        ts.isImportClause(node) ||
        ts.isNamespaceImport(node)) &&
      node.name !== undefined &&
      ts.isIdentifier(node.name)
    ) {
      names.add(node.name.text);
    }
    ts.forEachChild(node, visit);
  };
  visit(source);
  return names;
}

/** True when an identifier is used as a value, not as a declared name or a type. */
function isValueReference(node: ts.Identifier): boolean {
  const parent = node.parent;
  if (ts.isPropertyAccessExpression(parent)) {
    return parent.expression === node;
  }
  if (ts.isShorthandPropertyAssignment(parent)) {
    return true;
  }
  const declaresName =
    (ts.isPropertyAssignment(parent) ||
      ts.isPropertySignature(parent) ||
      ts.isPropertyDeclaration(parent) ||
      ts.isMethodDeclaration(parent) ||
      ts.isMethodSignature(parent) ||
      ts.isGetAccessorDeclaration(parent) ||
      ts.isSetAccessorDeclaration(parent) ||
      ts.isVariableDeclaration(parent) ||
      ts.isParameter(parent) ||
      ts.isBindingElement(parent) ||
      ts.isFunctionDeclaration(parent) ||
      ts.isEnumMember(parent)) &&
    parent.name === node;
  return !(
    declaresName ||
    ts.isTypeReferenceNode(parent) ||
    ts.isQualifiedName(parent) ||
    ts.isImportSpecifier(parent) ||
    ts.isExportSpecifier(parent) ||
    ts.isJsxAttribute(parent)
  );
}

function stringText(node: ts.Node): string | undefined {
  if (ts.isStringLiteral(node) || ts.isNoSubstitutionTemplateLiteral(node)) {
    return node.text;
  }
  if (ts.isTemplateExpression(node)) {
    return node.head.text;
  }
  return undefined;
}

function isStringLike(node: ts.Node | undefined): boolean {
  return node !== undefined && stringText(node) !== undefined;
}

function isAssignment(node: ts.BinaryExpression): boolean {
  const kind = node.operatorToken.kind;
  return kind === ts.SyntaxKind.EqualsToken || kind === ts.SyntaxKind.PlusEqualsToken;
}

function readAllowComments(text: string, file: string, findings: Finding[]): AllowComment[] {
  const comments: AllowComment[] = [];
  text.split(/\r?\n/).forEach((content, index) => {
    const match = ALLOW_COMMENT.exec(content);
    if (match === null) {
      return;
    }
    const line = index + 1;
    const body = ALLOW_BODY.exec(match[1] ?? "");
    const rule = body?.[1] ?? "";
    const reason = body?.[2] ?? "";
    if (!isRuleId(rule) || reason.length < MIN_REASON_LENGTH) {
      findings.push({
        file,
        line,
        column: (match.index ?? 0) + 1,
        rule: "allow-comment",
        message: `malformed allow comment; use "// sast-allow <rule>: <reason>" with a known rule and a reason of at least ${MIN_REASON_LENGTH} characters`,
      });
      return;
    }
    comments.push({ line, ownLine: content.trim().startsWith("//"), rule, reason, used: false });
  });
  return comments;
}

/** Scans one source file; `file` is used for reporting only. */
export function scanSource(file: string, text: string): ScanResult {
  const kind = file.endsWith(".tsx") ? ts.ScriptKind.TSX : ts.ScriptKind.TS;
  const source = ts.createSourceFile(file, text, ts.ScriptTarget.Latest, true, kind);
  const declared = declaredNames(source);
  const raw: { node: ts.Node; rule: RuleId; detail: string }[] = [];
  const report = (node: ts.Node, rule: RuleId, detail: string): void => {
    raw.push({ node, rule, detail });
  };

  const visit = (node: ts.Node): void => {
    if (ts.isIdentifier(node) && isValueReference(node)) {
      const parent = node.parent;
      const isMember = ts.isPropertyAccessExpression(parent) && parent.expression === node;
      const name = node.text;
      if (STORAGE_NAMES.has(name) && !declared.has(name)) {
        report(node, "browser-storage", name);
      } else if (name === CACHE_STORAGE && isMember && !declared.has(name)) {
        report(node, "browser-storage", name);
      }
    }
    if (ts.isBindingElement(node) && ts.isObjectBindingPattern(node.parent)) {
      // const { localStorage } = window;
      const key = node.propertyName ?? node.name;
      if (ts.isIdentifier(key) && STORAGE_NAMES.has(key.text)) {
        report(node, "browser-storage", key.text);
      }
    }
    if (ts.isPropertyAccessExpression(node) || ts.isElementAccessExpression(node)) {
      const name = propertyName(node);
      if (name !== undefined && STORAGE_NAMES.has(name)) {
        report(node, "browser-storage", name);
      } else if (name === CACHE_STORAGE && isGlobalObject(node.expression)) {
        report(node, "browser-storage", name);
      }
    }
    if (ts.isJsxAttribute(node) && ts.isIdentifier(node.name) && HTML_JSX_PROPS.has(node.name.text)) {
      report(node, "html-injection", node.name.text);
    }
    if (
      ts.isPropertyAssignment(node) &&
      ts.isIdentifier(node.name) &&
      HTML_JSX_PROPS.has(node.name.text)
    ) {
      report(node, "html-injection", node.name.text);
    }
    if (ts.isBinaryExpression(node) && isAssignment(node)) {
      const name = propertyName(node.left);
      if (name !== undefined && HTML_PROPERTIES.has(name)) {
        report(node, "html-injection", `${name} assignment`);
      }
    }
    if (ts.isCallExpression(node) || ts.isNewExpression(node)) {
      const callee = node.expression;
      const isMethod = !ts.isIdentifier(callee);
      const name = ts.isIdentifier(callee) ? callee.text : propertyName(callee);
      const owner = objectName(callee);
      // A plain call (eval(...)) or a call on a global object (window.eval(...)).
      const isGlobal = !isMethod || (owner !== undefined && GLOBAL_OBJECTS.has(owner));
      if (name !== undefined && isMethod && HTML_METHODS.has(name)) {
        report(node, "html-injection", `${name}()`);
      }
      if (name !== undefined && DOCUMENT_WRITES.has(name) && owner === "document") {
        report(node, "html-injection", `document.${name}()`);
      }
      if ((name === "eval" || name === "Function") && isGlobal) {
        report(node, "code-execution", `${name}()`);
      }
      if (name !== undefined && TIMERS.has(name) && isGlobal && isStringLike(node.arguments?.[0])) {
        report(node, "code-execution", `${name}() with a string`);
      }
    }
    const literal = stringText(node);
    if (literal !== undefined && JAVASCRIPT_URL.test(literal)) {
      report(node, "javascript-url", "javascript: URL");
    }
    ts.forEachChild(node, visit);
  };
  visit(source);

  const findings: Finding[] = [];
  const allowed: AllowedFinding[] = [];
  const comments = readAllowComments(text, file, findings);
  const seen = new Set<string>();
  for (const { node, rule, detail } of raw) {
    const start = source.getLineAndCharacterOfPosition(node.getStart(source));
    const line = start.line + 1;
    const key = `${line}:${rule}`;
    if (seen.has(key)) {
      continue; // one finding per rule and line, e.g. window.localStorage
    }
    seen.add(key);
    const finding: Finding = {
      file,
      line,
      column: start.character + 1,
      rule,
      message: `${detail}; ${RULES[rule]}`,
    };
    const allow = comments.find(
      (comment) =>
        comment.rule === rule &&
        (comment.line === line || (comment.ownLine && comment.line === line - 1)),
    );
    if (allow === undefined) {
      findings.push(finding);
    } else {
      allow.used = true;
      allowed.push({ finding, reason: allow.reason });
    }
  }
  for (const comment of comments.filter((item) => !item.used)) {
    findings.push({
      file,
      line: comment.line,
      column: 1,
      rule: "allow-comment",
      message: `allow comment for ${comment.rule} matches no finding; remove it`,
    });
  }
  findings.sort((a, b) => a.line - b.line || a.column - b.column);
  return { findings, allowed };
}
