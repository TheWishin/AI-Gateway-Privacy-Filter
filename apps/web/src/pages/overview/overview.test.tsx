import { screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { de } from "../../texts/de";
import { apiError, json, mockApi, renderRoute } from "../shared/testing";

const CONFIGS = {
  data: [
    {
      id: "00000000-0000-4000-8000-000000000001",
      name: "demo",
      adapter_type: "demo_offline",
      endpoint_ref: "demo",
      region_claim: "CH",
      status: "approved",
      approved_at: null,
      secret_set: false,
      created_at: "2026-12-14T09:00:00Z",
    },
    {
      id: "00000000-0000-4000-8000-000000000002",
      name: "openai",
      adapter_type: "openai_compatible_external",
      endpoint_ref: "openai",
      region_claim: "US",
      status: "pending_review",
      approved_at: null,
      secret_set: true,
      created_at: "2026-12-14T09:00:00Z",
    },
  ],
  next_cursor: null,
};

function usage(rows: unknown[]) {
  return { from: "2026-12-09", to: "2026-12-15", data: rows };
}

describe("Overview", () => {
  it("shows aggregated numbers and provider status", async () => {
    const calls = mockApi({
      "GET /api/v1/usage": () =>
        json(
          200,
          usage([
            {
              day: "2026-12-14",
              route: "approved-general",
              requests: 8,
              tokens_in: 100,
              tokens_out: 40,
              decision_counts: { allow: 2, pseudonymize: 3, redact: 1, block: 2 },
              category_counts: { PERSON: 3, CONTACT: 2 },
            },
            {
              day: "2026-12-15",
              route: "approved-general",
              requests: 2,
              tokens_in: 10,
              tokens_out: 5,
              decision_counts: { allow: 2 },
              category_counts: { PERSON: 1 },
            },
          ]),
        ),
      "GET /api/v1/provider-configs": () => json(200, CONFIGS),
    });
    renderRoute("/overview");
    expect(await screen.findByText(de.overview.metrics.blockRate)).toBeTruthy();
    // 2 of 10 requests blocked -> 20 %
    expect(screen.getByText(/20\s?%/)).toBeTruthy();
    expect(screen.getByText(de.categories.PERSON.label)).toBeTruthy();
    expect(await screen.findByText(de.providers.names.openai)).toBeTruthy();
    expect(screen.getByText(de.providers.key.statusSet)).toBeTruthy();
    const usageCall = calls.find((call) => call.path === "/api/v1/usage");
    expect(usageCall?.query.get("from")).toMatch(/^\d{4}-\d{2}-\d{2}$/);
  });

  it("sums usage rows whose counts are absent or null", async () => {
    mockApi({
      "GET /api/v1/usage": () =>
        json(
          200,
          usage([
            // Shape of the API: a row without findings has no category_counts.
            {
              day: "2026-12-14",
              route: "demo",
              requests: 3,
              tokens_in: 30,
              tokens_out: 60,
              decision_counts: { allow: 2, block: 1 },
            },
            // Answer of an older gateway, which sent missing counts as null.
            {
              day: "2026-12-15",
              route: "demo",
              requests: 1,
              tokens_in: 0,
              tokens_out: 0,
              decision_counts: null,
              category_counts: null,
            },
          ]),
        ),
      "GET /api/v1/provider-configs": () => json(200, CONFIGS),
    });
    renderRoute("/overview");
    expect(await screen.findByText(de.overview.metrics.blockRate)).toBeTruthy();
    // 1 of 4 requests blocked -> 25 %
    expect(screen.getByText(/25\s?%/)).toBeTruthy();
  });

  it("shows the empty state with the next step when there are no requests", async () => {
    mockApi({
      "GET /api/v1/usage": () => json(200, usage([])),
      "GET /api/v1/provider-configs": () => json(200, CONFIGS),
    });
    renderRoute("/overview");
    expect(await screen.findByText(de.overview.emptyTitle)).toBeTruthy();
    expect(screen.getByRole("button", { name: de.overview.emptyAction })).toBeTruthy();
    expect(screen.queryByText(de.overview.metrics.blockRate)).toBeNull();
  });

  it("shows an error state with retry and the reference, not the server text", async () => {
    mockApi({
      "GET /api/v1/usage": () => apiError(500, "INTERNAL_ERROR"),
      "GET /api/v1/provider-configs": () => json(200, CONFIGS),
    });
    renderRoute("/overview");
    const alert = await screen.findByRole("alert");
    expect(within(alert).getByRole("button", { name: de.common.button.retry })).toBeTruthy();
    expect(alert.textContent).toContain("req_test0001");
    expect(alert.textContent).not.toContain("Text des Servers");
  });

  it("explains a 403", async () => {
    mockApi({
      "GET /api/v1/usage": () => apiError(403, "FORBIDDEN", { reason: "INSUFFICIENT_SCOPE" }),
      "GET /api/v1/provider-configs": () => json(200, CONFIGS),
    });
    renderRoute("/overview");
    expect(await screen.findByText(de.errors.codes.FORBIDDEN.title)).toBeTruthy();
  });

  it("ends the session on 401", async () => {
    mockApi({
      "GET /api/v1/usage": () => apiError(401, "UNAUTHENTICATED"),
      "GET /api/v1/provider-configs": () => json(200, CONFIGS),
    });
    renderRoute("/overview");
    await waitFor(() => expect(screen.getByText(de.login.sessionExpired)).toBeTruthy());
  });
});
