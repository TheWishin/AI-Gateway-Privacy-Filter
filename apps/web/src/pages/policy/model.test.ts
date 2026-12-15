import { describe, expect, it } from "vitest";
import type { PolicyDefinition } from "../../api/types";
import { buildDefinition, checkTerm, draftFromDefinition, parsePointer } from "./model";

const DEFINITION: PolicyDefinition = {
  schema_version: 2,
  mode: "enforce",
  route: "external-approved",
  supported_languages: ["de"],
  unknown_language: "block",
  rules: [
    { entity: "SECRET", action: "block", threshold: 0.35 },
    { entity: "PERSON", action: "pseudonymize", threshold: 0.6 },
  ],
  custom_terms: ["Nordlicht"],
  uncertain: "block",
  unknown_content: "block",
  output_mode: "enforce",
};

describe("checkTerm", () => {
  it("accepts a normal term", () => expect(checkTerm("Projekt Nordlicht", [])).toBeNull());
  it("trims before checking", () => expect(checkTerm("  ab  ", [])).toBeNull());
  it.each([
    ["", "errorEmpty"],
    ["   ", "errorEmpty"],
    ["a", "errorTooShort"],
    ["x".repeat(65), "errorTooLong"],
  ])("rejects %j", (raw, error) => expect(checkTerm(raw, [])).toBe(error));
  it("accepts the length limits 2 and 64", () => {
    expect(checkTerm("ab", [])).toBeNull();
    expect(checkTerm("x".repeat(64), [])).toBeNull();
  });
  it("counts characters, not UTF-16 units", () => {
    expect(checkTerm("\u{1F600}\u{1F600}", [])).toBeNull();
  });
  it("rejects duplicates regardless of case", () => {
    expect(checkTerm("nordlicht", ["Nordlicht"])).toBe("errorDuplicate");
  });
  it("rejects the 51st term", () => {
    const fifty = Array.from({ length: 50 }, (_, i) => `term-${i}`);
    expect(checkTerm("neu-term", fifty)).toBe("errorTooMany");
    expect(checkTerm("neu-term", fifty.slice(1))).toBeNull();
  });
});

describe("parsePointer", () => {
  it("maps rule and term pointers", () => {
    expect(parsePointer("/definition/rules/2/action")).toEqual({ kind: "rule", index: 2 });
    expect(parsePointer("/definition/rules/10")).toEqual({ kind: "rule", index: 10 });
    expect(parsePointer("/definition/custom_terms/3")).toEqual({ kind: "term", index: 3 });
  });
  it.each([undefined, "", "/definition", "/definition/rules/x", "/definition/rules/1/../x", "rules/1"])(
    "ignores %j",
    (param) => expect(parsePointer(param)).toEqual({ kind: "other" }),
  );
});

describe("buildDefinition", () => {
  it("keeps the order and thresholds of the active version and appends new entities", () => {
    const draft = draftFromDefinition(DEFINITION);
    draft.actions.PERSON = "redact";
    draft.actions.EMAIL = "pseudonymize";
    const { definition, order } = buildDefinition(DEFINITION, draft);
    expect(order.slice(0, 2)).toEqual(["SECRET", "PERSON"]);
    expect(definition.rules[1]).toEqual({ entity: "PERSON", action: "redact", threshold: 0.6 });
    expect(definition.rules.find((r) => r.entity === "EMAIL")?.threshold).toBe(0.5);
    // Locked entities are always blocked, even when the active version lacks them.
    expect(definition.rules.find((r) => r.entity === "CH_AHV")?.action).toBe("block");
    expect(definition.custom_terms).toEqual(["Nordlicht"]);
  });

  it("forces the platform minimum to block even if the active version says otherwise", () => {
    const weak = { ...DEFINITION, rules: [{ entity: "SECRET" as const, action: "allow" as const, threshold: 0.3 }] };
    const draft = draftFromDefinition(weak);
    expect(draft.actions.SECRET).toBe("block");
  });
});
