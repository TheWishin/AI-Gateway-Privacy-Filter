import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { de } from "../../texts/de";
import { apiError, json, mockApi, renderRoute } from "../shared/testing";
// Answer of the read API on the SQLite store, pinned by
// tests/integration/store/test_audit_read_payload.py: fields without a value are absent.
// The file stays inside apps/web: the web stage of the Dockerfile builds (and typechecks)
// without tests/ and docs/.
import apiPayload from "./audit-events.fixture.json";

/** Optional AuditEvent fields of gateway-d1.yaml that the fixture rows use or leave out. */
const OPTIONAL_FIELDS = [
  "policy_version",
  "decision",
  "category_counts",
  "route",
  "status",
  "error_code",
  "provider_dispatched",
  "latency_ms",
  "tokens_in",
  "tokens_out",
  "resource_type",
  "resource_id",
] as const;

/**
 * Display of the fixture, newest first: [reference, decision, route, version, status, hint].
 * A failed end without a decision shows «Fehler»; start rows have no dispatch hint yet.
 */
const FIXTURE_ROWS = [
  ["req_demofailed01", de.decisions.error, "demo", "Version 1", de.audit.status.failed, de.audit.dispatched],
  ["req_demofailed01", de.decisions.ALLOW.status, "demo", "Version 1", de.audit.status.started, null],
  ["req_demoblocked01", "–", "demo", "Version 1", de.audit.status.blocked, de.audit.notTransmitted],
  ["req_demoblocked01", de.decisions.BLOCK.status, "demo", "Version 1", de.audit.status.started, null],
  ["req_demoaccepted01", de.decisions.ALLOW.status, "demo", "Version 1", de.audit.status.succeeded, de.audit.dispatched],
  ["req_demoaccepted01", de.decisions.PSEUDONYMIZE.status, "demo", "Version 1", de.audit.status.started, null],
];

/** The table body as [reference, decision, route, version, status word, dispatch hint or null]. */
function auditRows(): Array<Array<string | null>> {
  return within(screen.getByRole("table"))
    .getAllByRole("row")
    .slice(1)
    .map((row) => {
      const [, decision, route, version, reference, status] = within(row).getAllByRole("cell");
      return [
        reference?.textContent ?? "",
        decision?.textContent ?? "",
        route?.textContent ?? "",
        version?.textContent ?? "",
        status?.firstChild?.textContent ?? "",
        status?.querySelector(".field__hint")?.textContent ?? null,
      ];
    });
}

function event(n: number, extra: Record<string, unknown> = {}) {
  return {
    id: `00000000-0000-4000-8000-${String(n).padStart(12, "0")}`,
    stream: "request",
    event_type: "request.completed",
    occurred_at: "2026-12-14T09:00:00Z",
    request_id: `req_abc${n}`,
    actor_ref: "act_demo0001",
    policy_version: "12",
    decision: "pseudonymize",
    category_counts: { PERSON: 1 },
    route: "approved-general",
    status: "succeeded",
    provider_dispatched: true,
    ...extra,
  };
}

