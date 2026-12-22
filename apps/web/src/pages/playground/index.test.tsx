import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { SessionProvider, useSession } from "../../session";
import { expectGuardedField, expectNoTranslate } from "../../test/browserLeaks";
import { de } from "../../texts/de";
import { fmt } from "../../texts/format";
import PlaygroundPage from "./index";

const t = de.playground;

type Handler = (body: unknown) => Response;

function json(status: number, body: unknown, headers: Record<string, string> = {}): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json", "X-Request-Id": "req_hdr00001", ...headers },
  });
}

function errorBody(code: string, extra: Record<string, unknown> = {}) {
  return { error: { code, message: "x", request_id: "req_err00001", ...extra } };
}

const ME = {
  actor_type: "user",
  memberships: [],
  active_tenant_id: null,
  permissions: [],
  csrf_token: "csrf-test-token-0000000000000000000000",
};
const MODELS = {
  object: "list",
  data: [{ id: "demo-model", object: "model", created: 1, owned_by: "gateway", route_kind: "local" }],
};

let handlers: Record<string, Handler>;
let calls: Array<{ path: string; body: unknown; method: string }>;

function Probe() {
  const { status } = useSession();
  return <p data-testid="session">{status}</p>;
}

function installFetch() {
  calls = [];
  vi.spyOn(globalThis, "fetch").mockImplementation((input, init) => {
    const path = String(input);
    const body = typeof init?.body === "string" ? (JSON.parse(init.body) as unknown) : undefined;
    calls.push({ path, body, method: init?.method ?? "GET" });
    const handler = handlers[path];
    return Promise.resolve(handler !== undefined ? handler(body) : json(404, errorBody("NOT_FOUND")));
  });
}

async function renderPage(firstOption = "demo-model") {
  render(
    <SessionProvider>
      <Probe />
      <PlaygroundPage />
    </SessionProvider>,
  );
  await screen.findByRole("option", { name: firstOption });
}

const previewOk = {
  decision: "pseudonymize",
  category_counts: { PERSON: 1, CONTACT: 1 },
  transformed_text: "Hallo [PERSON_1], schreibe an [EMAIL_1] und [REDACTED].",
  detector: "heuristic",
};
const chatOk = {
  id: "req_chat0001",
  object: "chat.completion",
  created: 1,
  model: "demo-model",
  choices: [
    {
      index: 0,
      finish_reason: "stop",
      message: { role: "assistant", content: "Antwort an [PERSON_1] <script>alert(1)</script> [UNBEKANNT]" },
    },
  ],
  privacy: {
    decision: "pseudonymize",
    input: { decision: "pseudonymize", category_counts: { PERSON: 1 } },
    output: { decision: "allow", category_counts: {} },
  },
};

beforeEach(() => {
  handlers = {
    "/api/v1/me": () => json(200, ME),
    "/v1/models": () => json(200, MODELS),
    "/api/v1/privacy/preview": () => json(200, previewOk),
    "/v1/chat/completions": () => json(200, chatOk),
  };
  installFetch();
});

afterEach(() => {
  vi.restoreAllMocks();
});

async function typeText(value: string) {
  const user = userEvent.setup();
  await user.type(screen.getByLabelText(t.input.label), value);
  return user;
}

