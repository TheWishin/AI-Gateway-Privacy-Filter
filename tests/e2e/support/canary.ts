/**
 * CL-07 browser storage probe (sink SK-13, profile P-WEB of
 * docs/quality/suiten/kanarien-lecktests.md): reads localStorage, sessionStorage, IndexedDB,
 * Cache Storage, service workers, cookies, the URL and the console, and searches them for
 * canary values in several encodings. Findings name the value and the place, never the value.
 */
import { expect } from "@playwright/test";
import type { Page } from "@playwright/test";

export interface Canary {
  /** Label used in findings; never the value itself. */
  label: string;
  value: string;
}

/** Shorter patterns give false alarms (gap L-05 of the canary suite). */
const MIN_PATTERN = 10;

function base64(bytes: Uint8Array): string {
  let binary = "";
  for (const byte of bytes) {
    binary += String.fromCharCode(byte);
  }
  return btoa(binary);
}

/**
 * Base64 patterns of a value at the three byte alignments it can have inside a longer encoded
 * text. Characters that mix in neighbouring bytes are cut off on both ends.
 */
function base64Forms(value: string): string[] {
  const forms: string[] = [];
  const cut = [0, 2, 3];
  for (let offset = 0; offset < 3; offset += 1) {
    const bytes = new TextEncoder().encode("x".repeat(offset) + value);
    const encoded = base64(bytes).replace(/=+$/, "");
    const pattern = encoded.slice(cut[offset] ?? 0, encoded.length - 2);
    if (pattern.length >= MIN_PATTERN) {
      forms.push(pattern);
    }
  }
  return forms;
}

/** Case-insensitive forms: raw, without separators, URL-encoded and form-encoded. */
function plainForms(value: string): Array<[string, string]> {
  const forms: Array<[string, string]> = [
    ["roh", value],
    ["ohne Trennzeichen", value.replace(/[\s.\-]/g, "")],
    ["URL-kodiert", encodeURIComponent(value)],
    ["Formular-kodiert", encodeURIComponent(value).replace(/%20/g, "+")],
  ];
  return forms.filter(([, needle]) => needle.length >= MIN_PATTERN);
}

/** Labels of all canaries found in `text`, with the encoding that matched. */
export function findCanaries(text: string, canaries: readonly Canary[]): string[] {
  const lower = text.toLowerCase();
  const hits: string[] = [];
  for (const { label, value } of canaries) {
    for (const [form, needle] of plainForms(value)) {
      if (lower.includes(needle.toLowerCase())) {
        hits.push(`${label} (${form})`);
      }
    }
    const encoded = base64Forms(value);
    if (encoded.some((needle) => text.includes(needle))) {
      hits.push(`${label} (Base64)`);
    }
    const urlSafe = encoded.map((needle) => needle.replace(/\+/g, "-").replace(/\//g, "_"));
    if (urlSafe.some((needle, index) => needle !== encoded[index] && text.includes(needle))) {
      hits.push(`${label} (Base64url)`);
    }
  }
  return hits;
}

export interface BrowserState {
  url: string;
  localStorage: string;
  sessionStorage: string;
  indexedDB: string;
  cacheStorage: string;
  serviceWorkers: number;
  cookies: string;
  /** Playwright's view of the context: cookies, localStorage and IndexedDB of every origin. */
  storageState: string;
}

/** Dump all browser-side stores of the page's origin and context. */
export async function readBrowserState(page: Page): Promise<BrowserState> {
  const inPage = await page.evaluate(async () => {
    const dumpStorage = (storage: Storage): string => {
      const entries: string[] = [];
      for (let index = 0; index < storage.length; index += 1) {
        const key = storage.key(index) ?? "";
        entries.push(`${key}=${storage.getItem(key) ?? ""}`);
      }
      return entries.join("\n");
    };
    const request = <T>(req: IDBRequest<T>): Promise<T> =>
      new Promise((resolve, reject) => {
        req.onsuccess = () => resolve(req.result);
        req.onerror = () => reject(req.error ?? new Error("IndexedDB"));
      });
    const databases: string[] = [];
    for (const info of await indexedDB.databases()) {
      if (info.name === undefined) {
        continue;
      }
      const name = info.name;
      const db = await new Promise<IDBDatabase>((resolve, reject) => {
        const open = indexedDB.open(name);
        open.onsuccess = () => resolve(open.result);
        open.onerror = () => reject(open.error ?? new Error("IndexedDB"));
      });
      for (const store of Array.from(db.objectStoreNames)) {
        const transaction = db.transaction(store, "readonly");
        const keys = await request(transaction.objectStore(store).getAllKeys());
        const values = await request(transaction.objectStore(store).getAll());
        databases.push(`${name}/${store}: ${JSON.stringify(keys)} ${JSON.stringify(values)}`);
      }
      db.close();
    }
    const caches: string[] = [];
    for (const cacheName of await window.caches.keys()) {
      const cache = await window.caches.open(cacheName);
      for (const entry of await cache.keys()) {
        const response = await cache.match(entry);
        caches.push(`${cacheName} ${entry.url} ${response === undefined ? "" : await response.text()}`);
      }
    }
    const workers = await navigator.serviceWorker.getRegistrations();
    return {
      url: window.location.href,
      localStorage: dumpStorage(window.localStorage),
      sessionStorage: dumpStorage(window.sessionStorage),
      indexedDB: databases.join("\n"),
      cacheStorage: caches.join("\n"),
      serviceWorkers: workers.length,
    };
  });
  const context = page.context();
  return {
    ...inPage,
    cookies: JSON.stringify(await context.cookies()),
    storageState: JSON.stringify(await context.storageState({ indexedDB: true })),
  };
}

/**
 * CL-07: no canary in any browser store, the URL, the console or (optionally) the DOM, and no
 * service worker. `extra` adds further sources such as collected console messages.
 */
export async function expectNoCanariesInBrowser(
  page: Page,
  canaries: readonly Canary[],
  where: string,
  extra: Record<string, string> = {},
): Promise<void> {
  const state = await readBrowserState(page);
  const sources: Record<string, string> = {
    URL: state.url,
    localStorage: state.localStorage,
    sessionStorage: state.sessionStorage,
    IndexedDB: state.indexedDB,
    "Cache Storage": state.cacheStorage,
    Cookies: state.cookies,
    storageState: state.storageState,
    ...extra,
  };
  const hits = Object.entries(sources).flatMap(([source, text]) =>
    findCanaries(text, canaries).map((hit) => `${hit} in ${source}`),
  );
  expect(hits, `CL-07 (${where}): Kanarienwerte im Browser gefunden`).toEqual([]);
  expect(state.serviceWorkers, `CL-07 (${where}): Service Worker registriert`).toBe(0);
}