describe("Audit", () => {
  it("renders metadata columns and no content fields", async () => {
    mockApi({
      "GET /api/v1/audit/events": () =>
        json(200, {
          data: [
            // Fields that must never be rendered, even if a faulty server sent them.
            event(1, {
              prompt: "GEHEIMER-PROMPT-TEXT",
              content: "GEHEIMER-INHALT",
              matched_value: "GEHEIMER-TREFFER",
              actor_ref: "act_geheim9999",
            }),
            event(2, { decision: "block", status: "blocked", provider_dispatched: false }),
            event(3, { decision: undefined, status: "failed" }),
          ],
          next_cursor: null,
        }),
    });
    renderRoute("/audit");
    expect(await screen.findByText("req_abc1")).toBeTruthy();
    const table = screen.getByRole("table");
    const text = table.textContent ?? "";
    for (const secret of ["GEHEIMER-PROMPT-TEXT", "GEHEIMER-INHALT", "GEHEIMER-TREFFER", "act_geheim9999"]) {
      expect(text).not.toContain(secret);
    }
    expect(within(table).getByText(de.decisions.PSEUDONYMIZE.status)).toBeTruthy();
    // "Gesperrt" is both the decision badge and the status word of the blocked event.
    expect(within(table).getAllByText(de.decisions.BLOCK.status).length).toBe(2);
    expect(within(table).getByText(de.decisions.error)).toBeTruthy();
    expect(within(table).getAllByText("approved-general").length).toBe(3);
    expect(within(table).getAllByText("Version 12").length).toBe(3);
    for (const name of Object.values(de.audit.column)) {
      expect(within(table).getByRole("columnheader", { name })).toBeTruthy();
    }
  });

  it("shows the real API payload: «Fehler» for a failed end, no dispatch hint on start rows", async () => {
    mockApi({ "GET /api/v1/audit/events": () => json(200, apiPayload) });
    renderRoute("/audit");
    expect((await screen.findAllByText("req_demofailed01")).length).toBe(2);
    expect(auditRows()).toEqual(FIXTURE_ROWS);
  });

  it("shows null like a missing field (answer of an older gateway)", async () => {
    // Before the fix the read API sent every field without a value as null.
    const nulls = Object.fromEntries(OPTIONAL_FIELDS.map((key) => [key, null]));
    const withNulls = { ...apiPayload, data: apiPayload.data.map((row) => ({ ...nulls, ...row })) };
    mockApi({ "GET /api/v1/audit/events": () => json(200, withNulls) });
    renderRoute("/audit");
    expect((await screen.findAllByText("req_demofailed01")).length).toBe(2);
    expect(auditRows()).toEqual(FIXTURE_ROWS);
  });

  it("loads more pages with the cursor and stops at the end", async () => {
    const calls = mockApi({
      "GET /api/v1/audit/events": (call) =>
        call.query.get("cursor") === null
          ? json(200, { data: [event(1)], next_cursor: "abc_def" })
          : json(200, { data: [event(2)], next_cursor: null }),
    });
    const user = userEvent.setup();
    renderRoute("/audit");
    await screen.findByText("req_abc1");
    await user.click(screen.getByRole("button", { name: /Weitere 50 laden/ }));
    expect(await screen.findByText("req_abc2")).toBeTruthy();
    expect(screen.getByText("req_abc1")).toBeTruthy();
    expect(screen.queryByRole("button", { name: /Weitere/ })).toBeNull();
    expect(screen.getByText(de.audit.allLoaded)).toBeTruthy();
    expect(calls.filter((call) => call.path === "/api/v1/audit/events")[1]?.query.get("cursor")).toBe(
      "abc_def",
    );
  });

  it("filters by decision and restarts at the first page", async () => {
    const calls = mockApi({
      "GET /api/v1/audit/events": (call) =>
        call.query.get("decision") === "block"
          ? json(200, { data: [], next_cursor: null })
          : json(200, { data: [event(1)], next_cursor: "abc" }),
    });
    const user = userEvent.setup();
    renderRoute("/audit");
    await screen.findByText("req_abc1");
    await user.selectOptions(screen.getByLabelText(de.audit.filter.decision), "block");
    expect(await screen.findByText(de.audit.emptyFilter)).toBeTruthy();
    const last = calls.filter((call) => call.path === "/api/v1/audit/events").at(-1);
    expect(last?.query.get("decision")).toBe("block");
    expect(last?.query.get("cursor")).toBeNull();
  });

  it("shows the empty state with the next step", async () => {
    mockApi({ "GET /api/v1/audit/events": () => json(200, { data: [], next_cursor: null }) });
    renderRoute("/audit");
    expect(await screen.findByText(de.audit.emptyTitle)).toBeTruthy();
    expect(screen.getByRole("button", { name: de.audit.emptyAction })).toBeTruthy();
  });

  it("shows an error state and recovers on retry", async () => {
    let fail = true;
    mockApi({
      "GET /api/v1/audit/events": () => {
        if (fail) {
          fail = false;
          return apiError(503, "SERVICE_UNAVAILABLE");
        }
        return json(200, { data: [event(1)], next_cursor: null });
      },
    });
    const user = userEvent.setup();
    renderRoute("/audit");
    const alert = await screen.findByRole("alert");
    await user.click(within(alert).getByRole("button", { name: de.common.button.retry }));
    expect(await screen.findByText("req_abc1")).toBeTruthy();
  });

  it("ends the session on 401", async () => {
    mockApi({ "GET /api/v1/audit/events": () => apiError(401, "UNAUTHENTICATED") });
    renderRoute("/audit");
    await waitFor(() => expect(screen.getByText(de.login.sessionExpired)).toBeTruthy());
  });
});
