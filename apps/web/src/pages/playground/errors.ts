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
  /** Reason NOT_ANALYZABLE: characters that cannot be checked, not a policy rule. */
  notAnalyzable: boolean;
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

/** Map any thrown value to a UI failure using the catalogue texts only (never server text). */
export function classifyFailure(error: unknown): Failure {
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
        notAnalyzable: error.details?.reason === "NOT_ANALYZABLE",
        requestId: error.requestId,
      },
    };
  }
  if (error.code === "NETWORK_ERROR") {
    const offline = typeof navigator !== "undefined" && navigator.onLine === false;
    return {
      kind: "error",
      view: clientView(offline ? de.errors.client.offline : de.errors.client.network, null),
    };
  }
  const reason = error.details?.reason;
  const entry = lookup(REASONS, reason) ?? lookup(CODES, error.code);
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
