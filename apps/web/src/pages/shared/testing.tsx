/** Test helpers: a fetch mock routed by "METHOD /path" and an App renderer. Not shipped code. */
import { render } from "@testing-library/react";
import { vi } from "vitest";
import { App } from "../../App";
import { setCsrfToken } from "../../api/client";

export interface Call {
  method: string;
  path: string;
  query: URLSearchParams;
  body: unknown;
  headers: Record<string, string>;
}

export type Handler = (call: Call) => Response | Promise<Response>;

export function json(status: number, body: unknown, headers: Record<string, string> = {}): Response {
  return new Response(status === 204 ? null : JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json", "X-Request-Id": "req_test0001", ...headers },
  });
}

export function apiError(
  status: number,
  code: string,
  details?: Record<string, unknown>,
): Response {
  return json(status, {
    error: { code, message: "Text des Servers", request_id: "req_test0001", details },
  });
}

export const ME = {
  actor_type: "user",
  memberships: [],
  active_tenant_id: null,
  permissions: [],
  csrf_token: "csrf-test-token-0000000000000000000000",
};

/** Install the fetch mock. Unknown routes answer 404 so a missing handler is visible. */
export function mockApi(handlers: Record<string, Handler>): Call[] {
  const calls: Call[] = [];
  const all: Record<string, Handler> = { "GET /api/v1/me": () => json(200, ME), ...handlers };
  vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
    const url = new URL(String(input), "http://localhost");
    const method = init?.method ?? "GET";
    const rawHeaders = (init?.headers ?? {}) as Record<string, string>;
    const call: Call = {
      method,
      path: url.pathname,
      query: url.searchParams,
      body: typeof init?.body === "string" ? (JSON.parse(init.body) as unknown) : undefined,
      headers: rawHeaders,
    };
    calls.push(call);
    const handler = all[`${method} ${url.pathname}`];
    if (handler === undefined) {
      return apiError(404, "NOT_FOUND");
    }
    return handler(call);
  });
  return calls;
}

/** Render the whole App on a route, signed in through the mocked /api/v1/me. */
export function renderRoute(path: string): void {
  setCsrfToken(null);
  window.history.pushState(null, "", path);
  render(<App />);
}
