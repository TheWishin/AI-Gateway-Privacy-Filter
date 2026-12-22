import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { expectNoTranslate } from "../../test/browserLeaks";
import { de } from "../../texts/de";
import { parseExpiry } from "./AccountKeys";
import { apiError, json, mockApi, renderRoute } from "../shared/testing";
import type { Handler } from "../shared/testing";

const ACCOUNT = {
  id: "00000000-0000-4000-8000-0000000000c1",
  name: "demo-app",
  scopes: ["chat:invoke"],
  model_aliases: [],
  status: "active",
  created_at: "2026-12-14T09:00:00Z",
};
const KEY = {
  id: "00000000-0000-4000-8000-0000000000b0",
  service_account_id: ACCOUNT.id,
  prefix: "gwk_old00000",
  created_at: "2026-12-01T09:00:00Z",
  expires_at: "2099-12-01T09:00:00Z",
  revoked_at: null,
};
// Assembled at runtime so no key-like literal sits in the repository.
const SECRET = "gwk_" + "demo0000" + "_" + "A".repeat(43);

function base(extra: Record<string, Handler> = {}): Record<string, Handler> {
  return {
    "GET /api/v1/service-accounts": () => json(200, { data: [ACCOUNT], next_cursor: null }),
    [`GET /api/v1/service-accounts/${ACCOUNT.id}/keys`]: () =>
      json(200, { data: [KEY], next_cursor: null }),
    ...extra,
  };
}

describe("parseExpiry", () => {
  it.each([
    ["1", 1],
    ["90", 90],
    ["365", 365],
    [" 30 ", 30],
  ])("accepts %s", (raw, expected) => expect(parseExpiry(raw)).toBe(expected));
  it.each(["0", "366", "-1", "1.5", "", "abc", "1e2", "0001"])("rejects %s", (raw) =>
    expect(parseExpiry(raw)).toBeNull(),
  );
});

