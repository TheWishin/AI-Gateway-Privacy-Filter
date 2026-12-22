/**
 * The one-time display of a key in a real browser: jsdom has no modal dialog and no close
 * request of the browser.
 *
 * The file signs in on its own, creates its own keys and revokes them at the end. It creates no
 * policy version and sends no chat, so demo-flow.spec.ts does not depend on it. The comparisons
 * name the place, not the key; Playwright's own call log and test-results/ can still contain the
 * key of the run, which is worthless afterwards.
 */
import { expect, test } from "@playwright/test";
import type { Page } from "@playwright/test";
import { applyLookFromEnv } from "./support/page";

test.describe.configure({ mode: "serial" });

let page: Page;
/** Short prefixes of the keys that this file has created. */
const created: string[] = [];

test.beforeAll(async ({ browser }, testInfo) => {
  const { baseURL, viewport, userAgent, locale, timezoneId } = testInfo.project.use;
  const context = await browser.newContext({ baseURL, viewport, userAgent, locale, timezoneId });
  await applyLookFromEnv(context);
  page = await context.newPage();
  await page.goto("/keys");
  await page.getByLabel("Passwort", { exact: true }).fill(process.env.GW_E2E_ADMIN_PASSWORD ?? "");
  await page.getByRole("button", { name: "Anmelden" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "API-Schlüssel" })).toBeVisible();
});

test.afterAll(async () => {
  await page.evaluate(async (prefixes) => {
    interface Key {
      id: string;
      prefix: string;
      revoked_at: string | null;
    }
    const get = async <T>(path: string): Promise<T> => (await (await fetch(path)).json()) as T;
    const { csrf_token } = await get<{ csrf_token: string }>("/api/v1/me");
    const accounts = await get<{ data: { id: string }[] }>("/api/v1/service-accounts");
    for (const account of accounts.data) {
      const keys = await get<{ data: Key[] }>(`/api/v1/service-accounts/${account.id}/keys`);
      for (const key of keys.data.filter((entry) => prefixes.includes(entry.prefix) && entry.revoked_at === null)) {
        await fetch(`/api/v1/keys/${key.id}`, { method: "DELETE", headers: { "X-CSRF-Token": csrf_token } });
      }
    }
  }, created);
  await page.context().close();
});

const revealDialog = () => page.getByRole("dialog", { name: "Schlüssel erstellt" });
const secretField = () => revealDialog().getByLabel("Ihr neuer API-Schlüssel");

/** The dialog still shows this key. */
async function expectShown(secret: string): Promise<void> {
  await expect
    .poll(async () => (await secretField().inputValue()) === secret, { message: "derselbe Schlüssel steht im Feld" })
    .toBe(true);
}

/** Create a key with the mouse; its dialog stays open. */
async function createKey(): Promise<string> {
  await page.getByRole("button", { name: "Schlüssel erstellen" }).click();
  await expect(revealDialog()).toBeVisible();
  const secret = await secretField().inputValue();
  created.push(secret.slice(0, "gwk_".length + 8));
  return secret;
}

/** The only way out of the key dialog. */
async function confirmAndClose(): Promise<void> {
  await revealDialog().getByLabel("Ich habe den Schlüssel an einem sicheren Ort abgelegt.").check();
  await revealDialog().getByRole("button", { name: "Schliessen" }).click();
  // Not only closed: gone from the document.
  await expect(page.locator("dialog")).toHaveCount(0);
}

test("Schlüsselanzeige: wiederholtes Escape schliesst sie nie ohne Bestätigung", async () => {
  const first = await createKey();
  // A page can refuse the close request of the browser only a few times without a click.
  for (let press = 1; press <= 6; press += 1) {
    await page.keyboard.press("Escape");
    await page.waitForTimeout(700);
    await expect(revealDialog(), `Dialog nach Escape ${press}`).toBeVisible();
  }
  await expect(revealDialog().getByRole("alert")).toContainText("Bestätigen Sie zuerst");
  await expectShown(first);

  // The same after a click on plain text and with the focus outside the dialog.
  await revealDialog().getByText("Nur jetzt sichtbar.").click();
  await page.evaluate(() => {
    if (document.activeElement instanceof HTMLElement) {
      document.activeElement.blur();
    }
  });
  expect(await page.evaluate(() => document.activeElement === document.body), "Fokus auf der Seite").toBe(true);
  for (let press = 1; press <= 6; press += 1) {
    await page.keyboard.press("Escape");
    await expect(revealDialog(), `Dialog nach Klick und Escape ${press}`).toBeVisible();
  }
  // Had the browser closed the dialog in between, the reopened one would hold the focus.
  expect(await page.evaluate(() => document.activeElement === document.body), "Fokus weiter auf der Seite").toBe(true);

  // T-UX-14: after the confirmed close the key is gone from the document.
  await confirmAndClose();
  expect((await page.content()).includes(first), "Schlüssel im DOM nach dem Schliessen").toBe(false);

  // A second key gets its own, open and unconfirmed dialog.
  const second = await createKey();
  expect(second === first, "der zweite Schlüssel ist derselbe wie der erste").toBe(false);
  await expect(revealDialog().getByRole("checkbox")).not.toBeChecked();
  await confirmAndClose();
});

test("Schlüsselanzeige: schliesst der Browser sie von sich aus, erscheint sie wieder", async () => {
  const secret = await createKey();
  await page.evaluate(() => document.querySelector("dialog")?.close());
  await expect(revealDialog().getByRole("alert")).toContainText("Bestätigen Sie zuerst");
  await expectShown(secret);
  expect(await page.locator("dialog").evaluate((dialog) => dialog.matches(":modal"))).toBe(true);
  await confirmAndClose();
});
