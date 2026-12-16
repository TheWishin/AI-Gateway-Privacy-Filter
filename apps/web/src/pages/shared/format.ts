const dateTime = new Intl.DateTimeFormat("de-CH", { dateStyle: "short", timeStyle: "medium" });
const dateOnly = new Intl.DateTimeFormat("de-CH", { dateStyle: "medium" });

/** Local date and time of an ISO timestamp; an unparsable value is shown as "–". */
export function formatDateTime(iso: string | null | undefined): string {
  if (iso === null || iso === undefined) {
    return "–";
  }
  const date = new Date(iso);
  return Number.isNaN(date.getTime()) ? "–" : dateTime.format(date);
}

export function formatDate(iso: string | null | undefined): string {
  if (iso === null || iso === undefined) {
    return "–";
  }
  const date = new Date(iso);
  return Number.isNaN(date.getTime()) ? "–" : dateOnly.format(date);
}

export function localTimeZone(): string {
  return Intl.DateTimeFormat().resolvedOptions().timeZone;
}

export function formatNumber(value: number): string {
  return new Intl.NumberFormat("de-CH").format(value);
}

/** Percentage with one decimal; the input is a ratio from 0 to 1. */
export function formatPercent(ratio: number): string {
  return new Intl.NumberFormat("de-CH", { style: "percent", maximumFractionDigits: 1 }).format(
    ratio,
  );
}
