/**
 * Tiny History-API router (ADR-010: no router dependency). Paths are fixed; unknown paths fall
 * back to the playground.
 */
import { useSyncExternalStore } from "react";

export type RouteId = "playground" | "overview" | "policy" | "providers" | "keys" | "audit";

export const ROUTES: ReadonlyArray<{ id: RouteId; path: string }> = [
  { id: "playground", path: "/" },
  { id: "overview", path: "/overview" },
  { id: "policy", path: "/policy" },
  { id: "providers", path: "/providers" },
  { id: "keys", path: "/keys" },
  { id: "audit", path: "/audit" },
];

const listeners = new Set<() => void>();

function notify(): void {
  for (const listener of listeners) {
    listener();
  }
}

window.addEventListener("popstate", notify);

export function navigate(path: string): void {
  if (path !== window.location.pathname) {
    window.history.pushState(null, "", path);
    notify();
  }
}

export function routeFor(pathname: string): RouteId {
  return ROUTES.find((route) => route.path === pathname)?.id ?? "playground";
}

export function pathFor(id: RouteId): string {
  return ROUTES.find((route) => route.id === id)?.path ?? "/";
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

export function useRoute(): RouteId {
  const pathname = useSyncExternalStore(subscribe, () => window.location.pathname);
  return routeFor(pathname);
}
