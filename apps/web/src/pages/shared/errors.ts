import { ApiError } from "../../api/client";
import { de } from "../../texts/de";
import { plural } from "../../texts/format";

export interface ErrorText {
  title: string;
  body: string;
  action: string;
  requestId: string | null;
}

interface Triple {
  readonly title: string;
  readonly body: string;
  readonly action: string;
}

function lookup(table: Record<string, Triple>, key: string | undefined): Triple | null {
  if (key === undefined || !Object.prototype.hasOwnProperty.call(table, key)) {
    return null;
  }
  return table[key] ?? null;
}

/** The detail reason of an API error (refines the code), or undefined. */
export function errorReason(error: unknown): string | undefined {
  return error instanceof ApiError ? (error.details?.reason ?? undefined) : undefined;
}

/**
 * Map any thrown value to catalogue texts. Texts come from de.ts only: the server message,
 * field values and provider texts are never shown (SR-23, SR-24).
 */
export function describeError(error: unknown): ErrorText {
  if (!(error instanceof ApiError)) {
    return { ...de.errors.client.unknown, requestId: null };
  }
  if (error.code === "NETWORK_ERROR") {
    return { ...de.errors.client.network, requestId: null };
  }
  const byReason = lookup(de.errors.reasons, error.details?.reason);
  const byCode = lookup(de.errors.codes, error.code);
  const text = byReason ?? byCode ?? de.errors.client.unknown;
  let action = text.action;
  if (error.code === "RATE_LIMITED" && error.retryAfterSeconds !== null) {
    action = plural(
      {
        one: de.errors.codes.RATE_LIMITED.retryIn_one,
        other: de.errors.codes.RATE_LIMITED.retryIn_other,
      },
      error.retryAfterSeconds,
    );
  }
  return { title: text.title, body: text.body, action, requestId: error.requestId };
}