describe("Playground preview", () => {
  it("shows the decision, the labelled category list and highlighted placeholders", async () => {
    await renderPage();
    const user = await typeText("Anna Muster");
    await user.click(screen.getByRole("button", { name: t.actions.preview }));
    const sent = await screen.findByTestId("sent-text");
    expect(within(sent).getByText("[PERSON_1]").className).toContain("ph");
    expect(within(sent).getByText("[REDACTED]").className).toContain("ph--redacted");
    expect(screen.getByText(de.decisions.PSEUDONYMIZE.status).className).toContain(
      "badge--pseudonymize",
    );
    // Two visual columns, read as "Name: count" (the colon is visually hidden).
    const categories = screen.getByRole("list", { name: t.preview.categoriesTitle });
    expect(within(categories).getAllByRole("listitem").map((item) => item.textContent)).toEqual([
      `${de.categories.CONTACT.label}: 1`,
      `${de.categories.PERSON.label}: 1`,
    ]);
    expect(screen.getByText(de.placeholders.explainButton)).toBeTruthy();
    expect(screen.getByText(t.preview.recheck)).toBeTruthy();
    const call = calls.find((c) => c.path === "/api/v1/privacy/preview");
    expect(call?.body).toEqual({ model: "demo-model", text: "Anna Muster" });
    expect(calls.some((c) => c.path === "/v1/chat/completions")).toBe(false);
  });

  it("shows a block decision without transformed text and keeps send unavailable", async () => {
    handlers["/api/v1/privacy/preview"] = () =>
      json(200, { decision: "block", category_counts: { CH_ID: 1 } });
    await renderPage();
    const user = await typeText("erfundene Nummer");
    await user.click(screen.getByRole("button", { name: t.actions.preview }));
    expect(await screen.findByText(de.decisions.BLOCK.status)).toBeTruthy();
    expect(screen.queryByTestId("sent-text")).toBeNull();
    const send = screen.getByRole("button", { name: t.actions.send });
    expect(send.getAttribute("aria-disabled")).toBe("true");
    await user.click(send);
    expect(calls.some((c) => c.path === "/v1/chat/completions")).toBe(false);
  });

  it("invalidates the preview when the text is edited", async () => {
    await renderPage();
    const user = await typeText("Anna");
    await user.click(screen.getByRole("button", { name: t.actions.preview }));
    await screen.findByTestId("sent-text");
    await user.type(screen.getByLabelText(t.input.label), "x");
    expect(screen.queryByTestId("sent-text")).toBeNull();
    expect(screen.getByText(t.preview.staleText)).toBeTruthy();
  });

  it("requires text before checking", async () => {
    await renderPage();
    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: t.actions.preview }));
    expect((await screen.findByRole("alert")).textContent).toBe(t.input.empty);
    expect(calls.some((c) => c.path === "/api/v1/privacy/preview")).toBe(false);
  });
});

