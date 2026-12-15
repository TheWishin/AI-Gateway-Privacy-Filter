/**
 * Minimal Node.js typings for the e2e helpers and apps/web/playwright.config.ts, so `tsc` can
 * check them without @types/node (not a dependency of apps/web). Remove once it is installed.
 */
declare const process: { env: Record<string, string | undefined> };

declare module "node:child_process" {
  export function spawnSync(
    command: string,
    args: readonly string[],
    options: { cwd?: string; encoding: "utf8"; timeout?: number },
  ): { status: number | null; stdout: string | null; stderr: string | null; error?: Error };
}

declare module "node:crypto" {
  export function randomBytes(size: number): { toString(encoding: "base64url" | "hex"): string };
}

declare module "node:fs" {
  export function mkdtempSync(prefix: string): string;
  export function rmSync(path: string, options?: { recursive?: boolean; force?: boolean }): void;
}

declare module "node:os" {
  export function tmpdir(): string;
}

declare module "node:path" {
  export function basename(path: string): string;
  export function dirname(path: string): string;
  export function join(...paths: string[]): string;
  export function resolve(...paths: string[]): string;
}

declare module "node:url" {
  export function fileURLToPath(url: URL | string): string;
}
