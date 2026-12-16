/**
 * Fill {name} placeholders of a text template. Values are inserted as plain text; the result
 * is rendered by React as text, never as HTML. Unknown placeholders stay visible on purpose.
 */
export function fmt(template: string, values: Record<string, string | number> = {}): string {
  return template.replace(/\{([a-z_]+)\}/g, (match, name: string) =>
    Object.prototype.hasOwnProperty.call(values, name) ? String(values[name]) : match,
  );
}

/** Pick the _one or _other variant of a plural pair and fill {count}. */
export function plural(
  pair: { readonly one: string; readonly other: string },
  count: number,
  values: Record<string, string | number> = {},
): string {
  return fmt(count === 1 ? pair.one : pair.other, { ...values, count });
}