describe("Playground send", () => {
  it("sends the original text with history and renders the answer as text", async () => {
    await renderPage();
    const user = await typeText("Anna Muster");
    await user.click(screen.getByRole("button", { name: t.actions.preview }));
    await screen.findByTestId("sent-text");
    await user.click(screen.getByRole("button", { name: t.actions.send }));
    expect(await screen.findByText(/<script>alert\(1\)<\/script>/)).toBeTruthy();
    expect(document.querySelector("script")).toBeNull();
    expect(document.querySelector("main a, .page a")).toBeNull();
    const chat = calls.filter((c) => c.path === "/v1/chat/completions");
    expect(chat[0]?.body).toEqual({
      model: "demo-model",
      messages: [{ role: "user", content: "Anna Muster" }],
      stream: false,
    });
    // Privacy summary of both stages and the unknown placeholder explanation.
    expect(screen.getByText(t.summary.title)).toBeTruthy();
    expect(screen.getByText(de.decisions.ALLOW.status).className).toContain("badge--allow");
    expect(screen.getAllByText(de.placeholders.explainButton).length).toBeGreaterThan(0);

    // Second turn carries the in-memory history.
    await user.type(screen.getByLabelText(t.input.label), "Weiter");
    await user.click(screen.getByRole("button", { name: t.actions.send }));
    await waitFor(() => expect(calls.filter((c) => c.path === "/v1/chat/completions")).toHaveLength(2));
    const second = calls.filter((c) => c.path === "/v1/chat/completions")[1]?.body as {
      messages: Array<{ role: string }>;
    };
    expect(second.messages.map((m) => m.role)).toEqual(["user", "assistant", "user"]);
  });

  it("marks an answer that reached the length limit right below the answer", async () => {
    handlers["/v1/chat/completions"] = () =>
      json(200, {
        ...chatOk,
        choices: [
          { index: 0, finish_reason: "length", message: { role: "assistant", content: "Antwort bis zum" } },
        ],
      });
    await renderPage();
    const user = await typeText("Hallo");
    await user.click(screen.getByRole("button", { name: t.actions.send }));
    const answer = await screen.findByText("Antwort bis zum");
    const item = answer.closest("li") as HTMLElement;
    const note = within(item).getByRole("note");
    expect(note.textContent).toBe(t.response.truncated);
    expect(answer.nextElementSibling).toBe(note);
    expect(screen.getAllByText(t.response.truncated)).toHaveLength(1);

    // The mark stays with its answer and never reaches the gateway; a complete answer has none.
    handlers["/v1/chat/completions"] = () => json(200, chatOk);
    await user.type(screen.getByLabelText(t.input.label), "Weiter");
    await user.click(screen.getByRole("button", { name: t.actions.send }));
    await screen.findByText(/<script>alert\(1\)<\/script>/);
    expect(screen.getAllByText(t.response.truncated)).toHaveLength(1);
    expect(within(item).getByRole("note").textContent).toBe(t.response.truncated);
    const second = calls.filter((c) => c.path === "/v1/chat/completions")[1]?.body as {
      messages: unknown[];
    };
    expect(second.messages).toEqual([
      { role: "user", content: "Hallo" },
      { role: "assistant", content: "Antwort bis zum" },
      { role: "user", content: "Weiter" },
    ]);
  });

  it("shows no length notice for a complete answer", async () => {
    await renderPage();
    const user = await typeText("Hallo");
    await user.click(screen.getByRole("button", { name: t.actions.send }));
    const answer = await screen.findByText(/<script>alert\(1\)<\/script>/);
    expect(within(answer.closest("li") as HTMLElement).queryByRole("note")).toBeNull();
    expect(screen.queryByText(t.response.truncated)).toBeNull();
  });

  it("clears the history on request", async () => {
    await renderPage();
    const user = await typeText("Hallo");
    await user.click(screen.getByRole("button", { name: t.actions.send }));
    await screen.findByText(t.summary.title);
    await user.click(screen.getByRole("button", { name: t.history.clear }));
    await user.click(screen.getByRole("button", { name: t.history.clearAction }));
    expect(screen.getByText(t.history.emptyTitle)).toBeTruthy();
    expect(screen.queryByText(t.summary.title)).toBeNull();
  });

  it("drops a late answer after the history was cleared during a send", async () => {
    await renderPage();
    const user = await typeText("Hallo");
    await user.click(screen.getByRole("button", { name: t.actions.send }));
    await screen.findByText(t.summary.title);
    let release: (r: Response) => void = () => {};
    handlers["/v1/chat/completions"] = () =>
      new Promise<Response>((resolve) => {
        release = resolve;
      }) as unknown as Response;
    await user.type(screen.getByLabelText(t.input.label), "Weiter");
    await user.click(screen.getByRole("button", { name: t.actions.send }));
    await waitFor(() => expect(calls.filter((c) => c.path === "/v1/chat/completions")).toHaveLength(2));
    await user.click(screen.getByRole("button", { name: t.history.clear }));
    await user.click(screen.getByRole("button", { name: t.history.clearAction }));
    release(json(200, chatOk));
    await new Promise((resolve) => setTimeout(resolve, 20));
    expect(screen.getByText(t.history.emptyTitle)).toBeTruthy();
    expect(screen.queryByText(t.summary.title)).toBeNull();
  });

  it("shows the blocked state with categories and no bypass", async () => {
    handlers["/v1/chat/completions"] = () =>
      json(403, errorBody("POLICY_BLOCKED", { details: { stage: "input", category_counts: { CH_ID: 1 } } }));
    await renderPage();
    const user = await typeText("erfundene AHV");
    await user.click(screen.getByRole("button", { name: t.actions.send }));
    expect(await screen.findByText(t.blocked.title)).toBeTruthy();
    expect(screen.getAllByText(new RegExp(de.categories.CH_ID.label)).length).toBeGreaterThan(0);
    expect(screen.getByText(t.blocked.action)).toBeTruthy();
    expect(screen.getByText(/req_err00001/)).toBeTruthy();
    const names = screen.getAllByRole("button").map((b) => b.textContent);
    expect(names.some((n) => /trotzdem|umgehen|freigeben|ignorieren/i.test(n ?? ""))).toBe(false);
    expect((screen.getByLabelText(t.input.label) as HTMLTextAreaElement).value).toBe("erfundene AHV");
  });

  it.each([
    [503, "PRIVACY_UNAVAILABLE", { provider_dispatched: false }],
    [502, "PROVIDER_ERROR", { provider_dispatched: true }],
    [504, "PROVIDER_TIMEOUT", { provider_dispatched: true }],
    [429, "RATE_LIMITED", undefined],
    [400, "INVALID_REQUEST", undefined],
  ] as const)("shows the catalogue text and request id for %s %s", async (status, code, details) => {
    handlers["/v1/chat/completions"] = () => json(status, errorBody(code, { details }), { "Retry-After": "7" });
    await renderPage();
    const user = await typeText("Hallo");
    await user.click(screen.getByRole("button", { name: t.actions.send }));
    const alert = await screen.findByRole("alert", { name: de.errors.codes[code].title });
    expect(alert.textContent).toContain(de.errors.codes[code].body);
    // The next step sits behind «Details anzeigen»; for PROVIDER_ERROR it names the thinking phase.
    expect(alert.textContent).toContain(de.errors.codes[code].action);
    expect(alert.textContent).toContain("req_err00001");
    if (code === "RATE_LIMITED") {
      expect(alert.textContent).toContain("7 Sekunden");
    }
  });

  // SR-21: both codes also stand for a fault after the model call (audit, usage, answer check).
  it.each([
    [503, "PRIVACY_UNAVAILABLE", { provider_dispatched: true, stage: "output" }, "outputCheckFailed"],
    [503, "PRIVACY_UNAVAILABLE", { provider_dispatched: true, reason: "NOT_ANALYZABLE" }, "outputCheckFailed"],
    [500, "INTERNAL_ERROR", { provider_dispatched: true }, "outputCheckFailed"],
    [503, "PRIVACY_UNAVAILABLE", undefined, "unclear"],
    [500, "INTERNAL_ERROR", {}, "unclear"],
  ] as const)("claims «Nicht gesendet» only with proof: %s %s %j", async (status, code, details, entry) => {
    handlers["/v1/chat/completions"] = () => json(status, errorBody(code, { details }));
    await renderPage();
    const user = await typeText("Hallo");
    await user.click(screen.getByRole("button", { name: t.actions.send }));
    const text = de.errors.gateway[entry];
    const alert = await screen.findByRole("alert", { name: text.title });
    expect(alert.textContent).toContain(text.body);
    expect(alert.textContent).toContain(text.action);
    expect(alert.textContent).toContain("req_err00001");
    expect(document.body.textContent).not.toMatch(/nicht gesendet|nicht an das Modell übermittelt|nichts an das Modell/i);
  });

  it("says «Nicht gesendet» for a failed preview, which never reaches a provider", async () => {
    handlers["/api/v1/privacy/preview"] = () => json(503, errorBody("PRIVACY_UNAVAILABLE"));
    await renderPage();
    const user = await typeText("Hallo");
    await user.click(screen.getByRole("button", { name: t.actions.preview }));
    expect(await screen.findByRole("alert", { name: de.errors.codes.PRIVACY_UNAVAILABLE.title })).toBeTruthy();
  });

  // FW-R15, FW-R27: the connection can also end after the request has reached the provider.
  it("does not say that nothing was sent when the device is offline after a send", async () => {
    vi.spyOn(navigator, "onLine", "get").mockReturnValue(false);
    handlers["/v1/chat/completions"] = () => {
      throw new TypeError("offline");
    };
    await renderPage();
    const user = await typeText("Hallo");
    await user.click(screen.getByRole("button", { name: t.actions.send }));
    const alert = await screen.findByRole("alert", { name: de.errors.client.network.title });
    expect(alert.textContent).toContain(de.errors.client.network.body);
    expect(document.body.textContent).not.toMatch(/nichts gesendet|nicht gesendet/i);
  });

  it("names the missing connection when the device is offline during a preview", async () => {
    vi.spyOn(navigator, "onLine", "get").mockReturnValue(false);
    handlers["/api/v1/privacy/preview"] = () => {
      throw new TypeError("offline");
    };
    await renderPage();
    const user = await typeText("Hallo");
    await user.click(screen.getByRole("button", { name: t.actions.preview }));
    expect(await screen.findByRole("alert", { name: de.errors.client.offline.title })).toBeTruthy();
  });

  it("shows a network error without a reference", async () => {
    handlers["/v1/chat/completions"] = () => {
      throw new TypeError("offline");
    };
    await renderPage();
    const user = await typeText("Hallo");
    await user.click(screen.getByRole("button", { name: t.actions.send }));
    const alert = await screen.findByRole("alert", { name: de.errors.client.network.title });
    expect(alert.textContent).toContain(de.errors.noReference);
  });

  it("falls back to the unknown text for prototype keys as error code", async () => {
    handlers["/v1/chat/completions"] = () => json(500, errorBody("constructor"));
    await renderPage();
    const user = await typeText("Hallo");
    await user.click(screen.getByRole("button", { name: t.actions.send }));
    const alert = await screen.findByRole("alert", { name: de.errors.client.unknown.title });
    expect(alert.textContent).toContain(de.errors.client.unknown.body);
  });

  it("expires the session on 401", async () => {
    handlers["/v1/chat/completions"] = () => json(401, errorBody("UNAUTHENTICATED"));
    await renderPage();
    const user = await typeText("Hallo");
    await user.click(screen.getByRole("button", { name: t.actions.send }));
    await waitFor(() => expect(screen.getByTestId("session").textContent).toBe("signed-out"));
  });
});

