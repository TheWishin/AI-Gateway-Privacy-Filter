/**
 * Desktop look selection (D1-15).
 *
 * Sets `document.documentElement.dataset.look` to "mac" or "windows" before the
 * first render, so tokens.css can pick the matching look layer. Apple platforms
 * (macOS, iPadOS, iOS) get the mac look, every other platform the Windows look.
 *
 * Override: `?look=mac` or `?look=windows` is remembered in localStorage under
 * "gw-look"; `?look=auto` forgets it. Only the look name is stored, never
 * content. Unknown values are ignored, and storage errors (private mode,
 * blocked storage) fall back to detection.
 */

export type Look = "mac" | "windows";

export const LOOK_STORAGE_KEY = "gw-look";
export const LOOK_PARAM = "look";
const AUTO = "auto";

/** Navigator fields used for detection, all optional so tests can stub them. */
export interface PlatformHints {
  readonly userAgentData?: { readonly platform?: string } | undefined;
  readonly platform?: string;
  readonly userAgent?: string;
}

/** The subset of the Web Storage API this module uses. */
export interface LookStorage {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
  removeItem(key: string): void;
}

/** The subset of `window` this module uses. */
export interface LookWindow {
  readonly location: { readonly search: string };
  readonly navigator: PlatformHints;
  readonly localStorage: LookStorage;
}

const UA_CH_APPLE = /^(macos|ios|ipados)$/i;
const PLATFORM_APPLE = /^(mac|iphone|ipad|ipod)/i;
const USER_AGENT_APPLE = /Macintosh|Mac OS X|iPhone|iPad|iPod/;

export function isLook(value: unknown): value is Look {
  return value === "mac" || value === "windows";
}

/** Picks the look from platform hints; anything not clearly Apple is "windows". */
export function detectLook(nav: PlatformHints | undefined): Look {
  const hinted = nav?.userAgentData?.platform;
  if (typeof hinted === "string" && hinted.trim() !== "") {
    return UA_CH_APPLE.test(hinted.trim()) ? "mac" : "windows";
  }
  const platform = typeof nav?.platform === "string" ? nav.platform : "";
  const userAgent = typeof nav?.userAgent === "string" ? nav.userAgent : "";
  return PLATFORM_APPLE.test(platform) || USER_AGENT_APPLE.test(userAgent) ? "mac" : "windows";
}

function quietly<T>(action: () => T): T | undefined {
  try {
    return action();
  } catch {
    return undefined;
  }
}

/** Resolves the look from the URL override, the remembered choice and detection. */
export function resolveLook(
  search: string,
  storage: LookStorage | null,
  nav: PlatformHints | undefined,
): Look {
  const requested = new URLSearchParams(search).get(LOOK_PARAM);
  if (requested === AUTO) {
    quietly(() => storage?.removeItem(LOOK_STORAGE_KEY));
    return detectLook(nav);
  }
  if (isLook(requested)) {
    quietly(() => storage?.setItem(LOOK_STORAGE_KEY, requested));
    return requested;
  }
  const remembered = quietly(() => storage?.getItem(LOOK_STORAGE_KEY));
  return isLook(remembered) ? remembered : detectLook(nav);
}

/** Sets `data-look` on the root element. Call once before the first render. */
export function applyLook(doc: Document = document, win: LookWindow = window): Look {
  // sast-allow browser-storage: stores only the look name ("mac" or "windows"), never content (D1-15)
  const storage = quietly(() => win.localStorage) ?? null;
  const look = resolveLook(win.location.search, storage, win.navigator);
  doc.documentElement.dataset.look = look;
  return look;
}
