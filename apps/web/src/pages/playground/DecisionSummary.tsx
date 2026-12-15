import type { CategoryCounts, PrivacyDecision } from "../../api/types";
import { de } from "../../texts/de";
import { fmt } from "../../texts/format";

export type CategoryKey = keyof CategoryCounts;

const CATEGORY_ORDER: readonly CategoryKey[] = [
  "SECRET",
  "HIGH_RISK",
  "CH_ID",
  "FINANCIAL",
  "CONTACT",
  "PERSON",
  "CONFIDENTIAL",
  "UNKNOWN",
];

type DecisionKey = "BLOCK" | "REDACT" | "PSEUDONYMIZE" | "ALLOW";

const DECISION_KEY: Record<PrivacyDecision, DecisionKey> = {
  block: "BLOCK",
  redact: "REDACT",
  pseudonymize: "PSEUDONYMIZE",
  allow: "ALLOW",
};

/** Entries with a count above zero, in a fixed order. Counts only, never values. */
export function categoryEntries(counts: CategoryCounts | undefined): Array<[CategoryKey, number]> {
  const entries: Array<[CategoryKey, number]> = [];
  for (const key of CATEGORY_ORDER) {
    const count = counts?.[key];
    if (typeof count === "number" && count > 0) {
      entries.push([key, count]);
    }
  }
  return entries;
}

export function categoryList(counts: CategoryCounts | undefined): string {
  return categoryEntries(counts)
    .map(([key, count]) => fmt(de.categories.itemCount, { name: de.categories[key].label, count }))
    .join(de.categories.separator);
}

export function DecisionBadge({ decision }: { decision: PrivacyDecision }) {
  const key = DECISION_KEY[decision];
  return (
    <span className={`badge badge--${decision === "pseudonymize" ? "pseudonymize" : decision}`}>
      {de.decisions[key].status}
    </span>
  );
}

export function CategoryChips({ counts }: { counts: CategoryCounts | undefined }) {
  const entries = categoryEntries(counts);
  if (entries.length === 0) {
    return <p className="muted">{de.categories.noneDetected}</p>;
  }
  return (
    <ul className="count-list" aria-label={de.playground.preview.categoriesTitle}>
      {entries.map(([key, count]) => (
        <li key={key}>
          <span>{de.categories[key].label}</span>
          {/* Read as "Finanzangaben: 1"; shown as two columns. */}
          <span className="vh">: </span>
          <span className="count-list__value">{count}</span>
        </li>
      ))}
    </ul>
  );
}

export function decisionDescription(decision: PrivacyDecision): string {
  return de.decisions[DECISION_KEY[decision]].description;
}
