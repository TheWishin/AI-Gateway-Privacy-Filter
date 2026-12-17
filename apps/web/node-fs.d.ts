/**
 * The one Node.js API that vite.config.ts uses, so `tsc` can check the config without
 * @types/node (not a dependency of apps/web; tests/e2e/support/node-env.d.ts does the same for
 * the browser tests). Never imported by the console itself: src/ runs in the browser.
 */
declare module "node:fs" {
  export function readFileSync(path: URL, encoding: "utf8"): string;
}
