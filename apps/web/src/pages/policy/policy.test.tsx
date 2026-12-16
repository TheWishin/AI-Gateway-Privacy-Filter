import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { expectGuardedField, expectNoTranslate } from "../../test/browserLeaks";
import { de } from "../../texts/de";
import { apiError, json, mockApi, renderRoute } from "../shared/testing";
import type { Call } from "../shared/testing";

const ENTITIES = [
  ["SECRET", "block"],
  ["HIGH_RISK", "block"],
  ["CH_AHV", "block"],
  ["IBAN", "redact"],
  ["PAYMENT_CARD", "redact"],
  ["EMAIL", "pseudonymize"],
  ["PHONE", "pseudonymize"],
  ["ADDRESS", "pseudonymize"],
  ["IP_ADDRESS", "pseudonymize"],
  ["PERSON", "pseudonymize"],
  ["CONFIDENTIAL", "block"],
] as const;

const DEFINITION = {
  schema_version: 2,
  mode: "enforce",
  route: "external-approved",
  supported_languages: ["de", "en"],
  unknown_language: "block",
  rules: ENTITIES.map(([entity, action]) => ({ entity, action, threshold: 0.4 })),
  custom_terms: ["Nordlicht"],
  uncertain: "block",
  unknown_content: "block",
  output_mode: "enforce",
};

function summary(id: string, version: number, status: string) {
  return {
    id,
    version,
    status,
    route: "external-approved",
    digest: "a".repeat(64),
    created_at: "2026-12-14T09:00:00Z",
    created_by: "act_demo0001",
    activated_at: status === "active" ? "2026-12-14T09:05:00Z" : null,
    approved_by: null,
  };
}

const A3 = "00000000-0000-4000-8000-000000000003";
const A4 = "00000000-0000-4000-8000-000000000004";

function policy(id: string, version: number, status: string, definition = DEFINITION) {
  return { ...summary(id, version, status), definition, relaxes_active_policy: status === "active" ? null : false };
}

function server(opts: { onPost?: (call: Call) => Response } = {}) {
  let activeId = A3;
  const versions = () => [
    ...(activeId === A4 ? [summary(A4, 4, "active")] : [summary(A4, 4, "draft")]),
    summary(A3, 3, activeId === A3 ? "active" : "superseded"),
  ];
  return {
    "GET /api/v1/policies": () =>
      json(200, {
        data: versions(),
        next_cursor: null,
      }),
    [`GET /api/v1/policies/${A3}`]: () => json(200, policy(A3, 3, "active"), { ETag: '"e3"' }),
    [`GET /api/v1/policies/${A4}`]: () => json(200, policy(A4, 4, "draft"), { ETag: '"e4"' }),
    "POST /api/v1/policies": opts.onPost ?? (() => json(201, policy(A4, 4, "draft"), { ETag: '"e4"' })),
    [`POST /api/v1/policies/${A4}/activate`]: () => {
      activeId = A4;
      return json(200, {
        policy_id: A4,
        version: 4,
        route: "external-approved",
        active_from: "2026-12-14T10:00:00Z",
        approved_by: "act_demo0001",
        relaxation: false,
        replaced_policy_id: A3,
      });
    },
  };
}

