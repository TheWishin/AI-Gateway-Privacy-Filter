import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError } from "../../api/client";
import { useSession } from "../../session";

export type LoadState<T> =
  | { status: "loading" }
  | { status: "error"; error: unknown }
  | { status: "ready"; data: T };

/**
 * Report a failed request to the session: 401 ends the session (the login page shows the
 * reason). Returns true when the error was a 401, so callers can skip their own handling.
 */
export function useAuthGuard(): (error: unknown) => boolean {
  const { expire } = useSession();
  return useCallback(
    (error: unknown) => {
      if (error instanceof ApiError && error.status === 401) {
        expire();
        return true;
      }
      return false;
    },
    [expire],
  );
}

/** Load data once and on reload(). A 401 expires the session. */
export function useLoad<T>(loader: () => Promise<T>): {
  state: LoadState<T>;
  reload: () => void;
} {
  const guard = useAuthGuard();
  const [state, setState] = useState<LoadState<T>>({ status: "loading" });
  const [tick, setTick] = useState(0);
  const loaderRef = useRef(loader);
  loaderRef.current = loader;

  useEffect(() => {
    let cancelled = false;
    // A reload keeps the data on screen (and so the user's input in child components).
    setState((previous) => (previous.status === "ready" ? previous : { status: "loading" }));
    loaderRef
      .current()
      .then((data) => {
        if (!cancelled) {
          setState({ status: "ready", data });
        }
      })
      .catch((error: unknown) => {
        if (cancelled) {
          return;
        }
        guard(error);
        setState({ status: "error", error });
      });
    return () => {
      cancelled = true;
    };
  }, [tick, guard]);

  const reload = useCallback(() => setTick((value) => value + 1), []);
  return { state, reload };
}
