import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { PlaceholderText, countPlaceholders, splitPlaceholders } from "./PlaceholderText";

describe("PlaceholderText", () => {
  it("marks numbered, redacted and unknown placeholders", () => {
    const { container } = render(
      <PlaceholderText text="[PERSON_1] schreibt an [EMAIL_2], IBAN [REDACTED], [UNBEKANNT]." />,
    );
    const marks = Array.from(container.querySelectorAll(".ph")).map((node) => node.className);
    expect(marks).toEqual(["ph", "ph", "ph ph--redacted", "ph ph--unknown"]);
    expect(container.textContent).toBe(
      "[PERSON_1] schreibt an [EMAIL_2], IBAN [REDACTED], [UNBEKANNT].",
    );
  });

  it("renders markup as text, never as elements", () => {
    const { container } = render(
      <PlaceholderText text={'<script>window.x=1</script><img src=x onerror="y()"> [PERSON_1]'} />,
    );
    expect(container.querySelector("script")).toBeNull();
    expect(container.querySelector("img")).toBeNull();
    expect(container.textContent).toContain("<script>window.x=1</script>");
  });

  it("ignores lookalikes", () => {
    const parts = splitPlaceholders("[person_1] [PERSON_] [PERSON] [ REDACTED ]");
    expect(parts).toHaveLength(1);
    expect(parts[0]?.kind).toBe("text");
  });

  it("handles empty text and counts", () => {
    expect(splitPlaceholders("")).toEqual([]);
    expect(countPlaceholders("[PERSON_1] [PERSON_1] [REDACTED] [UNBEKANNT]")).toEqual({
      numbered: 2,
      redacted: 1,
      unknown: 1,
    });
  });
});

describe("splitPlaceholders properties", () => {
  it("keeps every character, for seeded pseudo-random inputs", () => {
    const pieces = ["[PERSON_1]", "[REDACTED]", "[UNBEKANNT]", "[", "]", "_1", "<b>", " ", "Anna", "\n"];
    let seed = 7;
    const next = () => {
      seed = (seed * 1103515245 + 12345) % 2147483648;
      return seed;
    };
    for (let run = 0; run < 200; run += 1) {
      let text = "";
      for (let i = 0; i < 12; i += 1) {
        text += pieces[next() % pieces.length];
      }
      expect(splitPlaceholders(text).map((part) => part.text).join("")).toBe(text);
    }
  });
});
