import type { PolicyDefinition, PolicyEntity } from "../../api/types";

export const ACTIONS = ["block", "redact", "pseudonymize", "allow"] as const;
export type Action = (typeof ACTIONS)[number];

/** Strength of an action: a higher value is stricter. */
export const STRENGTH: Record<Action, number> = { allow: 0, pseudonymize: 1, redact: 2, block: 3 };

export const ENTITIES: readonly PolicyEntity[] = [
  "SECRET",
  "HIGH_RISK",
  "CH_AHV",
  "IBAN",
  "PAYMENT_CARD",
  "EMAIL",
  "PHONE",
  "ADDRESS",
  "IP_ADDRESS",
  "PERSON",
  "CONFIDENTIAL",
];

/** Platform minimum (INV-31): these entities are always blocked and cannot be edited. */
export const LOCKED_ENTITIES: ReadonlySet<PolicyEntity> = new Set<PolicyEntity>([
  "SECRET",
  "HIGH_RISK",
  "CH_AHV",
]);

export const TERM_MIN = 2;
export const TERM_MAX = 64;
export const TERMS_MAX = 50;
const DEFAULT_THRESHOLD = 0.5;

export type ActionChoice = Action | "";

export interface Draft {
  actions: Record<PolicyEntity, ActionChoice>;
  terms: string[];
}

export function isAction(value: string): value is Action {
  return (ACTIONS as readonly string[]).includes(value);
}

export function draftFromDefinition(definition: PolicyDefinition): Draft {
  const actions = {} as Record<PolicyEntity, ActionChoice>;
  for (const entity of ENTITIES) {
    actions[entity] = LOCKED_ENTITIES.has(entity) ? "block" : "";
  }
  for (const rule of definition.rules) {
    actions[rule.entity] = LOCKED_ENTITIES.has(rule.entity) ? "block" : rule.action;
  }
  return { actions, terms: [...definition.custom_terms] };
}

export function activeAction(definition: PolicyDefinition, entity: PolicyEntity): Action | null {
  return definition.rules.find((rule) => rule.entity === entity)?.action ?? null;
}

/** "unchanged" | "stricter" | "relaxed", or null when the active version has no rule. */
export function changeOf(
  definition: PolicyDefinition,
  entity: PolicyEntity,
  draft: ActionChoice,
): "unchanged" | "stricter" | "relaxed" | null {
  const current = activeAction(definition, entity);
  if (current === null || draft === "") {
    return null;
  }
  if (current === draft) {
    return "unchanged";
  }
  return STRENGTH[draft] > STRENGTH[current] ? "stricter" : "relaxed";
}

export function isDirty(definition: PolicyDefinition, draft: Draft): boolean {
  const base = draftFromDefinition(definition);
  const sameTerms =
    base.terms.length === draft.terms.length && base.terms.every((t, i) => t === draft.terms[i]);
  return !sameTerms || ENTITIES.some((entity) => base.actions[entity] !== draft.actions[entity]);
}

/** Entities the user still has to decide (no rule in the active version and nothing chosen). */
export function missingEntities(draft: Draft): PolicyEntity[] {
  return ENTITIES.filter((entity) => draft.actions[entity] === "");
}

/**
 * Build the definition to send. Rule order follows the active version, new entities come
 * last; `order` maps a rule index (as used in error pointers) back to its entity.
 */
export function buildDefinition(
  base: PolicyDefinition,
  draft: Draft,
): { definition: PolicyDefinition; order: PolicyEntity[] } {
  const order: PolicyEntity[] = [];
  const rules: PolicyDefinition["rules"] = [];
  const known = new Map(base.rules.map((rule) => [rule.entity, rule.threshold]));
  const sequence = [...base.rules.map((rule) => rule.entity), ...ENTITIES];
  for (const entity of sequence) {
    if (order.includes(entity)) {
      continue;
    }
    const action = draft.actions[entity];
    if (action === "") {
      continue;
    }
    order.push(entity);
    rules.push({ entity, action, threshold: known.get(entity) ?? DEFAULT_THRESHOLD });
  }
  return { definition: { ...base, rules, custom_terms: [...draft.terms] }, order };
}

export type TermError =
  | "errorEmpty"
  | "errorTooShort"
  | "errorTooLong"
  | "errorTooMany"
  | "errorDuplicate";

function length(text: string): number {
  return [...text].length;
}

/** Client-side check of a new term. The server stays authoritative. */
export function checkTerm(raw: string, existing: readonly string[]): TermError | null {
  const term = raw.trim();
  if (term === "") {
    return "errorEmpty";
  }
  if (existing.length >= TERMS_MAX) {
    return "errorTooMany";
  }
  if (length(term) < TERM_MIN) {
    return "errorTooShort";
  }
  if (length(term) > TERM_MAX) {
    return "errorTooLong";
  }
  const lower = term.toLocaleLowerCase("de-CH");
  if (existing.some((other) => other.toLocaleLowerCase("de-CH") === lower)) {
    return "errorDuplicate";
  }
  return null;
}

export type PointerTarget =
  | { kind: "rule"; index: number }
  | { kind: "term"; index: number }
  | { kind: "other" };

/** Interpret an error pointer such as /definition/rules/2/action. Values are never read. */
export function parsePointer(param: string | undefined): PointerTarget {
  const rule = /^\/definition\/rules\/(\d{1,3})(\/[a-z_]+)?$/.exec(param ?? "");
  if (rule?.[1] !== undefined) {
    return { kind: "rule", index: Number.parseInt(rule[1], 10) };
  }
  const term = /^\/definition\/custom_terms\/(\d{1,3})$/.exec(param ?? "");
  if (term?.[1] !== undefined) {
    return { kind: "term", index: Number.parseInt(term[1], 10) };
  }
  return { kind: "other" };
}
