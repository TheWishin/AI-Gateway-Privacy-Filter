import { Fragment } from "react";

/** Numbered placeholder such as [PERSON_1], [REDACTED] or [UNBEKANNT]. */
const PLACEHOLDER = /\[(?:REDACTED|UNBEKANNT|[A-Z][A-Z_]*_\d+)\]/g;

export interface TextPart {
  text: string;
  kind: "text" | "numbered" | "redacted" | "unknown";
}

/** Split text into plain parts and placeholder parts. Pure, no HTML involved. */
export function splitPlaceholders(text: string): TextPart[] {
  const parts: TextPart[] = [];
  let last = 0;
  for (const match of text.matchAll(PLACEHOLDER)) {
    const index = match.index;
    if (index > last) {
      parts.push({ text: text.slice(last, index), kind: "text" });
    }
    const value = match[0];
    parts.push({
      text: value,
      kind: value === "[REDACTED]" ? "redacted" : value === "[UNBEKANNT]" ? "unknown" : "numbered",
    });
    last = index + value.length;
  }
  if (last < text.length) {
    parts.push({ text: text.slice(last), kind: "text" });
  }
  return parts;
}

export function countPlaceholders(text: string): { numbered: number; redacted: number; unknown: number } {
  const counts = { numbered: 0, redacted: 0, unknown: 0 };
  for (const part of splitPlaceholders(text)) {
    if (part.kind !== "text") {
      counts[part.kind] += 1;
    }
  }
  return counts;
}

const CLASS: Record<Exclude<TextPart["kind"], "text">, string> = {
  numbered: "ph",
  redacted: "ph ph--redacted",
  unknown: "ph ph--unknown",
};

/** Renders text as React text nodes (always escaped) with placeholders marked. */
export function PlaceholderText({ text }: { text: string }) {
  return (
    <>
      {splitPlaceholders(text).map((part, index) =>
        part.kind === "text" ? (
          <Fragment key={index}>{part.text}</Fragment>
        ) : (
          <span key={index} className={CLASS[part.kind]}>
            {part.text}
          </span>
        ),
      )}
    </>
  );
}
