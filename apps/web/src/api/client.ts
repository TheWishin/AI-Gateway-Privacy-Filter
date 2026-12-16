/**
 * Minimal API client (foundation, D1-02). Same-origin only, cookies via the browser, CSRF
 * token in memory only (never in web storage), JSON in and out, error envelope parsed.
 * Page tickets add their endpoint functions in their own modules and call `api`.
 */
import type { ErrorCode, ErrorResponse } from "./types";

let csrfToken: string | null = null;

export function setCsrfToken(token: string | null): void {
  csrfToken = token;
}

export class ApiError extends Error {
  readonly status: number;
  readonly code: ErrorCode | "NETWORK_ERROR" | "UNEXPECTED_RESPONSE";
  readonly requestId: string | null;
  readonly details: ErrorResponse["error"]["details"] | null;
  readonly retryAfterSeconds: number | null;

  constructor(
    status: number,
    code: ApiError["code"],
    requestId: string | null,
    details: ApiError["details"],
    retryAfterSeconds: number | null,
  ) {
    super(code);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.requestId = requestId;
    this.details = details;
    this.retryAfterSeconds = retryAfterSeconds;
  }
}

export interface ApiResult<T> {
  data: T;
  status: number;
  headers: Headers;
}

type Method = "GET" | "POST" | "PUT" | "DELETE";

function isErrorResponse(value: unknown): value is ErrorResponse {
  if (typeof value !== "object" || value === null || !("error" in value)) {
    return false;
  }
  const error = (value as { error: unknown }).error;
  return typeof error === "object" && error !== null && "code" in error;
}

export async function api<T>(
  method: Method,
  path: string,
  body?: unknown,
  init: { signal?: AbortSignal; headers?: Record<string, string> } = {},
): Promise<ApiResult<T>> {
  const headers: Record<string, string> = { Accept: "application/json", ...init.headers };
  if (body !== undefined) {
    headers["Content-Type"] = "application/json";
  }
  if (method !== "GET" && csrfToken !== null) {
    headers["X-CSRF-Token"] = csrfToken;
  }
  let response: Response;
  try {
    response = await fetch(path, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      credentials: "same-origin",
      cache: "no-store",
      redirect: "error",
      referrerPolicy: "no-referrer",
      signal: init.signal,
    });
  } catch {
    throw new ApiError(0, "NETWORK_ERROR", null, null, null);
  }
  const requestId = response.headers.get("x-request-id");
  if (response.status === 204) {
    return { data: undefined as T, status: 204, headers: response.headers };
  }
  let payload: unknown;
  try {
    payload = await response.json();
  } catch {
    throw new ApiError(response.status, "UNEXPECTED_RESPONSE", requestId, null, null);
  }
  if (!response.ok) {
    const retryAfter = Number.parseInt(response.headers.get("retry-after") ?? "", 10);
    if (isErrorResponse(payload)) {
      throw new ApiError(
        response.status,
        payload.error.code,
        payload.error.request_id ?? requestId,
        payload.error.details ?? null,
        Number.isFinite(retryAfter) ? retryAfter : null,
      );
    }
    throw new ApiError(response.status, "UNEXPECTED_RESPONSE", requestId, null, null);
  }
  return { data: payload as T, status: response.status, headers: response.headers };
}
