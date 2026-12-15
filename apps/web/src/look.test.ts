import { afterEach, describe, expect, it } from "vitest";
import { LOOK_STORAGE_KEY, applyLook, detectLook, isLook, resolveLook } from "./look";
import type { LookStorage, LookWindow, PlatformHints } from "./look";

const MAC_UA =
  "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15";
const WINDOWS_UA =
  "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36";
const LINUX_UA = "Mozilla/5.0 (X11; Linux x86_64; rv:121.0) Gecko/20100101 Firefox/121.0";
const ANDROID_UA =
  "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36";
const IPHONE_UA =
  "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148";

const MAC: PlatformHints = { platform: "MacIntel", userAgent: MAC_UA };
const WINDOWS: PlatformHints = { platform: "Win32", userAgent: WINDOWS_UA };

class MemoryStorage implements LookStorage {
  readonly values = new Map<string, string>();
  readonly writes: string[] = [];

  getItem(key: string): string | null {
    return this.values.get(key) ?? null;
  }

  setItem(key: string, value: string): void {
    this.writes.push(value);
    this.values.set(key, value);
  }

  removeItem(key: string): void {
    this.values.delete(key);
  }
}

class BrokenStorage implements LookStorage {
  getItem(): string | null {
    throw new Error("storage blocked");
  }

  setItem(): void {
    throw new Error("storage blocked");
  }

  removeItem(): void {
    throw new Error("storage blocked");
  }
}

describe("detectLook", () => {
  it.each([
    ["macOS via client hints", { userAgentData: { platform: "macOS" }, platform: "", userAgent: "" }],
    ["Mac platform", MAC],
    ["iPadOS in desktop mode", { platform: "MacIntel", userAgent: MAC_UA }],
    ["iPad platform", { platform: "iPad", userAgent: "" }],
    ["iPhone user agent only", { platform: "", userAgent: IPHONE_UA }],
  ])("returns mac for %s", (_name, nav: PlatformHints) => {
    expect(detectLook(nav)).toBe("mac");
  });

  it.each([
    ["Windows via client hints", { userAgentData: { platform: "Windows" }, platform: "Win32", userAgent: WINDOWS_UA }],
    ["Windows platform", WINDOWS],
    ["Linux", { platform: "Linux x86_64", userAgent: LINUX_UA }],
    ["Android via client hints", { userAgentData: { platform: "Android" }, platform: "Linux armv8l", userAgent: ANDROID_UA }],
    ["Chrome OS via client hints", { userAgentData: { platform: "Chrome OS" } }],
    ["empty hints", { platform: "", userAgent: "" }],
    ["no hints at all", {}],
  ])("returns windows for %s", (_name, nav: PlatformHints) => {
    expect(detectLook(nav)).toBe("windows");
  });

  it("returns windows without a navigator", () => {
    expect(detectLook(undefined)).toBe("windows");
  });

  it("prefers client hints over a contradicting user agent", () => {
    expect(detectLook({ userAgentData: { platform: "Windows" }, platform: "MacIntel", userAgent: MAC_UA })).toBe(
      "windows",
    );
  });

  it("falls back to platform and user agent when client hints are empty", () => {
    expect(detectLook({ userAgentData: { platform: "  " }, platform: "MacIntel", userAgent: MAC_UA })).toBe("mac");
  });
});

