import { describe, expect, it } from "vitest";
import shell from "../index.html?raw";

/** LP-11 (UX-112): the whole console is closed to the browser's page translation. */
describe("index.html", () => {
  const doc = new DOMParser().parseFromString(shell, "text/html");

  it("marks the document as German and not translatable", () => {
    const root = doc.documentElement;
    expect(root.getAttribute("lang")).toBe("de-CH");
    expect(root.getAttribute("translate")).toBe("no");
    expect(root.translate).toBe(false);
  });

  it("asks Google Translate not to offer a translation", () => {
    const meta = doc.head.querySelectorAll('meta[name="google"]');
    expect(meta).toHaveLength(1);
    expect(meta[0]?.getAttribute("content")).toBe("notranslate");
  });
});
