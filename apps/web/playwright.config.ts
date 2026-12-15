/**
 * Browser end-to-end tests (D1-13) against the real stack: gateway process with SQLite store,
 * heuristic detector, real privacy pipeline and the demo provider (no network egress).
 *
 * Run from apps/web after `npm run build`: `npm run e2e`. The gateway is started from the
 * repository root with `uv run --locked gateway-demo`. Admin password, key pepper and the
 * database directory are generated per run and never written to the repository.
 */
import { randomBytes } from "node:crypto";
import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { defineConfig, devices } from "@playwright/test";

const repoRoot = fileURLToPath(new URL("../..", import.meta.url));

/**
 * The config is evaluated in the runner and again in every worker. Values are created once in
 * the runner and reach the workers through the inherited environment.
 */
function once(name: string, create: () => string): string {
  const existing = process.env[name];
  if (existing !== undefined && existing !== "") {
    return existing;
  }
  const value = create();
  process.env[name] = value;
  return value;
}

const port = Number.parseInt(once("GW_E2E_PORT", () => "8093"), 10);
const adminPassword = once("GW_E2E_ADMIN_PASSWORD", () => randomBytes(18).toString("base64url"));
const keyPepper = once("GW_E2E_KEY_PEPPER", () => randomBytes(36).toString("base64url"));
const dataDir = once("GW_E2E_DATA_DIR", () => mkdtempSync(join(tmpdir(), "gw-e2e-")));
const baseURL = `http://127.0.0.1:${port}`;
/** Set to a directory to save screenshots of the main flow (1366x900, scale factor 2). */
const screenshots = (process.env.GW_E2E_SCREENSHOT_DIR ?? "") !== "";
/** Provider keys from the shell of the developer never reach the test gateway. */
const blankedProviderKeys = Object.fromEntries(
  Object.keys(process.env)
    .filter((name) => /^GATEWAY_[A-Z0-9]+_API_KEY$/.test(name))
    .map((name) => [name, ""]),
);

export default defineConfig({
  testDir: "../../tests/e2e",
  // One gateway, one database, one demo administrator: the flows share state, so run in order.
  fullyParallel: false,
  workers: 1,
  retries: 0,
  forbidOnly: process.env.CI !== undefined,
  timeout: 60_000,
  expect: { timeout: 10_000 },
  reporter: process.env.CI !== undefined ? [["list"], ["github"]] : [["list"]],
  globalTeardown: "../../tests/e2e/support/teardown.ts",
  use: {
    baseURL,
    trace: "off",
    video: "off",
    screenshot: "off",
    locale: "de-CH",
    timezoneId: "Europe/Zurich",
  },
  projects: [
    {
      name: "chromium",
      use: {
        ...devices["Desktop Chrome"],
        viewport: { width: 1366, height: 900 },
        deviceScaleFactor: screenshots ? 2 : 1,
      },
    },
  ],
  webServer: {
    command: "uv run --locked gateway-demo",
    cwd: repoRoot,
    url: `${baseURL}/health/live`,
    reuseExistingServer: false,
    timeout: 180_000,
    gracefulShutdown: { signal: "SIGTERM", timeout: 5_000 },
    stdout: "ignore",
    stderr: "pipe",
    env: {
      ...blankedProviderKeys,
      GATEWAY_ADMIN_PASSWORD: adminPassword,
      GATEWAY_KEY_PEPPER: keyPepper,
      GATEWAY_DATABASE_PATH: join(dataDir, "gateway-e2e.sqlite3"),
      GATEWAY_WEB_DIST: join(repoRoot, "apps", "web", "dist"),
      GATEWAY_BIND_HOST: "127.0.0.1",
      GATEWAY_PORT: String(port),
      GATEWAY_CLASSIFIER: "heuristic",
      // Real providers stay off; only the demo provider answers.
      GATEWAY_ALLOW_REAL_PROVIDERS: "false",
    },
  },
});
