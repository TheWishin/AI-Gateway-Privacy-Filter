import { ApiError } from "../../api/client";
import type { CategoryCounts } from "../../api/types";
import { de } from "../../texts/de";
import { plural } from "../../texts/format";

export interface ErrorView {
  title: string;
  body: string;
  action: string;
  extra: string | null;
  requestId: string | null;
}

export interface BlockedView {
  stage: "input" | "output";
  counts: CategoryCounts | undefined;
  requestId: string | null;
}

export type Failure =
  | { kind: "expired" }
  | { kind: "blocked"; view: BlockedView }
  | { kind: "error"; view: ErrorView };

type Entry = { title: string; body: string; action: string };

const CODES: Record<string, Entry> = de.errors.codes;
const REASONS: Record<string, Entry> = de.errors.reasons;

/** Own-property lookup only: server keys like "constructor" must not hit Object.prototype. */
function lookup(table: Record<string, Entry>, key: string | undefined): Entry | undefined {
  return key !== undefined && Object.hasOwn(table, key) ? table[key] : undefined;
}

/** Faults of the gateway itself. They can also occur after the model has been called. */
const GATEWAY_FAULTS: ReadonlySet<string> = new Set(["PRIVACY_UNAVAILABLE", "INTERNAL_ERROR"]);

/**
 * The texts of these codes say that nothing was sent. That is only true if the answer says so
 * (SR-21, FW-R05): after the model call it withholds an answer, and without the flag it stays
 * open. A preview is checked in the gateway only and never reaches a provider.
 */
function gatewayFault(error: ApiError, call: "chat" | "preview"): Entry | undefined {
  const dispatched = error.details?.provider_dispatched;
  if (call === "preview" || dispatched === false || !GATEWAY_FAULTS.has(error.code)) {
    return undefined;
  }
  return dispatched === true ? de.errors.gateway.outputCheckFailed : de.errors.gateway.unclear;
}

/** Map any thrown value to a UI failure using the catalogue texts only (never server text). */
export function classifyFailure(error: unknown, call: "chat" | "preview" = "chat"): Failure {
  if (!(error instanceof ApiError)) {
    return { kind: "error", view: clientView(de.errors.client.unknown, null) };
  }
  if (error.status === 401) {
    return { kind: "expired" };
  }
  if (error.code === "POLICY_BLOCKED" && error.status === 403) {
    return {
      kind: "blocked",
      view: {
        stage: error.details?.stage === "output" ? "output" : "input",
        counts: error.details?.category_counts,
        requestId: error.requestId,
      },
    };
  }
  if (error.code === "NETWORK_ERROR") {
    // Offline proves nothing for a chat: the gateway may have got it before the connection ended
    // (FW-R15, FW-R27). A preview never reaches a provider.
    const offline = call === "preview" && typeof navigator !== "undefined" && navigator.onLine === false;
    return {
      kind: "error",
      view: clientView(offline ? de.errors.client.offline : de.errors.client.network, null),
    };
  }
  const reason = error.details?.reason;
  const entry = gatewayFault(error, call) ?? lookup(REASONS, reason) ?? lookup(CODES, error.code);
  if (entry === undefined) {
    return { kind: "error", view: clientView(de.errors.client.unknown, error.requestId) };
  }
  const extra =
    error.code === "RATE_LIMITED" && error.retryAfterSeconds !== null
      ? plural(
          { one: de.errors.codes.RATE_LIMITED.retryIn_one, other: de.errors.codes.RATE_LIMITED.retryIn_other },
          error.retryAfterSeconds,
        )
      : null;
  return { kind: "error", view: { ...entry, extra, requestId: error.requestId } };
}

function clientView(entry: Entry, requestId: string | null): ErrorView {
  return { ...entry, extra: null, requestId };
}
