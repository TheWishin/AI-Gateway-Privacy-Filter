/**
 * D1-13 acceptance 1: the demo flow of docs/runbooks/demo-d1-drehbuch.md in a real browser
 * against the real stack (SQLite, heuristic detector, privacy pipeline, demo provider).
 *
 * The steps build on each other (one session, one policy, one key), so they run in order in a
 * single browser page. CL-07 (browser storage canary, SK-13) runs on Anmeldung, Ausprobieren,
 * Protokoll and Abmeldung. Only synthetic data from tests/fixtures/demo/scenarios.json.
 */
import { expect, test } from "@playwright/test";
import type { APIRequestContext, APIResponse, Locator, Page, Response as PageResponse } from "@playwright/test";
import { expectNoCanariesInBrowser, findCanaries, readBrowserState } from "./support/canary";
import type { Canary } from "./support/canary";
import { applyLookFromEnv, expectBasicAccessibility, shot } from "./support/page";
import { scenario } from "./support/scenarios";

test.describe.configure({ mode: "serial" });

/**
 * The rule scanner (D1-03) is part of every preview and chat. Without it the pipeline fails
 * closed (503 PRIVACY_UNAVAILABLE), so the steps that need a privacy decision are fixme.
 * playwright.config.ts probes the checkout; once D1-03 is merged these steps run on their own.
 */
const SCANNER = scannerPresent();

function scannerPresent(): boolean {
  const state = process.env.GW_E2E_SCANNER;
  if (state !== "present" && state !== "missing") {
    throw new Error("GW_E2E_SCANNER fehlt: die Tests nur über apps/web/playwright.config.ts starten.");
  }
  return state === "present";
}

function needsScanner(): void {
  test.fixme(!SCANNER, "Braucht den Regel-Scanner aus D1-03 (fehlt in diesem Stand).");
}

const harmless = scenario("harmloser-text");
const personEmail = scenario("person-und-email");
const ibanPerson = scenario("iban-mit-person");
const samePerson = scenario("gleiche-person-zweimal");
const collision = scenario("platzhalter-kollision");
const ahv = scenario("ahv-nummer-sperre");
const ahvMixed = scenario("person-und-ahv-gemischt");
const secretText = scenario("schluessel-sperre");

/** Text with e-mail, name and IBAN: two scenario texts in one message. */
const mixedText = `${personEmail.input} ${ibanPerson.input}`;
const mixedPreview =
  "Bitte schreibe an Frau [PERSON_1] ([EMAIL_1]). " +
  "Bitte überweisen Sie das Honorar an Herr [PERSON_2], IBAN [REDACTED].";
const ANSWER_PREFIX = "Demo-Anbieter (Simulation im Gateway, keine echte KI):";
/** Documented trigger of the demo provider for the answer check (adapters/providers/demo.py). */
const ANSWER_CHECK_TRIGGER = "Demo: Antwortprüfung";

/** Raw input values that must never reach browser storage (CL-07, classes S/N). */
const INPUT_CANARIES: readonly Canary[] = [
  { label: "E-Mail", value: "anna.beispiel@example.com" },
  { label: "Name 1", value: "Anna Beispiel" },
  { label: "Name 2", value: "Hans Muster" },
  { label: "Name 3", value: "Peter Muster" },
  { label: "IBAN", value: "CH93 0076 2011 6238 5295 7" },
  { label: "AHV 1", value: "756.1234.5678.97" },
  { label: "AHV 2", value: "756.9876.5432.17" },
  { label: "Schlüsseltext", value: secretText.input },
];
/** One message with every input canary: e-mail, names, IBAN, both AHV numbers, key text. */
const canaryText = [personEmail, ibanPerson, samePerson, ahvMixed, ahv, secretText]
  .map((entry) => entry.input)
  .join(" ");

let page: Page;
const consoleLines: string[] = [];
const pageErrors: string[] = [];
/** Every URL the page requested: input values must never travel in a URL (CL-07). */
const requestUrls: string[] = [];
/** Request ids of the chats that reached a privacy decision (200 or 403): rows in Protokoll. */
const decidedChats = new Set<string>();
let keySecret = "";
let keyPrefix = "";

function noteDecidedChat(response: APIResponse | PageResponse): void {
  const id = response.headers()["x-request-id"] ?? "";
  if ([200, 403].includes(response.status()) && id !== "") {
    decidedChats.add(id);
  }
}

/** Canaries known so far: input values, admin password and, once created, the key secret. */
function canaries(): Canary[] {
  const list: Canary[] = [
    ...INPUT_CANARIES,
    { label: "Admin-Passwort", value: process.env.GW_E2E_ADMIN_PASSWORD ?? "" },
  ];
  if (keySecret !== "") {
    list.push({ label: "Gateway-Schlüssel", value: keySecret });
  }
  return list.filter((canary) => canary.value !== "");
}

async function expectBrowserClean(where: string): Promise<void> {
  await expectNoCanariesInBrowser(page, canaries(), where, {
    Konsole: consoleLines.join("\n"),
    Skriptfehler: pageErrors.join("\n"),
    "Angefragte URLs": requestUrls.join("\n"),
  });
}

