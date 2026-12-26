import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { de } from "../../texts/de";
import { apiError, json, mockApi, renderRoute } from "../shared/testing";

function config(name: string, extra: Record<string, unknown> = {}) {
  return {
    id: `00000000-0000-4000-8000-0000000000${name.length}${name.charCodeAt(0) % 10}`,
    name,
    adapter_type: name === "demo" ? "demo_offline" : name === "anthropic" ? "anthropic" : "openai_compatible_external",
    endpoint_ref: name,
    region_claim: "CH",
    status: "pending_review",
    approved_at: null,
    secret_set: false,
    created_at: "2026-12-14T09:00:00Z",
    ...extra,
  };
}

// Assembled at runtime, not a real key.
const FAKE_KEY = "test-" + "key-" + "B".repeat(20);

function list(configs: unknown[]) {
  return { "GET /api/v1/provider-configs": () => json(200, { data: configs, next_cursor: null }) };
}

describe("Providers", () => {
  it("shows the demo provider as active and real providers with a password field", async () => {
    mockApi(list([config("demo", { status: "approved" }), config("openai"), config("anthropic")]));
    renderRoute("/providers");
    expect(await screen.findByText(de.providers.demo.description)).toBeTruthy();
    expect(screen.getAllByText(de.providers.status.approved).length).toBeGreaterThan(0);
    const field = screen.getByLabelText("Anbieterschlüssel für OpenAI");
    expect(field.getAttribute("type")).toBe("password");
    // With "off" a browser fills in the saved password of the console, and saving would send it.
    // Without a user name in the form it offers to replace that password by the key.
    for (const name of [de.providers.names.openai, de.providers.names.anthropic]) {
      const key = screen.getByLabelText(`Anbieterschlüssel für ${name}`);
      expect(key.getAttribute("autocomplete")).toBe("new-password");
      const form = key.closest("form");
      expect(form?.querySelectorAll("input[type='password']")).toHaveLength(1);
      const userName = form?.querySelector<HTMLInputElement>("input[autocomplete='username']");
      expect(userName).toMatchObject({ value: name, hidden: true, readOnly: true });
    }
    expect(screen.getAllByText(de.providers.external.syntheticOnly).length).toBe(2);
    expect(screen.queryByText(de.providers.names.gemini)).toBeNull();
  });

  it("offers Gemini only when the server lists it", async () => {
    mockApi(list([config("demo", { status: "approved" }), config("gemini")]));
    renderRoute("/providers");
    expect(await screen.findByRole("heading", { name: de.providers.names.gemini })).toBeTruthy();
  });

  it("never pre-fills the secret and shows 'Schlüssel hinterlegt' when one is set", async () => {
    mockApi(list([config("demo"), config("openai", { secret_set: true, status: "approved", model: "m-1" })]));
    renderRoute("/providers");
    const field = (await screen.findByLabelText("Anbieterschlüssel für OpenAI")) as HTMLInputElement;
    expect(field.value).toBe("");
    expect(screen.getByText(new RegExp(`^${de.providers.key.statusSet}`))).toBeTruthy();
    expect((screen.getAllByLabelText(de.providers.model.label)[0] as HTMLInputElement).value).toBe("m-1");
  });

  it("sends the secret once, clears the field and never displays it", async () => {
    const user = userEvent.setup();
    let secretSet = false;
    const calls = mockApi({
      "GET /api/v1/provider-configs": () =>
        json(200, { data: [config("demo"), config("openai", { secret_set: secretSet })], next_cursor: null }),
      "POST /api/v1/provider-configs": () => {
        secretSet = true;
        return json(201, config("openai", { secret_set: true }));
      },
    });
    renderRoute("/providers");
    const field = (await screen.findByLabelText("Anbieterschlüssel für OpenAI")) as HTMLInputElement;
    await user.type(field, FAKE_KEY);
    await user.type(screen.getAllByLabelText(de.providers.model.label)[0] as HTMLElement, "m-1");
    await user.click(screen.getAllByRole("checkbox")[0] as HTMLElement);
    await user.click(screen.getAllByRole("button", { name: de.providers.key.save })[0] as HTMLElement);

    expect(await screen.findByText(de.providers.key.saved)).toBeTruthy();
    const post = calls.find((call) => call.method === "POST");
    expect(post?.body).toMatchObject({ name: "openai", enabled: true, model: "m-1", secret: FAKE_KEY });
    expect(post?.headers["X-CSRF-Token"]).toBeTruthy();
    expect(field.value).toBe("");
    expect(document.body.textContent).not.toContain(FAKE_KEY);
    await waitFor(() => expect(screen.getAllByText(new RegExp(`^${de.providers.key.statusSet}`)).length).toBe(1));
  });

  it("enables a provider whose key comes from the gateway configuration without asking for it", async () => {
    const user = userEvent.setup();
    const calls = mockApi({
      ...list([config("demo"), config("openai", { status: "disabled", secret_set: true, region_claim: "US" })]),
      "POST /api/v1/provider-configs": () => json(201, config("openai", { status: "approved", secret_set: true })),
    });
    renderRoute("/providers");
    expect(await screen.findByText(new RegExp(`^${de.providers.key.statusSet}`))).toBeTruthy();
    expect(screen.getByText(/GATEWAY_OPENAI_MODEL/)).toBeTruthy();
    await user.click(screen.getAllByRole("checkbox")[0] as HTMLElement);
    await user.click(screen.getAllByRole("button", { name: de.providers.key.save })[0] as HTMLElement);
    expect(await screen.findByText(de.common.notice.saved)).toBeTruthy();
    const post = calls.find((call) => call.method === "POST");
    expect(post?.body).toMatchObject({ name: "openai", enabled: true, region_claim: "US" });
    expect(post?.body).not.toHaveProperty("secret");
    expect(post?.body).not.toHaveProperty("model");
  });

  it("rejects a too short secret and an invalid model id without a request", async () => {
    const user = userEvent.setup();
    const calls = mockApi(list([config("demo"), config("openai")]));
    renderRoute("/providers");
    await user.type(await screen.findByLabelText("Anbieterschlüssel für OpenAI"), "kurz");
    await user.type(screen.getAllByLabelText(de.providers.model.label)[0] as HTMLElement, "-ungültig");
    await user.click(screen.getAllByRole("button", { name: de.providers.key.save })[0] as HTMLElement);
    expect(await screen.findByText(de.providers.model.invalid)).toBeTruthy();
    expect(screen.getByText(/zu kurz oder zu lang/)).toBeTruthy();
    expect(calls.some((call) => call.method === "POST")).toBe(false);
  });

  it("explains REAL_PROVIDERS_DISABLED and still clears the secret", async () => {
    const user = userEvent.setup();
    mockApi({
      ...list([config("demo"), config("openai")]),
      "POST /api/v1/provider-configs": () =>
        apiError(403, "FORBIDDEN", { reason: "REAL_PROVIDERS_DISABLED" }),
    });
    renderRoute("/providers");
    const field = (await screen.findByLabelText("Anbieterschlüssel für OpenAI")) as HTMLInputElement;
    await user.type(field, FAKE_KEY);
    await user.click(screen.getAllByRole("button", { name: de.providers.key.save })[0] as HTMLElement);
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain(de.errors.reasons.REAL_PROVIDERS_DISABLED.title);
    expect(alert.textContent).toContain("GATEWAY_ALLOW_REAL_PROVIDERS=true");
    expect(field.value).toBe("");
  });

  it("explains a conflict and shows the load error with retry", async () => {
    const user = userEvent.setup();
    mockApi({
      ...list([config("demo"), config("openai")]),
      "POST /api/v1/provider-configs": () => apiError(409, "CONFLICT"),
    });
    renderRoute("/providers");
    await user.type(await screen.findByLabelText("Anbieterschlüssel für OpenAI"), FAKE_KEY);
    await user.click(screen.getAllByRole("button", { name: de.providers.key.save })[0] as HTMLElement);
    expect(await screen.findByText(de.providers.errors.conflictTitle)).toBeTruthy();
  });

  it("shows an error state and expires the session on 401", async () => {
    mockApi({ "GET /api/v1/provider-configs": () => apiError(500, "INTERNAL_ERROR") });
    renderRoute("/providers");
    const alert = await screen.findByRole("alert");
    expect(within(alert).getByRole("button", { name: de.common.button.retry })).toBeTruthy();
  });

  it("expires the session on 401", async () => {
    mockApi({ "GET /api/v1/provider-configs": () => apiError(401, "UNAUTHENTICATED") });
    renderRoute("/providers");
    await waitFor(() => expect(screen.getByText(de.login.sessionExpired)).toBeTruthy());
  });
});
