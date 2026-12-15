import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { App } from "./App";
import { ApiError, api } from "./api/client";
import { SessionProvider, useSession } from "./session";
import { de } from "./texts/de";

const CSRF = "csrf-test-token-0000000000000000000000";
const ME = {
  actor_type: "user",
  memberships: [],
  active_tenant_id: null,
  permissions: [],
  csrf_token: CSRF,
};

interface Call {
  method: string;
  path: string;
  headers: Record<string, string>;
}

function json(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json", "X-Request-Id": "req_test0001" },
  });
}

function envelope(code: string): unknown {
  return { error: { code, message: "x", request_id: "req_test0001" } };
}

/** Fake gateway: /me answers with a session, other paths as given; records every call. */
function mockGateway(routes: Record<string, () => Promise<Response>>): Call[] {
  const calls: Call[] = [];
  vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
    const path = String(input);
    calls.push({
      method: init?.method ?? "GET",
      path,
      headers: { ...(init?.headers as Record<string, string> | undefined) },
    });
    const route = routes[path];
    if (route !== undefined) {
      return route();
    }
    return path === "/api/v1/me" ? json(200, ME) : json(404, envelope("NOT_FOUND"));
  });
  return calls;
}

async function clickSignOut(): Promise<void> {
  fireEvent.click(await screen.findByRole("button", { name: de.nav.signOut }));
}

function SessionProbe() {
  const { status, signedOutReason, expire } = useSession();
  return (
    <div>
      <p data-testid="state">{`${status}:${signedOutReason ?? "none"}`}</p>
      <button
        type="button"
        onClick={() => {
          api("GET", "/api/v1/audit/events").catch((error: unknown) => {
            if (error instanceof ApiError && error.status === 401) {
              expire();
            }
          });
        }}
      >
        load
      </button>
    </div>
  );
}

describe("session", () => {
  it("sends the CSRF token on mutations only and signs out after a confirmed logout", async () => {
    const calls = mockGateway({
      "/api/v1/auth/logout": async () => new Response(null, { status: 204 }),
    });
    render(<App />);
    await clickSignOut();
    expect(await screen.findByText(de.login.signedOut)).toBeTruthy();
    const logout = calls.find((call) => call.path === "/api/v1/auth/logout");
    expect(logout?.method).toBe("POST");
    expect(logout?.headers["X-CSRF-Token"]).toBe(CSRF);
    for (const call of calls.filter((entry) => entry.method === "GET")) {
      expect(call.headers["X-CSRF-Token"]).toBeUndefined();
    }
  });

  it("keeps the session and reloads it when the server refuses the logout", async () => {
    const calls = mockGateway({
      "/api/v1/auth/logout": async () => json(403, envelope("FORBIDDEN")),
    });
    render(<App />);
    await clickSignOut();
    await waitFor(() => {
      expect(calls.filter((call) => call.path === "/api/v1/me")).toHaveLength(2);
    });
    expect(screen.getByRole("navigation", { name: de.nav.label })).toBeTruthy();
    expect(screen.queryByText(de.login.signedOut)).toBeNull();
  });

  it("keeps the session when the logout does not reach the server", async () => {
    const calls = mockGateway({
      "/api/v1/auth/logout": () => Promise.reject(new TypeError("offline")),
    });
    render(<App />);
    await clickSignOut();
    await waitFor(() => {
      expect(calls.some((call) => call.path === "/api/v1/auth/logout")).toBe(true);
    });
    expect(screen.getByRole("navigation", { name: de.nav.label })).toBeTruthy();
    expect(calls.filter((call) => call.path === "/api/v1/me")).toHaveLength(1);
  });

  it("treats 401 on logout as signed out", async () => {
    mockGateway({
      "/api/v1/auth/logout": async () => json(401, envelope("UNAUTHENTICATED")),
    });
    render(<App />);
    await clickSignOut();
    expect(await screen.findByText(de.login.signedOut)).toBeTruthy();
  });

  it("expire() after a 401 signs out with the expiry reason and drops the CSRF token", async () => {
    const calls = mockGateway({
      "/api/v1/audit/events": async () => json(401, envelope("UNAUTHENTICATED")),
      "/api/v1/auth/login": async () => json(401, envelope("UNAUTHENTICATED")),
    });
    render(
      <SessionProvider>
        <SessionProbe />
      </SessionProvider>,
    );
    expect((await screen.findByText("signed-in:none")).textContent).toBe("signed-in:none");
    fireEvent.click(screen.getByRole("button", { name: "load" }));
    expect(await screen.findByText("signed-out:expired")).toBeTruthy();
    await api("POST", "/api/v1/auth/login", { password: "x" }).catch(() => undefined);
    const login = calls.find((call) => call.path === "/api/v1/auth/login");
    expect(login?.headers["X-CSRF-Token"]).toBeUndefined();
  });
});
