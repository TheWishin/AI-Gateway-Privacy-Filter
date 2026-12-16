/**
 * Synthetic demo texts from tests/fixtures/demo/scenarios.json (the same file the demo script
 * uses). Secret formats are stored in parts and only joined here, at runtime.
 */
import raw from "../../fixtures/demo/scenarios.json";

export interface Scenario {
  id: string;
  title: string;
  input: string;
  expectedDecision: string;
  expectedCategories: Record<string, number>;
  expectedTransformed: string | null;
}

interface RawScenario {
  id: string;
  title: string;
  input?: string;
  input_parts?: string[];
  expected_decision: string;
  expected_categories: Record<string, number>;
  expected_transformed?: string;
}

const ALL = raw as unknown as RawScenario[];

export function scenario(id: string): Scenario {
  const found = ALL.find((entry) => entry.id === id);
  if (found === undefined) {
    throw new Error(`Szenario fehlt in scenarios.json: ${id}`);
  }
  const input = found.input ?? (found.input_parts ?? []).join("");
  if (input === "") {
    throw new Error(`Szenario ohne Eingabetext: ${id}`);
  }
  return {
    id: found.id,
    title: found.title,
    input,
    expectedDecision: found.expected_decision,
    expectedCategories: found.expected_categories,
    expectedTransformed: found.expected_transformed ?? null,
  };
}
