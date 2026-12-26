/**
 * What «Ausprobieren» says about sending when the gateway itself fails after the model call
 * (docs/ux/screens/user/fehler-und-wartezustaende.md, F15 and F19, FW-R05).
 *
 * The demo provider never fails, so the answers are made up here in the form of the contract. No
 * chat reaches the gateway: the demo flow counts the rows in Protokoll.
 */
import { expect, test } from "@playwright/test";
import { applyLookFromEnv } from "./support/page";

const WITHHELD = "Antwort zurückgehalten: Der Vorgang konnte nicht abgeschlossen werden.";
const UNCLEAR = "Die Anfrage konnte nicht verarbeitet werden.";
const NOT_SENT = "Nicht gesendet: Die lokale Prüfung ist zurzeit nicht verfügbar.";

test("Fehler im Gateway: «Nicht gesendet» steht nur da, wenn es feststeht", async ({ context, page }) => {
  await applyLookFromEnv(context);
  let details: Record<string, unknown> | undefined;
  await page.route("**/v1/chat/completions", (route) =>
    route.fulfill({
      status: 503,
      json: { error: { code: "PRIVACY_UNAVAILABLE", message: "Testantwort", request_id: "req_test00000001", details } },
    }),
  );
  await page.goto("/");
  await page.getByLabel("Passwort", { exact: true }).fill(process.env.GW_E2E_ADMIN_PASSWORD ?? "");
  await page.getByRole("button", { name: "Anmelden" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Ausprobieren");
  await expect(page.getByLabel("Modell")).toHaveValue("demo");
  await page.getByLabel("Ihre Nachricht").fill("Bitte schreibe an Frau Anna Beispiel.");

  const cases: [Record<string, unknown> | undefined, string, string][] = [
    [{ provider_dispatched: true, stage: "output" }, WITHHELD, "wurde bereits an das Modell übermittelt"],
    [undefined, UNCLEAR, "wurde möglicherweise bereits übermittelt"],
    [{ provider_dispatched: false }, NOT_SENT, "nicht an das Modell übermittelt"],
  ];
  for (const [answer, title, statement] of cases) {
    details = answer;
    await page.getByRole("button", { name: "Senden", exact: true }).click();
    await expect(page.getByRole("alert", { name: title })).toContainText(statement);
    await expect(page.getByText("Nicht gesendet")).toHaveCount(title === NOT_SENT ? 1 : 0);
  }
});
