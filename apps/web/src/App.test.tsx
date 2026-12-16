import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { App } from "./App";
import { de } from "./texts/de";

function jsonResponse(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json", "X-Request-Id": "req_test0001" },
  });
}

describe("App shell", () => {
  it("shows the login with demo notice when there is no session", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      jsonResponse(401, {
        error: { code: "UNAUTHENTICATED", message: "x", request_id: "req_test0001" },
      }),
    );
    render(<App />);
    expect(await screen.findByRole("heading", { name: de.login.heading })).toBeTruthy();
    expect(screen.getByText(de.demo.notice)).toBeTruthy();
  });

  it("shows navigation and demo banner when signed in", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      jsonResponse(200, {
        actor_type: "user",
        memberships: [],
        active_tenant_id: null,
        permissions: [],
        csrf_token: "csrf-test-token-0000000000000000000000",
      }),
    );
    render(<App />);
    expect(await screen.findByRole("navigation", { name: de.nav.label })).toBeTruthy();
    expect(screen.getByText(de.demo.notice)).toBeTruthy();
    expect(screen.getByRole("link", { name: de.nav.playground }).getAttribute("aria-current")).toBe(
      "page",
    );
    // Window frame (D1-15): the content is named by the page title, the skip link lands on
    // it, and sign-out sits in the sidebar.
    const title = screen.getByRole("heading", { level: 1, name: de.playground.title });
    expect(screen.getByRole("main", { name: de.playground.title })).toBeTruthy();
    expect(screen.getByRole("link", { name: de.app.skipToContent }).getAttribute("href")).toBe(`#${title.id}`);
    expect(screen.getByRole("button", { name: de.nav.signOut }).closest(".app-sidebar")).not.toBeNull();
  });

  it("never touches web storage", async () => {
    const setItem = vi.spyOn(Storage.prototype, "setItem");
    vi.spyOn(globalThis, "fetch").mockResolvedValue(jsonResponse(401, {}));
    render(<App />);
    await screen.findByRole("heading", { name: de.login.heading });
    expect(setItem).not.toHaveBeenCalled();
  });
});
