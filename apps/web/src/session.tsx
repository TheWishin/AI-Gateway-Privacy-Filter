/**
 * Session state of the web UI (foundation, D1-02). The session cookie is HttpOnly; the CSRF
 * token lives in memory only (ADR-010). Reloading the page drops all chat history.
 */
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import type { ReactNode } from "react";
import { ApiError, api, setCsrfToken } from "./api/client";
import type { LoginResponse, Me } from "./api/types";

export type SessionStatus = "loading" | "signed-out" | "signed-in";
export type SignedOutReason = "signed-out" | "expired" | null;

export interface SessionState {
  status: SessionStatus;
  me: Me | null;
  signedOutReason: SignedOutReason;
  /** Throws ApiError (401 wrong password, 429 too many attempts). */
  signIn: (password: string) => Promise<void>;
  /** Throws ApiError if the server did not confirm the logout; the session state then stays. */
  signOut: () => Promise<void>;
  /** Call when any request returns 401: the session ended on the server. */
  expire: () => void;
}

const SessionContext = createContext<SessionState | null>(null);

export function SessionProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<SessionStatus>("loading");
  const [me, setMe] = useState<Me | null>(null);
  const [signedOutReason, setSignedOutReason] = useState<SignedOutReason>(null);

  const loadMe = useCallback(async () => {
    try {
      const { data } = await api<Me>("GET", "/api/v1/me");
      setCsrfToken(data.csrf_token ?? null);
      setMe(data);
      setStatus("signed-in");
    } catch (error) {
      setCsrfToken(null);
      setMe(null);
      setStatus("signed-out");
      if (!(error instanceof ApiError) || error.status !== 401) {
        throw error;
      }
    }
  }, []);

  useEffect(() => {
    loadMe().catch(() => undefined);
  }, [loadMe]);

  const signIn = useCallback(
    async (password: string) => {
      const { data } = await api<LoginResponse>("POST", "/api/v1/auth/login", { password });
      setCsrfToken(data.csrf_token);
      setSignedOutReason(null);
      await loadMe();
    },
    [loadMe],
  );

  const signOut = useCallback(async () => {
    try {
      await api<void>("POST", "/api/v1/auth/logout");
    } catch (error) {
      // 401: the session had already ended on the server, so the result is the same.
      if (!(error instanceof ApiError) || error.status !== 401) {
        // Not confirmed: the server session may still be valid, so never show a false
        // sign-out. If the server answered (e.g. 403 after a stale CSRF token), reload the
        // session state and token for the next attempt.
        if (error instanceof ApiError && error.status > 0) {
          await loadMe().catch(() => undefined);
        }
        throw error;
      }
    }
    setCsrfToken(null);
    setMe(null);
    setSignedOutReason("signed-out");
    setStatus("signed-out");
  }, [loadMe]);

  const expire = useCallback(() => {
    setCsrfToken(null);
    setMe(null);
    setSignedOutReason("expired");
    setStatus("signed-out");
  }, []);

  const value = useMemo(
    () => ({ status, me, signedOutReason, signIn, signOut, expire }),
    [status, me, signedOutReason, signIn, signOut, expire],
  );
  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useSession(): SessionState {
  const value = useContext(SessionContext);
  if (value === null) {
    throw new Error("useSession outside SessionProvider");
  }
  return value;
}
