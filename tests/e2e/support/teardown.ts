/**
 * Global teardown: removes the per-run database directory that playwright.config.ts created.
 * Only a directory named gw-e2e-* directly inside the temp directory is removed.
 */
import { rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { basename, dirname, resolve } from "node:path";

export default function teardown(): void {
  const dir = process.env.GW_E2E_DATA_DIR;
  if (dir === undefined || dir === "") {
    return;
  }
  const full = resolve(dir);
  if (dirname(full) === resolve(tmpdir()) && basename(full).startsWith("gw-e2e-")) {
    rmSync(full, { recursive: true, force: true });
  }
}