describe("Playground storage", () => {
  it("never uses web storage or cookies", async () => {
    const setItem = vi.spyOn(Storage.prototype, "setItem");
    const getItem = vi.spyOn(Storage.prototype, "getItem");
    const cookie = vi.spyOn(document, "cookie", "set");
    await renderPage();
    const user = await typeText("Hallo");
    await user.click(screen.getByRole("button", { name: t.actions.preview }));
    await screen.findByTestId("sent-text");
    await user.click(screen.getByRole("button", { name: t.actions.send }));
    await screen.findByText(t.summary.title);
    expect(setItem).not.toHaveBeenCalled();
    expect(getItem).not.toHaveBeenCalled();
    expect(cookie).not.toHaveBeenCalled();
  });

  it("supports ctrl+enter to send", async () => {
    await renderPage();
    await typeText("Hallo");
    fireEvent.keyDown(screen.getByLabelText(t.input.label), { key: "Enter", ctrlKey: true });
    await screen.findByText(t.summary.title);
  });
});

describe("Playground states", () => {
  it("withholds an output-stage block and shows the categories", async () => {
    handlers["/v1/chat/completions"] = () =>
      json(403, errorBody("POLICY_BLOCKED", { details: { stage: "output", category_counts: { SECRET: 2 } } }));
    await renderPage();
    const user = await typeText("Hallo");
    await user.click(screen.getByRole("button", { name: t.actions.send }));
    expect(await screen.findByText(t.withheld.title)).toBeTruthy();
    expect(screen.queryByText(t.blocked.title)).toBeNull();
  });

  it("asks before a model switch removes the history", async () => {
    handlers["/v1/models"] = () =>
      json(200, {
        object: "list",
        data: [
          ...MODELS.data,
          { id: "other-model", object: "model", created: 1, owned_by: "gateway", route_kind: "external" },
        ],
      });
    await renderPage();
    const user = await typeText("Hallo");
    await user.click(screen.getByRole("button", { name: t.actions.send }));
    await screen.findByText(t.summary.title);
    await user.selectOptions(screen.getByLabelText(t.model.label), "other-model");
    expect(screen.getByText(t.model.switchTitle)).toBeTruthy();
    await user.click(screen.getByRole("button", { name: t.model.switchAction }));
    expect(screen.getByText(t.history.emptyTitle)).toBeTruthy();
    expect(screen.getByText(t.model.routeExternal)).toBeTruthy();
  });

  it("names known providers in the model list and explains the route", async () => {
    handlers["/v1/models"] = () =>
      json(200, {
        object: "list",
        data: [
          { id: "demo", object: "model", created: 1, owned_by: "gateway", route_kind: "local" },
          { id: "openai", object: "model", created: 1, owned_by: "gateway", route_kind: "external" },
        ],
      });
    await renderPage(de.providers.names.demo);
    const select = screen.getByLabelText(t.model.label) as HTMLSelectElement;
    const labels = Array.from(select.options).map((option) => option.textContent);
    expect(labels).toContain(de.providers.names.demo);
    expect(labels).toContain(de.providers.names.openai);
    const user = userEvent.setup();
    await user.selectOptions(select, "demo");
    expect(screen.getByText(t.model.demoProvider)).toBeTruthy();
    await user.selectOptions(select, "openai");
    expect(screen.getByText(fmt(t.model.externalProvider, { provider: "OpenAI" }))).toBeTruthy();
  });

  it("shows a reload action when the model list fails", async () => {
    handlers["/v1/models"] = () => json(503, errorBody("PRIVACY_UNAVAILABLE"));
    render(
      <SessionProvider>
        <PlaygroundPage />
      </SessionProvider>,
    );
    expect(await screen.findByText(t.model.loadFailed)).toBeTruthy();
    expect(screen.getByRole("button", { name: t.model.reload })).toBeTruthy();
  });
});

/** LP-11, UX-112, F-37: browser translation, spell check and writing suggestions must not see the text. */
describe("Playground browser features", () => {
  it("keeps the draft from translation, spell check, writing suggestions, autofill and submit", async () => {
    await renderPage();
    const field = screen.getByLabelText(t.input.label);
    expectGuardedField(field);
    expect(field.closest("form")).toBeNull();
  });

  it("keeps the preview, the original text in the history and the answer untranslated", async () => {
    await renderPage();
    const user = await typeText("Anna Muster");
    await user.click(screen.getByRole("button", { name: t.actions.preview }));
    expectNoTranslate(await screen.findByTestId("sent-text"));
    await user.click(screen.getByRole("button", { name: t.actions.send }));
    const answer = await screen.findByText(/<script>alert\(1\)<\/script>/);
    const own = screen.getByText("Anna Muster");
    const list = own.closest("ol");
    expect(list).not.toBeNull();
    expectNoTranslate(list as HTMLOListElement);
    expect(answer.closest("ol")).toBe(list);
    // The state the browser computes: inherited from the list, whatever the page root says.
    expect(own.translate).toBe(false);
    expect(answer.translate).toBe(false);
  });
});