describe("Policy", () => {
  it("shows the active version with locked platform-minimum rows and editable others", async () => {
    mockApi(server());
    renderRoute("/policy");
    await screen.findByText(de.policy.classes.title, { selector: "caption" });
    // Locked: no select for SECRET, HIGH_RISK, CH_AHV; a select for the other eight.
    expect(screen.queryByLabelText("Aktion für Zugangsdaten")).toBeNull();
    expect(screen.queryByLabelText("Aktion für AHV-Nummer")).toBeNull();
    expect(screen.queryByLabelText("Aktion für Besonders schützenswerte Angabe")).toBeNull();
    expect(screen.getByLabelText("Aktion für IBAN")).toBeTruthy();
    expect(screen.getAllByRole("combobox").length).toBe(8);
    expect(screen.getAllByText(de.policy.minimum.label).length).toBe(4); // banner + 3 rows
    expect(screen.getByText("Aktive Version: 3")).toBeTruthy();
    expect(screen.getByText(de.policy.demoNote)).toBeTruthy();
  });

  it("saves a new version, then activates it as a separate confirmed step", async () => {
    const user = userEvent.setup();
    const calls = mockApi(server());
    renderRoute("/policy");
    await user.selectOptions(await screen.findByLabelText("Aktion für IBAN"), "block");
    await user.type(screen.getByLabelText(de.policy.terms.fieldLabel), "Eisberg");
    await user.click(screen.getByRole("button", { name: de.policy.terms.add }));
    await user.click(screen.getByRole("button", { name: de.policy.draft.save }));

    expect(await screen.findByText(/Version 4 ist gespeichert/)).toBeTruthy();
    const post = calls.find((c) => c.method === "POST" && c.path === "/api/v1/policies");
    const sent = post?.body as { definition: typeof DEFINITION };
    expect(sent.definition.rules.find((r) => r.entity === "IBAN")?.action).toBe("block");
    expect(sent.definition.custom_terms).toEqual(["Nordlicht", "Eisberg"]);
    expect(post?.headers["X-CSRF-Token"]).toBeTruthy();
    // Saving alone never activates.
    expect(calls.some((c) => c.path.endsWith("/activate"))).toBe(false);

    await user.click(screen.getByRole("button", { name: de.policy.versions.activate }));
    const dialog = await screen.findByRole("dialog");
    expect(within(dialog).getByText("Version 4 aktivieren?")).toBeTruthy();
    expect(calls.some((c) => c.path.endsWith("/activate"))).toBe(false);
    await user.click(within(dialog).getByRole("button", { name: de.policy.versions.activate }));

    expect(await screen.findByText(/Version 4 ist aktiv/)).toBeTruthy();
    const activate = calls.find((c) => c.path.endsWith("/activate"));
    expect(activate?.method).toBe("POST");
    expect(activate?.headers["If-Match"]).toBe('"e4"');
    expect(activate?.headers["X-CSRF-Token"]).toBeTruthy();
    await waitFor(() => expect(screen.getByText("Aktive Version: 4")).toBeTruthy());
  });

  it("activates an older or draft version from the version list only after confirmation", async () => {
    const user = userEvent.setup();
    const calls = mockApi(server());
    renderRoute("/policy");
    await user.click(await screen.findByRole("button", { name: "Version 4 aktivieren" }));
    await user.click(within(await screen.findByRole("dialog")).getByRole("button", { name: de.common.button.cancel }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(calls.some((c) => c.path.endsWith("/activate"))).toBe(false);
  });

  it("does not save when nothing changed", async () => {
    const user = userEvent.setup();
    const calls = mockApi(server());
    renderRoute("/policy");
    await user.click(await screen.findByRole("button", { name: de.policy.draft.save }));
    expect((await screen.findByRole("alert")).textContent).toContain("entspricht der aktiven Version 3");
    expect(calls.some((c) => c.method === "POST")).toBe(false);
  });

  it("marks relaxed settings", async () => {
    const user = userEvent.setup();
    mockApi(server());
    renderRoute("/policy");
    await user.selectOptions(await screen.findByLabelText("Aktion für Personenname"), "allow");
    expect(screen.getByText(/lockert 1 Einstellung/)).toBeTruthy();
    expect(screen.getByText(de.policy.change.relaxed)).toBeTruthy();
  });

  it("rejects duplicate, short and overlong terms client-side and enforces the limit of 50", async () => {
    const user = userEvent.setup();
    mockApi(server());
    renderRoute("/policy");
    const field = await screen.findByLabelText(de.policy.terms.fieldLabel);
    const add = screen.getByRole("button", { name: de.policy.terms.add });
    await user.type(field, "nordlicht");
    await user.click(add);
    expect(await screen.findByText(de.policy.terms.errorDuplicate)).toBeTruthy();
    await user.clear(field);
    await user.type(field, "a");
    await user.click(add);
    expect(screen.getByText(/zu kurz/)).toBeTruthy();
    await user.clear(field);
    await user.click(add);
    expect(screen.getByText(de.policy.terms.errorEmpty)).toBeTruthy();
    await user.clear(field);
    await user.type(field, "x".repeat(65));
    await user.click(add);
    expect(screen.getByText(/zu lang/)).toBeTruthy();
    expect(screen.getAllByRole("listitem").some((li) => li.textContent?.includes("x".repeat(65)))).toBe(false);
  });

  it("stops at 50 terms", async () => {
    const user = userEvent.setup();
    const many = { ...DEFINITION, custom_terms: Array.from({ length: 50 }, (_, i) => `begriff-${i}`) };
    mockApi({
      ...server(),
      [`GET /api/v1/policies/${A3}`]: () => json(200, policy(A3, 3, "active", many)),
    });
    renderRoute("/policy");
    await user.type(await screen.findByLabelText(de.policy.terms.fieldLabel), "einer-zu-viel");
    await user.click(screen.getByRole("button", { name: de.policy.terms.add }));
    expect(await screen.findByText(/höchstens 50 eigene Begriffe/)).toBeTruthy();
  });

  it("removes a term", async () => {
    const user = userEvent.setup();
    mockApi(server());
    renderRoute("/policy");
    await user.click(await screen.findByRole("button", { name: "Begriff Nordlicht entfernen" }));
    expect(screen.getByText(de.policy.terms.empty)).toBeTruthy();
  });

  it("keeps custom terms away from translation, spell check, writing suggestions and autofill (LP-11)", async () => {
    mockApi(server());
    renderRoute("/policy");
    expectGuardedField(await screen.findByLabelText(de.policy.terms.fieldLabel));
    const list = screen.getByRole("list", { name: de.policy.terms.listLabel });
    expectNoTranslate(list);
    // Inherited by the term and by the remove button, whose label names the term.
    expect(within(list).getByText("Nordlicht").translate).toBe(false);
    expect(within(list).getByRole("button", { name: "Begriff Nordlicht entfernen" }).translate).toBe(false);
  });

  it("maps a server error pointer to the field without echoing values", async () => {
    const user = userEvent.setup();
    mockApi(
      server({
        onPost: () =>
          apiError(400, "INVALID_REQUEST", { reason: "INVALID_VALUE", param: "/definition/custom_terms/0" }),
      }),
    );
    renderRoute("/policy");
    await user.selectOptions(await screen.findByLabelText("Aktion für IBAN"), "block");
    await user.click(screen.getByRole("button", { name: de.policy.draft.save }));
    expect(await screen.findByText(de.policy.errors.termInvalid)).toBeTruthy();
    expect(screen.getByText(de.policy.errors.saveSummary)).toBeTruthy();
    expect(document.body.textContent).not.toContain("Text des Servers");
    // The draft stays in place.
    expect((screen.getByLabelText("Aktion für IBAN") as HTMLSelectElement).value).toBe("block");
  });

  it("maps a rule pointer to the entity row", async () => {
    const user = userEvent.setup();
    mockApi(
      server({
        onPost: () =>
          apiError(400, "INVALID_REQUEST", { reason: "INVALID_VALUE", param: "/definition/rules/3/action" }),
      }),
    );
    renderRoute("/policy");
    await user.selectOptions(await screen.findByLabelText("Aktion für IBAN"), "allow");
    await user.click(screen.getByRole("button", { name: de.policy.draft.save }));
    const select = await screen.findByLabelText("Aktion für IBAN");
    await waitFor(() => expect(select.getAttribute("aria-invalid")).toBe("true"));
    expect(screen.getByText(de.policy.errors.fieldInvalid)).toBeTruthy();
  });

  it("restores 'Sperren' on a platform-minimum violation reported by the server", async () => {
    const user = userEvent.setup();
    mockApi(
      server({
        onPost: () =>
          apiError(400, "INVALID_REQUEST", {
            reason: "PLATFORM_MINIMUM_VIOLATION",
            param: "/definition/rules/9/action",
          }),
      }),
    );
    renderRoute("/policy");
    await user.selectOptions(await screen.findByLabelText("Aktion für Personenname"), "allow");
    await user.click(screen.getByRole("button", { name: de.policy.draft.save }));
    expect(await screen.findByText(/Für Personenname gilt die Mindestregel/)).toBeTruthy();
    expect((screen.getByLabelText("Aktion für Personenname") as HTMLSelectElement).value).toBe("block");
  });

  it("explains a refused activation", async () => {
    const user = userEvent.setup();
    mockApi({
      ...server(),
      [`POST /api/v1/policies/${A4}/activate`]: () => apiError(412, "PRECONDITION_FAILED"),
    });
    renderRoute("/policy");
    await user.click(await screen.findByRole("button", { name: "Version 4 aktivieren" }));
    await user.click(within(await screen.findByRole("dialog")).getByRole("button", { name: de.policy.versions.activate }));
    expect(await screen.findByText(/Version 4 wurde nicht aktiviert/)).toBeTruthy();
  });

  it("shows a hint without an active policy and still lists versions", async () => {
    mockApi({
      "GET /api/v1/policies": () => json(200, { data: [summary(A4, 4, "draft")], next_cursor: null }),
    });
    renderRoute("/policy");
    expect(await screen.findByText(de.policy.noActive)).toBeTruthy();
    expect(screen.getByText("Version 4")).toBeTruthy();
  });

  it("shows error state with retry, and ends the session on 401", async () => {
    mockApi({ "GET /api/v1/policies": () => apiError(500, "INTERNAL_ERROR") });
    renderRoute("/policy");
    const alert = await screen.findByRole("alert");
    expect(within(alert).getByRole("button", { name: de.common.button.retry })).toBeTruthy();
  });

  it("ends the session on 401", async () => {
    mockApi({ "GET /api/v1/policies": () => apiError(401, "UNAUTHENTICATED") });
    renderRoute("/policy");
    await waitFor(() => expect(screen.getByText(de.login.sessionExpired)).toBeTruthy());
  });
});
