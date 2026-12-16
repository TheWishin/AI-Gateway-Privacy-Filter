/**
 * Small helpers for the browser tests: basic accessibility checks and optional screenshots.
 */
import { expect } from "@playwright/test";
import type { BrowserContext, Locator, Page } from "@playwright/test";

/**
 * Desktop look for the run (D1-15): GW_E2E_LOOK=mac|windows writes the console's own
 * localStorage key "gw-look" before any page script runs. Unset means automatic detection.
 */
export async function applyLookFromEnv(context: BrowserContext): Promise<void> {
  const look = process.env.GW_E2E_LOOK ?? "";
  if (look === "") {
    return;
  }
  if (look !== "mac" && look !== "windows") {
    throw new Error("GW_E2E_LOOK must be mac or windows");
  }
  await context.addInitScript((value: string) => {
    try {
      window.localStorage.setItem("gw-look", value);
    } catch {
      // Storage blocked: the console falls back to automatic detection.
    }
  }, look);
}

/**
 * Basic checks without an extra dependency (T29 proposal, cheap part): exactly one h1 and an
 * accessible name for every visible form control and button.
 */
export async function expectBasicAccessibility(page: Page, where: string): Promise<void> {
  await expect(page.locator("h1"), `${where}: genau eine Hauptüberschrift`).toHaveCount(1);
  const controls = page
    .locator("input:not([type=hidden]), select, textarea, button")
    .filter({ visible: true });
  const count = await controls.count();
  expect(count, `${where}: Bedienelemente vorhanden`).toBeGreaterThan(0);
  for (let index = 0; index < count; index += 1) {
    await expect(
      controls.nth(index),
      `${where}: Bedienelement ${index + 1} ohne zugänglichen Namen`,
    ).toHaveAccessibleName(/\S/);
  }
}

/**
 * Screenshot for the demo owner, only if GW_E2E_SCREENSHOT_DIR is set (never committed).
 * `focus` is scrolled to the top of the viewport first, with a small margin above it.
 */
export async function shot(page: Page, name: string, focus?: Locator): Promise<void> {
  const dir = process.env.GW_E2E_SCREENSHOT_DIR ?? "";
  if (dir === "") {
    return;
  }
  if (focus !== undefined) {
    await focus.evaluate((element) => {
      element.scrollIntoView({ block: "start" });
      window.scrollBy(0, -24);
    });
  }
  // No hover highlight from the last click in the picture.
  await page.mouse.move(0, 0);
  await page.screenshot({ path: `${dir.replace(/\/+$/, "")}/${name}.png` });
}