describe("resolveLook", () => {
  it("uses detection when nothing is requested or remembered", () => {
    const storage = new MemoryStorage();
    expect(resolveLook("", storage, MAC)).toBe("mac");
    expect(resolveLook("", storage, WINDOWS)).toBe("windows");
    expect(storage.writes).toEqual([]);
  });

  it.each(["mac", "windows"] as const)("remembers the override ?look=%s", (look) => {
    const storage = new MemoryStorage();
    const other = look === "mac" ? WINDOWS : MAC;
    expect(resolveLook(`?look=${look}`, storage, other)).toBe(look);
    expect(storage.getItem(LOOK_STORAGE_KEY)).toBe(look);
    expect(resolveLook("", storage, other)).toBe(look);
  });

  it("forgets the override with ?look=auto", () => {
    const storage = new MemoryStorage();
    storage.values.set(LOOK_STORAGE_KEY, "mac");
    expect(resolveLook("?look=auto", storage, WINDOWS)).toBe("windows");
    expect(storage.getItem(LOOK_STORAGE_KEY)).toBeNull();
    expect(resolveLook("", storage, WINDOWS)).toBe("windows");
  });

  it("keeps other query parameters out of the decision", () => {
    const storage = new MemoryStorage();
    expect(resolveLook("?tab=2&look=mac&x=1", storage, WINDOWS)).toBe("mac");
  });

  it.each(["Mac", "WINDOWS", "linux", "", "mac ", "windows;", "<b>"])(
    "ignores the invalid override %j",
    (value) => {
      const storage = new MemoryStorage();
      storage.values.set(LOOK_STORAGE_KEY, "mac");
      expect(resolveLook(`?look=${encodeURIComponent(value)}`, storage, WINDOWS)).toBe("mac");
      expect(storage.writes).toEqual([]);
      expect(storage.getItem(LOOK_STORAGE_KEY)).toBe("mac");
    },
  );

  it.each(["auto", "Mac", "dark", "", "windows "])("ignores the invalid stored value %j", (value) => {
    const storage = new MemoryStorage();
    storage.values.set(LOOK_STORAGE_KEY, value);
    expect(resolveLook("", storage, MAC)).toBe("mac");
    expect(resolveLook("", storage, WINDOWS)).toBe("windows");
  });

  it("works without storage", () => {
    expect(resolveLook("?look=mac", null, WINDOWS)).toBe("mac");
    expect(resolveLook("?look=auto", null, MAC)).toBe("mac");
    expect(resolveLook("", null, WINDOWS)).toBe("windows");
  });

  it("survives storage that throws on every access", () => {
    const storage = new BrokenStorage();
    expect(resolveLook("?look=mac", storage, WINDOWS)).toBe("mac");
    expect(resolveLook("?look=auto", storage, WINDOWS)).toBe("windows");
    expect(resolveLook("", storage, MAC)).toBe("mac");
  });

  it("never stores anything but a valid look for random overrides", () => {
    // Deterministic pseudo-random strings (linear congruential generator, fixed seed).
    let seed = 20261215;
    const next = (): number => {
      seed = (seed * 1103515245 + 12345) % 2147483648;
      return seed;
    };
    const alphabet = "abcdefghijklmnopqrstuvwxyzMW0123456789 -_=&?%";
    for (let round = 0; round < 300; round += 1) {
      const length = next() % 9;
      let value = "";
      for (let i = 0; i < length; i += 1) {
        value += alphabet[next() % alphabet.length];
      }
      const storage = new MemoryStorage();
      const look = resolveLook(`?look=${encodeURIComponent(value)}`, storage, WINDOWS);
      expect(isLook(look)).toBe(true);
      for (const written of storage.writes) {
        expect(isLook(written)).toBe(true);
      }
      if (!isLook(value) && value !== "auto") {
        expect(look).toBe("windows");
        expect(storage.writes).toEqual([]);
      }
    }
  });
});

describe("applyLook", () => {
  afterEach(() => {
    delete document.documentElement.dataset.look;
  });

  function fakeWindow(search: string, storage: LookStorage, nav: PlatformHints): LookWindow {
    return { location: { search }, localStorage: storage, navigator: nav };
  }

  it("sets data-look on the root element", () => {
    expect(applyLook(document, fakeWindow("", new MemoryStorage(), MAC))).toBe("mac");
    expect(document.documentElement.dataset.look).toBe("mac");
    expect(applyLook(document, fakeWindow("", new MemoryStorage(), WINDOWS))).toBe("windows");
    expect(document.documentElement.getAttribute("data-look")).toBe("windows");
  });

  it("applies and remembers a URL override", () => {
    const storage = new MemoryStorage();
    applyLook(document, fakeWindow("?look=windows", storage, MAC));
    expect(document.documentElement.dataset.look).toBe("windows");
    expect(storage.getItem(LOOK_STORAGE_KEY)).toBe("windows");
  });

  it("falls back to detection when reading localStorage throws", () => {
    const win = {
      location: { search: "" },
      navigator: MAC,
      get localStorage(): LookStorage {
        throw new Error("SecurityError");
      },
    } satisfies LookWindow;
    expect(applyLook(document, win)).toBe("mac");
    expect(document.documentElement.dataset.look).toBe("mac");
  });
});