describe("API keys", () => {
  it("lists key metadata only", async () => {
    mockApi(base());
    renderRoute("/keys");
    expect(await screen.findByText("gwk_old00000")).toBeTruthy();
    expect(screen.getByText(de.keys.status.active)).toBeTruthy();
    expect(screen.getByText("Servicekonto: demo-app")).toBeTruthy();
  });

  it("shows the secret once and drops it when the dialog closes", async () => {
    const user = userEvent.setup();
    const calls = mockApi({
      ...base(),
      [`POST /api/v1/service-accounts/${ACCOUNT.id}/keys`]: () =>
        json(201, {
          ...KEY,
          id: "00000000-0000-4000-8000-0000000000b1",
          prefix: "gwk_demo0000",
          secret: SECRET,
          expires_at: "2027-03-14T09:00:00Z",
        }),
    });
    const setItem = vi.spyOn(Storage.prototype, "setItem");
    renderRoute("/keys");
    await screen.findByText("gwk_old00000");
    await user.clear(screen.getByLabelText(de.keys.create.expiresLabel));
    await user.type(screen.getByLabelText(de.keys.create.expiresLabel), "30");
    await user.click(screen.getByRole("button", { name: de.keys.create.button }));

    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByDisplayValue(SECRET)).toBeTruthy();
    // LP-11: the secret is closed to the browser's page translation.
    expectNoTranslate(within(dialog).getByDisplayValue(SECRET));
    expect(within(dialog).getByText(de.keys.reveal.lead)).toBeTruthy();
    const post = calls.find((call) => call.method === "POST");
    expect(post?.body).toEqual({ expires_in_days: 30 });
    expect(post?.headers["X-CSRF-Token"]).toBeTruthy();

    // Copy puts the secret on the clipboard.
    await user.click(within(dialog).getByRole("button", { name: de.keys.reveal.copy }));
    expect(await navigator.clipboard.readText()).toBe(SECRET);
    expect(await within(dialog).findByText(new RegExp(de.keys.reveal.copied.slice(0, 20)))).toBeTruthy();

    // Closing needs the confirmation first.
    await user.click(within(dialog).getByRole("button", { name: de.keys.reveal.close }));
    expect(within(dialog).getByText(de.keys.reveal.confirmRequired)).toBeTruthy();
    expect(screen.getByDisplayValue(SECRET)).toBeTruthy();
    await user.click(within(dialog).getByRole("checkbox", { name: de.keys.reveal.confirm }));
    await user.click(within(dialog).getByRole("button", { name: de.keys.reveal.close }));

    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(screen.queryByDisplayValue(SECRET)).toBeNull();
    expect(document.body.textContent).not.toContain(SECRET);
    expect(setItem).not.toHaveBeenCalled();
    // The focus returns to the button that opened the dialog (in the window toolbar).
    const create = screen.getByRole("button", { name: de.keys.create.button });
    expect(create.closest(".app-toolbar")).not.toBeNull();
    await waitFor(() => expect(document.activeElement).toBe(create));
  });

  it("gives every key its own, unconfirmed dialog", async () => {
    const user = userEvent.setup();
    const secrets = ["1", "2"].map((n) => "gwk_" + `demo000${n}` + "_" + n.repeat(43));
    let count = 0;
    mockApi({
      ...base(),
      [`POST /api/v1/service-accounts/${ACCOUNT.id}/keys`]: () => {
        const secret = secrets[count] ?? "";
        count += 1;
        return json(201, {
          ...KEY,
          id: `00000000-0000-4000-8000-0000000000c${count + 1}`,
          prefix: secret.slice(0, 12),
          secret,
        });
      },
    });
    renderRoute("/keys");
    await screen.findByText("gwk_old00000");
    const create = screen.getByRole("button", { name: de.keys.create.button });
    const confirmation = () => screen.getByRole<HTMLInputElement>("checkbox", { name: de.keys.reveal.confirm });
    await user.click(create);
    await screen.findByDisplayValue(secrets[0] ?? "");
    await user.click(confirmation());
    // In jsdom the page behind the dialog is not inert, so the second key can come at once.
    await user.click(create);
    await screen.findByDisplayValue(secrets[1] ?? "");
    expect(screen.queryByDisplayValue(secrets[0] ?? "")).toBeNull();
    expect(confirmation().checked).toBe(false);
  });

  it("rejects an expiry outside 1 to 365 without calling the server", async () => {
    const user = userEvent.setup();
    const calls = mockApi(base());
    renderRoute("/keys");
    await screen.findByText("gwk_old00000");
    await user.clear(screen.getByLabelText(de.keys.create.expiresLabel));
    await user.type(screen.getByLabelText(de.keys.create.expiresLabel), "366");
    await user.click(screen.getByRole("button", { name: de.keys.create.button }));
    expect(await screen.findByText(/ganze Zahl von 1 bis 365/)).toBeTruthy();
    expect(calls.some((call) => call.method === "POST")).toBe(false);
  });

  it("revokes only after confirmation", async () => {
    const user = userEvent.setup();
    const calls = mockApi({
      ...base(),
      [`DELETE /api/v1/keys/${KEY.id}`]: () => json(204, null),
    });
    renderRoute("/keys");
    await user.click(await screen.findByRole("button", { name: /gwk_old00000 widerrufen/ }));
    expect(calls.some((call) => call.method === "DELETE")).toBe(false);
    const dialog = await screen.findByRole("dialog");
    await user.click(within(dialog).getByRole("button", { name: de.keys.revoke.confirm }));
    expect(await screen.findByText(de.keys.revoke.done)).toBeTruthy();
    expect(calls.find((call) => call.method === "DELETE")?.headers["X-CSRF-Token"]).toBeTruthy();
  });

  it("cancelling the revocation changes nothing", async () => {
    const user = userEvent.setup();
    const calls = mockApi(base());
    renderRoute("/keys");
    const revoke = await screen.findByRole("button", { name: /gwk_old00000 widerrufen/ });
    await user.click(revoke);
    await user.click(within(await screen.findByRole("dialog")).getByRole("button", { name: de.common.button.cancel }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(calls.some((call) => call.method === "DELETE")).toBe(false);
    // Focus return after the dialog closed (D1-15-C04).
    await waitFor(() => expect(document.activeElement).toBe(revoke));
  });

  it("shows an empty state without service accounts", async () => {
    mockApi({ "GET /api/v1/service-accounts": () => json(200, { data: [], next_cursor: null }) });
    renderRoute("/keys");
    expect(await screen.findByText(de.keys.emptyTitle)).toBeTruthy();
  });

  it("shows the empty hint for an account without keys", async () => {
    mockApi({
      ...base(),
      [`GET /api/v1/service-accounts/${ACCOUNT.id}/keys`]: () => json(200, { data: [], next_cursor: null }),
    });
    renderRoute("/keys");
    expect(await screen.findByText(de.keys.emptyBody)).toBeTruthy();
  });

  it("shows an error state on 500 and expires the session on 401", async () => {
    mockApi({ "GET /api/v1/service-accounts": () => apiError(500, "INTERNAL_ERROR") });
    renderRoute("/keys");
    expect((await screen.findByRole("alert")).textContent).toContain(de.keys.loadFailed);
  });

  it("expires the session on 401", async () => {
    mockApi({ "GET /api/v1/service-accounts": () => apiError(401, "UNAUTHENTICATED") });
    renderRoute("/keys");
    await waitFor(() => expect(screen.getByText(de.login.sessionExpired)).toBeTruthy());
  });

  it("marks revoked and expired keys without an action", async () => {
    mockApi({
      ...base(),
      [`GET /api/v1/service-accounts/${ACCOUNT.id}/keys`]: () =>
        json(200, {
          data: [
            { ...KEY, id: "00000000-0000-4000-8000-0000000000b2", prefix: "gwk_rev00000", revoked_at: "2026-12-10T09:00:00Z" },
            { ...KEY, id: "00000000-0000-4000-8000-0000000000b3", prefix: "gwk_exp00000", expires_at: "2020-01-01T00:00:00Z" },
          ],
          next_cursor: null,
        }),
    });
    renderRoute("/keys");
    await screen.findByText("gwk_rev00000");
    const badges = [...document.querySelectorAll(".badge")].map((node) => node.textContent);
    expect(badges).toContain(de.keys.status.revoked);
    expect(badges).toContain(de.keys.status.expired);
    expect(screen.queryByRole("button", { name: /gwk_rev00000 widerrufen/ })).toBeNull();
    expect(screen.getByRole("button", { name: /gwk_exp00000 widerrufen/ })).toBeTruthy();
  });
});
