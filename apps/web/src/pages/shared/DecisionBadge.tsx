import { de } from "../../texts/de";

const DECISIONS = ["BLOCK", "REDACT", "PSEUDONYMIZE", "ALLOW"] as const;
export type DecisionKey = (typeof DECISIONS)[number];

export function decisionKey(value: string | undefined): DecisionKey | null {
  const upper = value?.toUpperCase();
  return DECISIONS.find((key) => key === upper) ?? null;
}

const CLASS: Record<DecisionKey, string> = {
  BLOCK: "badge badge--block",
  REDACT: "badge badge--redact",
  PSEUDONYMIZE: "badge badge--pseudonymize",
  ALLOW: "badge badge--allow",
};

/** Decision badge: always a word, line style as second signal (see base.css). */
export function DecisionBadge({ decision }: { decision: string | undefined }) {
  const key = decisionKey(decision);
  if (key === null) {
    return <span className="muted">–</span>;
  }
  return <span className={CLASS[key]}>{de.decisions[key].status}</span>;
}

/** Verb form of a decision for selects, for example "Sperren". Takes the lower case API value. */
export function actionLabel(action: string): string {
  const key = decisionKey(action);
  return key === null ? action : de.decisions[key].action;
}

/** Status word of a decision, for example "Gesperrt". */
export function decisionStatus(action: string): string {
  const key = decisionKey(action);
  return key === null ? action : de.decisions[key].status;
}