async function expectDomClean(where: string): Promise<void> {
  const hits = findCanaries(await page.content(), canaries());
  expect(hits, `${where}: Kanarienwerte im DOM`).toEqual([]);
}

/** Links to the website of LeLu KLG: fixed addresses, new window without opener and referrer. */
const LELU_LINKS = [
  ["lelu.one", "https://lelu.one/"],
  ["Impressum", "https://lelu.one/impressum"],
  ["Datenschutz", "https://lelu.one/datenschutz"],
] as const;

async function expectLeluLinks(scope: Locator): Promise<void> {
  await expect(scope.getByRole("link")).toHaveCount(LELU_LINKS.length);
  for (const [name, href] of LELU_LINKS) {
    const link = scope.getByRole("link", { name, exact: true });
    await expect(link).toHaveAttribute("href", href);
    await expect(link).toHaveAttribute("target", "_blank");
    await expect(link).toHaveAttribute("rel", "noopener noreferrer");
    await expect(link).toHaveAttribute("referrerpolicy", "no-referrer");
  }
}

async function openArea(name: string, heading: string): Promise<void> {
  await page.getByRole("navigation", { name: "Hauptnavigation" }).getByRole("link", { name }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(heading);
}

const messageField = () => page.getByLabel("Ihre Nachricht");
const previewButton = () => page.getByRole("button", { name: "Vorschau anzeigen" });
const sendButton = () => page.getByRole("button", { name: "Senden", exact: true });
const previewPanel = () => page.getByRole("region", { name: "Das geht an den Anbieter" });
const sentText = () => page.getByTestId("sent-text");
const statusLine = () => page.getByTestId("status");
/** Messages only: the region also holds the category list of «Prüfung dieser Anfrage». */
const historyItems = () =>
  page.getByRole("region", { name: "Verlauf" }).getByRole("list").first().getByRole("listitem");
const blockCard = () => page.getByRole("region", { name: "Gesperrte Anfrage" });
const unavailableCard = () =>
  page.getByRole("alert", { name: "Nicht gesendet: Die lokale Prüfung ist zurzeit nicht verfügbar." });
const checkSummary = () => page.getByRole("region", { name: "Prüfung dieser Anfrage" });
/** Row of one stage («Ihre Anfrage», «Antwort des Modells») with its decision badge. */
const stageRow = (label: string) => checkSummary().getByText(label, { exact: true }).locator("..");

async function preview(text: string): Promise<void> {
  await messageField().fill(text);
  await previewButton().click();
  await expect(statusLine()).toHaveText("Vorschau erstellt. Es wurde nichts gesendet.");
}

async function expectPreview(decision: string, transformed: string, chips: string[]): Promise<void> {
  await expect(sentText()).toHaveText(transformed);
  await expect(previewPanel().getByText(decision, { exact: true })).toBeVisible();
  const list = previewPanel().getByRole("list", { name: "Erkannt nach Kategorie" });
  if (chips.length === 0) {
    await expect(previewPanel().getByText("Keine Angaben erkannt", { exact: true })).toBeVisible();
  } else {
    await expect(list.getByRole("listitem")).toHaveText(chips);
  }
}

/** Call as an application would (curl in the demo script): no browser cookies, only the key. */
async function chat(request: APIRequestContext, token: string, content: string): Promise<APIResponse> {
  return request.post("/v1/chat/completions", {
    headers: { Authorization: `Bearer ${token}` },
    data: { model: "demo", messages: [{ role: "user", content }] },
  });
}

test.beforeAll(async ({ browser }, testInfo) => {
  const use = testInfo.project.use;
  const context = await browser.newContext({
    baseURL: use.baseURL,
    viewport: use.viewport,
    deviceScaleFactor: use.deviceScaleFactor,
    userAgent: use.userAgent,
    locale: use.locale,
    timezoneId: use.timezoneId,
  });
  await applyLookFromEnv(context);
  page = await context.newPage();
  page.on("console", (message) => consoleLines.push(message.text()));
  page.on("pageerror", (error) => pageErrors.push(error.message));
  page.on("request", (request) => requestUrls.push(request.url()));
  page.on("response", (response) => {
    if (response.request().method() === "POST" && response.url().endsWith("/v1/chat/completions")) {
      noteDecidedChat(response);
    }
  });
});

test.afterAll(async () => {
  await page.context().close();
});

test("PK: die Speicher-Sonde findet einen Kontrollwert in jedem Speicher", async () => {
  await page.goto("/");
  const control: Canary = { label: "Kontrollwert", value: "Kontrollwert-PK-7a3f9c" };
  await page.evaluate(async (value) => {
    window.localStorage.setItem("pk", value);
    window.sessionStorage.setItem("pk", btoa(`prefix ${value} suffix`));
    await new Promise<void>((resolve, reject) => {
      const open = indexedDB.open("pk-db", 1);
      open.onupgradeneeded = () => open.result.createObjectStore("pk");
      open.onerror = () => reject(open.error ?? new Error("IndexedDB"));
      open.onsuccess = () => {
        const tx = open.result.transaction("pk", "readwrite");
        tx.objectStore("pk").put({ note: value }, "k");
        tx.oncomplete = () => {
          open.result.close();
          resolve();
        };
        tx.onerror = () => reject(tx.error ?? new Error("IndexedDB"));
      };
    });
    const cache = await window.caches.open("pk-cache");
    await cache.put("/pk-probe", new Response(encodeURIComponent(value)));
  }, control.value);
  await page.context().addCookies([
    { name: "pk", value: control.value.replace(/-/g, ""), url: page.url() },
  ]);

  const state = await readBrowserState(page);
  expect(findCanaries(state.localStorage, [control])).toContain("Kontrollwert (roh)");
  expect(findCanaries(state.sessionStorage, [control])).toContain("Kontrollwert (Base64)");
  expect(findCanaries(state.indexedDB, [control])).toContain("Kontrollwert (roh)");
  expect(findCanaries(state.cacheStorage, [control])).toContain("Kontrollwert (URL-kodiert)");
  expect(findCanaries(state.cookies, [control])).toContain("Kontrollwert (ohne Trennzeichen)");
  expect(findCanaries(state.storageState, [control]).length).toBeGreaterThan(0);

  await page.evaluate(async () => {
    window.localStorage.clear();
    window.sessionStorage.clear();
    await new Promise<void>((resolve, reject) => {
      const request = indexedDB.deleteDatabase("pk-db");
      request.onsuccess = () => resolve();
      request.onerror = () => reject(request.error ?? new Error("IndexedDB"));
    });
    await window.caches.delete("pk-cache");
  });
  await page.context().clearCookies({ name: "pk" });
  await expectNoCanariesInBrowser(page, [control], "nach der Positivkontrolle");

  // Encodings without a store of their own: Base64url (+ and / swapped) and form encoding.
  const symbols: Canary = { label: "Sonderzeichen", value: "Kontrollwert ~~~??? Ende" };
  for (const prefix of ["", "a", "ab"]) {
    const urlSafe = btoa(`${prefix}${symbols.value} Rest`).replace(/\+/g, "-").replace(/\//g, "_");
    expect(findCanaries(urlSafe, [symbols])).toContain("Sonderzeichen (Base64url)");
  }
  const formEncoded = encodeURIComponent(symbols.value).replace(/%20/g, "+");
  expect(findCanaries(`q=${formEncoded}`, [symbols])).toContain("Sonderzeichen (Formular-kodiert)");
});

test("Anmeldung: lokaler Demo-Zugang, danach Ausprobieren", async () => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Anmelden bei Gateway AI");
  await expect(page.getByText("Lokaler Demo-Zugang. Kein Single Sign-on.")).toBeVisible();
  await expect(page.getByRole("region", { name: "Hinweis zur Demo" })).toContainText(
    "Dies ist eine Demo, kein Produktivsystem. Verwenden Sie nur erfundene Testdaten. " +
      "Die Erkennung ist nicht lückenlos.",
  );
  const footer = page.getByRole("contentinfo");
  await expect(footer).toContainText("Gateway AI von LeLu KLG");
  await expectLeluLinks(footer);
  await expectBasicAccessibility(page, "Anmeldung");
  await expectBrowserClean("Anmeldung");
  await shot(page, "01-anmeldung");

  // Negative case first: a wrong password is refused and not kept anywhere in the browser.
  const wrongPassword = `falsch-${Date.now().toString(36)}-Passwort`;
  await page.getByLabel("Passwort").fill(wrongPassword);
  await page.getByRole("button", { name: "Anmelden" }).click();
  await expect(page.getByRole("alert")).toHaveText(
    "Die Anmeldung ist fehlgeschlagen. Prüfen Sie das Passwort und versuchen Sie es erneut.",
  );
  await expect(page.getByLabel("Passwort")).toHaveValue("");
  await expectNoCanariesInBrowser(page, [{ label: "falsches Passwort", value: wrongPassword }], "Anmeldung");

  await page.getByLabel("Passwort").fill(process.env.GW_E2E_ADMIN_PASSWORD ?? "");
  await page.getByRole("button", { name: "Anmelden" }).click();

  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Ausprobieren");
  await expect(page.getByText("Demo-Administrator")).toBeVisible();
  await expect(page.getByLabel("Modell")).toHaveValue("demo");
  await expect(page.getByLabel("Modell").locator("option:checked")).toHaveText("Demo-Anbieter");
  await expect(page.getByText("Anbieter: Demo-Anbieter. Die Antwort wird im Gateway simuliert")).toBeVisible();
  await expectBasicAccessibility(page, "Ausprobieren");
  await expectBrowserClean("nach der Anmeldung");
});

test("Anbieter: Demo-Anbieter aktiv, echte Anbieter nicht freigeschaltet", async () => {
  await openArea("Anbieter", "Anbieter");
  const demo = page.getByRole("region", { name: "Demo-Anbieter" });
  await expect(demo.getByText("Aktiv", { exact: true })).toBeVisible();
  await expect(demo.getByText("Simulation im Gateway. Es wird nichts versendet.")).toBeVisible();
  await expect(page.getByRole("heading", { name: "OpenAI", level: 3 })).toBeVisible();
  await expect(page.getByText("Nur mit synthetischen Daten verwenden.").first()).toBeVisible();
  await expectBasicAccessibility(page, "Anbieter");
  await openArea("Ausprobieren", "Ausprobieren");
});

test("Schritt 1: harmloser Text geht unverändert durch (Vorschau)", async () => {
  needsScanner();
  await preview(harmless.input);
  await expectPreview("Unverändert", harmless.input, []);
  await expect(previewPanel()).toContainText(
    "Die lokale Prüfung hat keine Angaben erkannt, die ersetzt oder geschwärzt würden. " +
      "Der Text ginge unverändert an den Anbieter.",
  );
});

test("Schritt 2: E-Mail, Name und IBAN: Vorschau mit Platzhaltern und [REDACTED]", async () => {
  needsScanner();
  await preview(mixedText);
  await expectPreview("Geschwärzt", mixedPreview, [
    "Finanzangaben: 1",
    "Kontaktangaben: 1",
    "Personennamen: 2",
  ]);
  await expect(previewPanel()).toContainText("Ersetzt durch einen nummerierten Platzhalter: 3");
  await expect(previewPanel()).toContainText("Geschwärzt mit [REDACTED]: 1");
  await shot(page, "02-vorschau", previewPanel());
});

test("Schritt 2: Senden an den Demo-Anbieter, Antwort nennt die Platzhalter", async () => {
  needsScanner();
  await sendButton().click();
  await expect(statusLine()).toHaveText("Antwort erhalten.");
  await expect(historyItems()).toHaveCount(2);
  await expect(historyItems().nth(0)).toContainText(mixedText);
  // LP-11 (UX-112): the browser's page translation must skip the original text in the history.
  await expect(historyItems().nth(0)).toHaveJSProperty("translate", false);
  const answer = historyItems().nth(1);
  await expect(answer).toContainText(/^Modell demo, \d{2}:\d{2}/);
  await expect(answer).toContainText(
    `${ANSWER_PREFIX} Ich habe Ihre Nachricht erhalten. Darin standen nur diese Platzhalter: ` +
      "[PERSON_1], [EMAIL_1], [PERSON_2], [REDACTED]. Die Originalwerte habe ich nie gesehen.",
  );
  expect(findCanaries((await answer.textContent()) ?? "", INPUT_CANARIES)).toEqual([]);
  await expect(stageRow("Ihre Anfrage")).toContainText("Geschwärzt");
  await expect(stageRow("Antwort des Modells")).toContainText("Unverändert");
  await expect(
    page.getByText("Die Antwort enthält Platzhalter. Die Originalwerte werden nicht wieder eingesetzt."),
  ).toBeVisible();
  const explain = checkSummary().getByRole("group");
  await expect(explain).toContainText("Platzhalter erklären");
  await expect(explain).toContainText("Platzhalter wie [PERSON_1] werden in der Antwort nicht zurückübersetzt.");
  await shot(page, "03-antwort", page.getByRole("region", { name: "Verlauf" }));
  await expectBrowserClean("Ausprobieren mit Antwort");
});

/**
 * Runs with and without the rule scanner: every input canary goes through Senden and Vorschau.
 * With D1-03 the AHV number and the key text block (403), without it the check fails closed
 * (503). Either way no answer appears and no value may reach browser storage or a URL.
 */
test("CL-07: Eingaben auf Ausprobieren landen in keinem Browser-Speicher", async () => {
  const historyBefore = await historyItems().count();
  await messageField().fill(canaryText);
  await expectBrowserClean("Ausprobieren mit Eingabe");

  const chatResponse = page.waitForResponse((r) => r.url().endsWith("/v1/chat/completions"));
  await sendButton().click();
  expect((await chatResponse).status()).toBe(SCANNER ? 403 : 503);
  const outcome = SCANNER ? blockCard() : unavailableCard();
  if (SCANNER) {
    await expect(statusLine()).toHaveText("Anfrage gesperrt. Es wurde nichts an das Modell übermittelt.");
    await expect(outcome).toContainText("Nicht gesendet: Die Richtlinie sperrt diese Art von Inhalt.");
  } else {
    await expect(statusLine()).toHaveText(
      "Die Anfrage wurde nicht abgeschlossen. Die Meldung nennt den nächsten Schritt.",
    );
    await expect(outcome).toContainText(
      "Ohne abgeschlossene Prüfung gibt das Gateway nichts weiter. " +
        "Ihre Anfrage wurde deshalb nicht an das Modell übermittelt.",
    );
  }
  await expect(outcome.getByRole("button")).toHaveCount(0);
  expect(findCanaries((await outcome.textContent()) ?? "", INPUT_CANARIES)).toEqual([]);
  await expect(historyItems()).toHaveCount(historyBefore);
  await expect(messageField()).toHaveValue(canaryText);
  await expectBrowserClean("Ausprobieren nach Senden");

  const previewResponse = page.waitForResponse((r) => r.url().endsWith("/api/v1/privacy/preview"));
  await previewButton().click();
  expect((await previewResponse).status()).toBe(SCANNER ? 200 : 503);
  if (SCANNER) {
    await expect(previewPanel().getByText("Gesperrt", { exact: true })).toBeVisible();
    await expect(sentText()).toHaveCount(0);
    expect(findCanaries((await previewPanel().textContent()) ?? "", INPUT_CANARIES)).toEqual([]);
  } else {
    await expect(unavailableCard()).toBeVisible();
  }
  await expect(historyItems()).toHaveCount(historyBefore);
  await expectBrowserClean("Ausprobieren nach Vorschau");
});

test("CL-07: Neuladen löscht den Verlauf, kein Wert im Browser", async () => {
  await page.reload();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Ausprobieren");
  await expect(page.getByText("Noch keine Nachricht", { exact: true })).toBeVisible();
  await expectDomClean("Ausprobieren nach Neuladen");
  await expectBrowserClean("Ausprobieren nach Neuladen");
});

test("Schritt 3: gleiche Person, gleicher Platzhalter; Platzhalter im Text wird übersprungen", async () => {
  needsScanner();
  await preview(samePerson.input);
  await expectPreview("Ersetzt", samePerson.expectedTransformed ?? "", ["Personennamen: 2"]);
  await preview(collision.input);
  await expectPreview("Ersetzt", collision.expectedTransformed ?? "", ["Personennamen: 1"]);
});

test("Schritt 4: AHV-Nummer sperrt, keine Antwort, keine Umgehung", async () => {
  needsScanner();
  await messageField().fill(ahv.input);
  await sendButton().click();
  await expect(statusLine()).toHaveText("Anfrage gesperrt. Es wurde nichts an das Modell übermittelt.");
  const card = blockCard();
  await expect(card).toContainText("Nicht gesendet: Die Richtlinie sperrt diese Art von Inhalt.");
  await expect(card).toContainText(
    "Die lokale Prüfung hat erkannt: Behördliche Identifikatoren: 1. " +
      "Es wurde nichts an das Modell übermittelt.",
  );
  expect(findCanaries((await card.textContent()) ?? "", INPUT_CANARIES)).toEqual([]);
  await expect(card.getByRole("button")).toHaveCount(0);
  await expect(card.getByRole("link")).toHaveCount(0);
  await expect(page.getByText("Noch keine Nachricht", { exact: true })).toBeVisible();
  await expect(messageField()).toHaveValue(ahv.input);
  await shot(page, "04-sperre", card);

  // The preview of the same text says it would be blocked; sending stays disabled.
  await previewButton().click();
  await expect(previewPanel().getByText("Gesperrt", { exact: true })).toBeVisible();
  await expect(previewPanel()).toContainText(
    "Dieser Text würde nicht gesendet, weil die Richtlinie diese Art von Inhalt sperrt. " +
      "Erkannt: Behördliche Identifikatoren: 1.",
  );
  await expect(sentText()).toHaveCount(0);
  await expect(sendButton()).toHaveAttribute("aria-disabled", "true");

  await messageField().fill(ahvMixed.input);
  await sendButton().click();
  await expect(blockCard()).toContainText("Behördliche Identifikatoren: 1");
  await expect(blockCard().getByRole("button")).toHaveCount(0);
  await expect(page.getByText("Noch keine Nachricht", { exact: true })).toBeVisible();
  await expectBrowserClean("Ausprobieren nach Sperre");
});

test("Schritt 5: API-Schlüssel erstellen, nur einmal angezeigt", async () => {
  await openArea("API-Schlüssel", "API-Schlüssel");
  await expectBasicAccessibility(page, "API-Schlüssel");
  await page.getByRole("button", { name: "Schlüssel erstellen" }).click();
  const dialog = page.getByRole("dialog", { name: "Schlüssel erstellt" });
  await expect(dialog).toContainText("Nur jetzt sichtbar.");
  await expect(dialog.getByRole("button", { name: "Schlüssel kopieren" })).toBeVisible();
  keySecret = await dialog.getByLabel("Ihr neuer API-Schlüssel").inputValue();
  expect(keySecret).toMatch(/^gwk_[a-z0-9]{8}_[A-Za-z0-9_-]{43}$/);
  keyPrefix = keySecret.slice(0, "gwk_".length + 8);
  await expect(dialog).toContainText(`Kurzkennung: ${keyPrefix}`);
  await shot(page, "05-schluessel-einmal", dialog);

  // Closing needs the confirmation; afterwards the secret is gone from the page.
  await dialog.getByRole("button", { name: "Schliessen" }).click();
  await expect(dialog.getByRole("alert")).toContainText("Bestätigen Sie zuerst");
  await dialog.getByLabel("Ich habe den Schlüssel an einem sicheren Ort abgelegt.").check();
  await dialog.getByRole("button", { name: "Schliessen" }).click();
  await expect(dialog).toHaveCount(0);
  const row = page.getByRole("row", { name: new RegExp(keyPrefix) });
  await expect(row).toContainText("Aktiv");
  await expectDomClean("API-Schlüssel nach dem Schliessen");
  await expectBrowserClean("API-Schlüssel");
});

test("Schritt 5: Aufruf per API mit dem Schlüssel: Modelle, Platzhalter, Sperre", async ({ request }) => {
  const models = await request.get("/v1/models", {
    headers: { Authorization: `Bearer ${keySecret}` },
  });
  expect(models.status()).toBe(200);
  expect(((await models.json()) as { data: Array<{ id: string }> }).data.map((m) => m.id)).toContain("demo");

  // Negative cases: no key and a malformed key are refused before any check.
  const anonymous = await request.post("/v1/chat/completions", {
    data: { model: "demo", messages: [{ role: "user", content: harmless.input }] },
  });
  expect(anonymous.status()).toBe(401);
  const malformed = await chat(request, `${keySecret.slice(0, -1)}!`, harmless.input);
  expect(malformed.status()).toBe(401);

  needsScanner();

  const ok = await chat(request, keySecret, personEmail.input);
  noteDecidedChat(ok);
  expect(ok.status()).toBe(200);
  expect(ok.headers()["x-privacy-decision"]).toBe("pseudonymize");
  expect(ok.headers()["cache-control"]).toBe("no-store");
  const body = (await ok.json()) as {
    choices: Array<{ message: { content: string } }>;
    privacy: { input: { decision: string } };
  };
  expect(body.choices[0]?.message.content).toBe(
    `${ANSWER_PREFIX} Ich habe Ihre Nachricht erhalten. Darin standen nur diese Platzhalter: ` +
      "[PERSON_1], [EMAIL_1]. Die Originalwerte habe ich nie gesehen.",
  );
  expect(body.privacy.input.decision).toBe("pseudonymize");
  expect(findCanaries(await ok.text(), INPUT_CANARIES)).toEqual([]);

  const blocked = await chat(request, keySecret, secretText.input);
  noteDecidedChat(blocked);
  expect(blocked.status()).toBe(403);
  const error = (await blocked.json()) as { error: { code: string; request_id: string } };
  expect(error.error.code).toBe("POLICY_BLOCKED");
  expect(error.error.request_id).not.toBe("");
  expect(findCanaries(await blocked.text(), canaries())).toEqual([]);
});

test("Schritt 5: Schlüssel widerrufen, danach 401", async ({ request }) => {
  const revoke = page.getByRole("button", { name: `Schlüssel ${keyPrefix} widerrufen` });
  await expect(revoke).toHaveText("Widerrufen");
  await revoke.click();
  const dialog = page.getByRole("dialog", { name: `Schlüssel ${keyPrefix} widerrufen?` });
  await dialog.getByRole("button", { name: "Endgültig widerrufen" }).click();
  await expect(
    page.getByRole("status").filter({
      hasText: "Schlüssel widerrufen. Anfragen mit diesem Schlüssel werden ab sofort abgelehnt.",
    }),
  ).toBeVisible();
  await expect(page.getByRole("row", { name: new RegExp(keyPrefix) })).toContainText("Widerrufen");

  const refused = await chat(request, keySecret, personEmail.input);
  expect(refused.status()).toBe(401);
  expect(((await refused.json()) as { error: { code: string } }).error.code).toBe("UNAUTHENTICATED");
});

test("Schritt 6: Antwortprüfung: erfundene IBAN geschwärzt, fremder Platzhalter [UNBEKANNT]", async () => {
  needsScanner();
  await openArea("Ausprobieren", "Ausprobieren");
  await messageField().fill(ANSWER_CHECK_TRIGGER);
  await sendButton().click();
  await expect(statusLine()).toHaveText("Antwort erhalten.");
  const answer = historyItems().nth(1);
  await expect(answer).toContainText(
    `${ANSWER_PREFIX} Ich habe Ihre Nachricht erhalten. Sie enthielt keine Platzhalter. ` +
      "Zur Vorführung der Antwortprüfung enthält diese Antwort die erfundene IBAN [REDACTED] " +
      "und den erfundenen Platzhalter [UNBEKANNT].",
  );
  await expect(answer).not.toContainText("[PERSON_99]");
  await expect(answer).not.toContainText("CH56");
  await expect(stageRow("Ihre Anfrage")).toContainText("Unverändert");
  await expect(stageRow("Antwort des Modells")).toContainText("Geschwärzt");
  await expect(
    checkSummary().getByRole("list", { name: "Erkannt nach Kategorie" }).getByRole("listitem"),
  ).toHaveText(["Finanzangaben: 1"]);
  await shot(page, "06-antwortpruefung", page.getByRole("region", { name: "Verlauf" }));
});

test("Schritt 7: Richtlinie ändern: E-Mail schwärzen, neue Version aktivieren", async () => {
  await openArea("Richtlinie", "Richtlinie");
  await expect(page.getByRole("heading", { name: "Aktive Version: 1" })).toBeVisible();
  await expect(
    page.getByText("Änderungen gelten ab der nächsten Anfrage. Eine zweite Freigabe gibt es im Demo nicht."),
  ).toBeVisible();
  await expectBasicAccessibility(page, "Richtlinie");
  const email = page.getByLabel("Aktion für E-Mail-Adresse");
  await expect(email).toHaveValue("pseudonymize");
  await email.selectOption("redact");
  const emailRow = page.getByRole("row", { name: /E-Mail-Adresse/ });
  await expect(emailRow).toContainText("Verschärft");
  await shot(page, "07a-richtlinie-email-schwaerzen", emailRow);
  await page.getByRole("button", { name: "Als neue Version speichern" }).click();
  await expect(page.getByText("Version 2 ist gespeichert. Aktiv wird sie erst, wenn Sie sie aktivieren.")).toBeVisible();
  await page.getByRole("button", { name: "Version aktivieren", exact: true }).click();
  const dialog = page.getByRole("dialog", { name: "Version 2 aktivieren?" });
  await dialog.getByRole("button", { name: "Version aktivieren" }).click();
  const activated = page.getByText("Version 2 ist aktiv. Sie gilt ab der nächsten Anfrage.");
  await expect(activated).toBeVisible();
  await expect(page.getByRole("heading", { name: "Aktive Version: 2" })).toBeVisible();
  await expect(page.getByLabel("Aktion für E-Mail-Adresse")).toHaveValue("redact");
  await shot(page, "07b-richtlinie-version-2", activated);
});

test("Schritt 7: nächste Vorschau schwärzt die E-Mail", async () => {
  needsScanner();
  await openArea("Ausprobieren", "Ausprobieren");
  await preview(personEmail.input);
  await expectPreview("Geschwärzt", "Bitte schreibe an Frau [PERSON_1] ([REDACTED]).", [
    "Kontaktangaben: 1",
    "Personennamen: 1",
  ]);
  await shot(page, "08-vorschau-nach-aenderung", previewPanel());
});

test("Schritt 7: Version 1 wieder aktivieren", async () => {
  await openArea("Richtlinie", "Richtlinie");
  const reactivate = page.getByRole("button", { name: "Version 1 aktivieren" });
  await expect(reactivate).toHaveText("Erneut aktivieren");
  await reactivate.click();
  await page
    .getByRole("dialog", { name: "Version 1 aktivieren?" })
    .getByRole("button", { name: "Version aktivieren" })
    .click();
  await expect(page.getByText("Version 1 ist aktiv. Sie gilt ab der nächsten Anfrage.")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Aktive Version: 1" })).toBeVisible();
  await expect(page.getByLabel("Aktion für E-Mail-Adresse")).toHaveValue("pseudonymize");
});

test("Schritt 8: Protokoll ohne Inhalte, kein Wert im Browser", async () => {
  await openArea("Protokoll", "Protokoll");
  await expect(
    page.getByText(
      "Das Protokoll enthält nur Metadaten. Texte aus Anfragen und Antworten und erkannte Angaben " +
        "werden nicht gespeichert. Sie erscheinen deshalb hier nicht.",
    ),
  ).toBeVisible();
  await expect(page.getByText("Die Einträge werden geladen.")).toHaveCount(0);
  await expectBasicAccessibility(page, "Protokoll");
  await expectDomClean("Protokoll");
  await expectBrowserClean("Protokoll");
});

test("Schritt 8: Protokoll zeigt je Anfrage Entscheidung, Route und Version", async () => {
  needsScanner();
  const table = page.getByRole("table", { name: "Protokolleinträge, neueste zuerst" });
  // Two rows per sent request (start and end, same reference); previews leave no row.
  const rows = table.locator("tbody tr");
  await expect(rows).toHaveCount(2 * decidedChats.size);
  // The status cell holds the status word and, for an end row, the dispatch hint.
  const cells = await rows.evaluateAll((trs) =>
    trs.map((tr) => {
      const tds = Array.from(tr.querySelectorAll("td"));
      const status = tds[5];
      return [
        ...tds.slice(0, 5).map((td) => (td.textContent ?? "").trim()),
        (status?.firstChild?.textContent ?? "").trim(),
        (status?.querySelector(".field__hint")?.textContent ?? "").trim(),
      ];
    }),
  );
  /** Per reference: [status, decision, dispatch hint] of each row. */
  const references = new Map<string, Array<[string, string, string]>>();
  for (const [, decision, route, version, reference, status, hint] of cells) {
    expect(route, "Modellroute").toBe("demo");
    expect(version, "Richtlinienversion").toBe("Version 1");
    const key = reference ?? "";
    references.set(key, [...(references.get(key) ?? []), [status ?? "", decision ?? "", hint ?? ""]]);
  }
  expect([...references.keys()].sort()).toEqual([...decidedChats].sort());
  for (const pair of references.values()) {
    expect(pair).toHaveLength(2);
    const start = pair.find(([status]) => status === "Gestartet");
    const end = pair.find(([status]) => status === "Abgeschlossen" || status === "Gesperrt");
    expect(start, "Eintrag «Gestartet»").toBeDefined();
    expect(end, "Eintrag «Abgeschlossen» oder «Gesperrt»").toBeDefined();
    // At the start nothing is known about the provider call yet, so there is no dispatch hint.
    expect(start?.[2], "Versandhinweis beim Start").toBe("");
    if (end?.[0] === "Gesperrt") {
      // A block ends before any answer: the start row carries the decision, the end row none.
      // The end row is «Gesperrt», not «Fehlgeschlagen», so it shows «–» and not «Fehler».
      expect(start?.[1]).toBe("Gesperrt");
      expect(end[1]).toBe("–");
      expect(end[2], "Versandhinweis der Sperre").toBe("nicht übermittelt");
    } else {
      expect(end?.[2], "Versandhinweis des Abschlusses").toBe("übermittelt");
    }
  }
  await expect(table).toContainText("Gesperrt");
  await expect(table).toContainText("Geschwärzt");
  await expect(table).toContainText("Ersetzt");
  expect(findCanaries((await table.textContent()) ?? "", canaries())).toEqual([]);
  await shot(page, "09-protokoll");
});

test("Schritt 8: Lese-API sendet fehlende Angaben nicht als null", async () => {
  needsScanner();
  // gateway-d1.yaml: no AuditEvent property may be null, a field without a value is left out.
  // The console shows null like a missing field, so only the payload itself shows a regression.
  const response = await page.context().request.get("/api/v1/audit/events?stream=request&limit=100");
  expect(response.status()).toBe(200);
  const body = (await response.json()) as { data: Array<Record<string, unknown>> };
  expect(body.data).toHaveLength(2 * decidedChats.size);
  const nulls = body.data.flatMap((event) =>
    Object.keys(event)
      .filter((key) => event[key] === null)
      .map((key) => `${String(event.event_type)}.${key}`),
  );
  expect(nulls, "Felder mit null").toEqual([]);
  for (const event of body.data) {
    if (event.status === "started") {
      expect(Object.keys(event), "Start ohne Versandangabe").not.toContain("provider_dispatched");
    } else {
      expect(typeof event.provider_dispatched, "Versandangabe im Abschluss").toBe("boolean");
    }
  }
});

test("Schritt 8: Protokoll «Anmeldung und Verwaltung» zeigt die Anmeldung ohne Passwort", async () => {
  await openArea("Protokoll", "Protokoll");
  await page.getByLabel("Bereich", { exact: true }).selectOption({ label: "Anmeldung und Verwaltung" });
  const table = page.getByRole("table", { name: "Einträge zu Anmeldung und Verwaltung, neueste zuerst" });
  // The login of this run; «Angemeldet als …» in the header is outside the table.
  await expect(table.getByRole("cell", { name: "Angemeldet", exact: true }).first()).toBeVisible();
  const adminPassword = process.env.GW_E2E_ADMIN_PASSWORD ?? "";
  expect(adminPassword.length, "Admin-Passwort aus dem Testaufbau").toBeGreaterThanOrEqual(12);
  const pageText = await page.locator("body").innerText();
  expect(findCanaries(pageText, [{ label: "Admin-Passwort", value: adminPassword }])).toEqual([]);
  await expectDomClean("Protokoll, Anmeldung und Verwaltung");
});

test("Schritt 8: Übersicht nur mit zusammengefassten Zahlen", async () => {
  await openArea("Übersicht", "Übersicht");
  await expect(
    page.getByText(
      "Die Übersicht zeigt nur zusammengefasste Werte. Sie enthält keine Texte aus Anfragen oder " +
        "Antworten und keine Angaben zu einzelnen Personen.",
    ),
  ).toBeVisible();
  await expectBasicAccessibility(page, "Übersicht");
  await expectDomClean("Übersicht");
});

test("Über Gateway AI: Hersteller und Links, nichts von lelu.one geladen", async () => {
  const entry = page.getByRole("button", { name: "Über Gateway AI" });
  await entry.click();
  const about = page.getByRole("dialog", { name: "Über Gateway AI" });
  await expect(about).toContainText("Gateway AI von LeLu KLG");
  await expectLeluLinks(about);
  // The focus starts on «Schliessen», Escape closes the dialog and the focus returns.
  await expect(about.getByRole("button", { name: "Schliessen" })).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(about).toBeHidden();
  await expect(entry).toBeFocused();
  expect(requestUrls.filter((url) => url.includes("lelu.one")), "Anfragen an lelu.one").toEqual([]);
});

test("Abmeldung: Sitzung beendet, kein Wert im Browser und im DOM", async () => {
  await page.getByRole("button", { name: "Abmelden" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Anmelden bei Gateway AI");
  await expect(page.getByText("Sie sind abgemeldet. Der Verlauf ist gelöscht.")).toBeVisible();
  const me = await page.context().request.get("/api/v1/me");
  expect(me.status()).toBe(401);
  await expectDomClean("Abmeldung");
  await expectBrowserClean("Abmeldung");
  await shot(page, "10-abgemeldet");

  await page.goBack();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Anmelden bei Gateway AI");
  await expectDomClean("Abmeldung, zurück navigiert");
  await expectBrowserClean("Abmeldung, zurück navigiert");
  expect(pageErrors, "Skriptfehler in der Oberfläche").toEqual([]);
});
