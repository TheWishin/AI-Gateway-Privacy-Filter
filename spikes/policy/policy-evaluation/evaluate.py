#!/usr/bin/env python3
"""Spike: deterministic policy evaluation (precedence, overlap resolution, overall decision).

Throwaway validation code for the concept phase. Not product code.
Standard library only. Usage:

    python3 evaluate.py            # run all checks (tables, cases, permutations, properties)

Specification: docs/design/pipeline/policy/auswertungssemantik.md (rules R1 to R12).
"""
from __future__ import annotations

import itertools
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

# R4: BLOCK > REDACT > PSEUDONYMIZE > ALLOW
RANK = {"allow": 0, "pseudonymize": 1, "redact": 2, "block": 3}
SOURCES = ("rule", "model")
BASELINES = ("allow", "block")


class ContractError(ValueError):
    """Input violates the evaluation contract (R12). The caller must fail closed."""


def stronger(a: str, b: str) -> str:
    """R4: the stronger of two actions."""
    return a if RANK[a] >= RANK[b] else b


def _check_policy(policy: dict) -> dict:
    if not isinstance(policy, dict):
        raise ContractError("policy must be an object")
    if policy.get("uncertain") not in RANK:
        raise ContractError("policy.uncertain must be one of the four actions")
    if not isinstance(policy.get("rules"), list):
        raise ContractError("policy.rules must be a list")
    rules: dict = {}
    for rule in policy["rules"]:
        if not isinstance(rule, dict):
            raise ContractError("each rule must be an object")
        entity, action, threshold = rule.get("entity"), rule.get("action"), rule.get("threshold")
        if not isinstance(entity, str) or not entity:
            raise ContractError("rule.entity must be a non-empty string")
        if entity in rules:
            raise ContractError("duplicate rule for one entity")
        if action not in RANK:
            raise ContractError("rule.action must be one of the four actions")
        if isinstance(threshold, bool) or not isinstance(threshold, (int, float)) or not 0 <= threshold <= 1:
            raise ContractError("rule.threshold must be a number in [0, 1]")
        rules[entity] = (action, threshold)
    floor = policy.get("platform_minimum", {})
    if not isinstance(floor, dict) or any(
            not isinstance(k, str) or not k or v not in RANK for k, v in floor.items()):
        raise ContractError("policy.platform_minimum must map entity names to actions")
    return rules


def _platform_minimum(policy: dict) -> dict:
    return policy.get("platform_minimum", {})


def _check_hit(hit: dict) -> None:
    if not isinstance(hit, dict) or set(hit) !={"type", "start", "end", "source", "confidence"}:
        raise ContractError("hit must have exactly: type, start, end, source, confidence")
    if not isinstance(hit["type"], str) or not hit["type"]:
        raise ContractError("hit.type must be a non-empty string")
    start, end = hit["start"], hit["end"]
    if isinstance(start, bool) or isinstance(end, bool) or not isinstance(start, int) or not isinstance(end, int):
        raise ContractError("hit.start and hit.end must be integers")
    if not 0 <= start < end:
        raise ContractError("hit span must satisfy 0 <= start < end")
    if hit["source"] not in SOURCES:
        raise ContractError("hit.source must be 'rule' or 'model'")
    conf = hit["confidence"]
    if isinstance(conf, bool) or not isinstance(conf, (int, float)) or not 0 <= conf <= 1:
        raise ContractError("hit.confidence must be a number in [0, 1]")


def hit_action(rules: dict, uncertain: str, hit: dict, floor: dict | None = None) -> str:
    """R2, R3, R4, R5: action of a single hit. The source does not influence the action."""
    rule = rules.get(hit["type"])
    if rule is None:
        return "block"  # R2: deny by default
    action, threshold = rule
    if hit["confidence"] < threshold:
        action = stronger(action, uncertain)  # R3: low confidence never weakens
    return stronger(action, (floor or {}).get(hit["type"], "allow"))  # R4: platform minimum (INV-31)


def _winner_key(item: tuple) -> tuple:
    """R7: total order; the smallest key wins."""
    hit, action = item
    return (
        -RANK[action],                      # 1. strongest action
        -(hit["end"] - hit["start"]),       # 2. longest span
        SOURCES.index(hit["source"]),       # 3. rule before model
        hit["start"],                       # 4. smaller start offset
        hit["type"],                        # 5. type, ascending by code point
        -hit["confidence"],                 # 6. higher confidence
    )


def evaluate(policy: dict, hits: list, baseline_decision: str) -> dict:
    """R1: pure function. Returns {"decision": ..., "segments": [...]}."""
    if baseline_decision not in BASELINES:
        raise ContractError("baseline_decision must be 'allow' or 'block'")
    rules = _check_policy(policy)
    if not isinstance(hits, list):
        raise ContractError("hits must be a list")
    for hit in hits:
        _check_hit(hit)

    floor = _platform_minimum(policy)
    rated = [(hit, hit_action(rules, policy["uncertain"], hit, floor)) for hit in hits]

    # R9, R10: overall decision is the maximum over all hit actions and the baseline.
    decision = baseline_decision
    for _, action in rated:
        decision = stronger(decision, action)

    # R6: clusters of transitively overlapping hits with an action above ALLOW.
    protective = sorted(
        (item for item in rated if item[1] != "allow"),
        key=lambda item: (item[0]["start"], item[0]["end"]) + _winner_key(item),
    )
    clusters: list = []
    for item in protective:
        if clusters and item[0]["start"] < clusters[-1]["end"]:
            clusters[-1]["end"] = max(clusters[-1]["end"], item[0]["end"])
            clusters[-1]["items"].append(item)
        else:
            clusters.append({"start": item[0]["start"], "end": item[0]["end"], "items": [item]})

    segments = []
    for cluster in clusters:
        win_hit, win_action = min(cluster["items"], key=_winner_key)  # R7
        segments.append(
            {"start": cluster["start"], "end": cluster["end"], "action": win_action, "type": win_hit["type"]}
        )
    return {"decision": decision, "segments": segments}


def combine_decisions(decisions: list) -> str:
    """R11: decision across several text fields or across input and output check."""
    if not decisions:
        raise ContractError("at least one decision is required")
    result = decisions[0]
    for item in decisions:
        if item not in RANK:
            raise ContractError("unknown decision")
        result = stronger(result, item)
    return result


def header_value(decision: str) -> str:
    """R11: value of X-Privacy-Decision."""
    if decision not in RANK:
        raise ContractError("unknown decision")
    return decision


# ----------------------------------------------------------------------------
# Checks
# ----------------------------------------------------------------------------

class Report:
    def __init__(self) -> None:
        self.failures: list = []
        self.counts: dict = {}

    def check(self, group: str, ok: bool, detail: str) -> None:
        self.counts[group] = self.counts.get(group, 0) + 1
        if not ok:
            self.failures.append(f"{group}: {detail}")


def check_tables(report: Report) -> None:
    table = json.loads((HERE / "decision-table.json").read_text(encoding="utf-8"))
    report.check("table", table["precedence"] == sorted(RANK, key=RANK.get, reverse=True), "precedence")
    for name in ("overlap", "below_threshold"):
        matrix = table[name]["matrix"]
        for a, b in itertools.product(RANK, repeat=2):
            report.check("table", matrix[a][b] == stronger(a, b), f"{name} {a} x {b}")
    rows = table["overall"]["rows"]
    seen = set()
    for row in rows:
        actions = row["hit_actions"]
        seen.add(frozenset(actions))
        for baseline in BASELINES:
            expected = row["decision"][baseline]
            got = combine_decisions([baseline] + actions)
            report.check("table", expected == got, f"overall {actions} baseline {baseline}")
            # the same through evaluate(): one hit per action, non-overlapping spans
            policy = {"uncertain": "block",
                      "rules": [{"entity": "T_" + a, "action": a, "threshold": 0.0} for a in RANK]}
            hits = [{"type": "T_" + a, "start": 10 * i, "end": 10 * i + 5, "source": "rule", "confidence": 1.0}
                    for i, a in enumerate(actions)]
            report.check("table", evaluate(policy, hits, baseline)["decision"] == expected,
                         f"overall via evaluate {actions} baseline {baseline}")
    report.check("table", len(rows) == 16 and len(seen) == 16, "overall table must list all 16 subsets")
    report.check("table", table["tie_breaker"]["keys"] == [
        "action_desc", "span_length_desc", "source_rule_before_model",
        "start_asc", "type_codepoint_asc", "confidence_desc"], "tie-breaker key list")


def load_cases() -> list:
    cases = []
    with (HERE / "cases.jsonl").open(encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                cases.append(json.loads(line))
    return cases


def check_cases(report: Report, cases: list) -> None:
    ids = [case["id"] for case in cases]
    report.check("case", len(ids) == len(set(ids)), "case ids must be unique")
    for case in cases:
        for hit in case["hits"]:
            report.check("case", hit["end"] <= len(case["text"]), f"{case['id']}: span outside text")
        result = evaluate(case["policy"], case["hits"], case["baseline_decision"])
        expect = case["expect"]
        report.check("case", result["decision"] == expect["decision"],
                     f"{case['id']}: decision {result['decision']} != {expect['decision']}")
        report.check("case", header_value(result["decision"]) == expect["header"],
                     f"{case['id']}: header")
        report.check("case", result["segments"] == expect["segments"],
                     f"{case['id']}: segments {result['segments']} != {expect['segments']}")


def check_permutations(report: Report, cases: list) -> int:
    """Input order must not influence the result (R1, R7)."""
    rng = random.Random(20261214)
    total = 0
    for case in cases:
        hits = case["hits"]
        reference = evaluate(case["policy"], hits, case["baseline_decision"])
        if len(hits) <= 6:
            orders = itertools.permutations(hits)
        else:
            orders = (rng.sample(hits, len(hits)) for _ in range(200))
        for order in orders:
            total += 1
            report.check("permutation",
                         evaluate(case["policy"], list(order), case["baseline_decision"]) == reference,
                         f"{case['id']}: result depends on input order")
    return total


def check_tie_breaker_keys(report: Report, cases: list) -> None:
    """Each tie-breaker key 1 to 5 must be decisive in at least one case (key 6 is not visible in the output)."""
    global _winner_key
    original = _winner_key
    try:
        for index in range(5):
            def reduced(item: tuple, index: int = index) -> tuple:
                key = list(original(item))
                del key[index]
                return tuple(key)
            _winner_key = reduced
            changed = [case["id"] for case in cases
                       if evaluate(case["policy"], case["hits"], case["baseline_decision"])["segments"]
                       != case["expect"]["segments"]]
            report.check("tie-breaker", bool(changed), f"key {index + 1} is not decisive in any case")
    finally:
        _winner_key = original


def check_properties(report: Report, trials: int = 1000) -> None:
    """Randomised checks with a fixed seed: monotonicity, coverage, order independence."""
    rng = random.Random(756)
    policy = {"uncertain": "block", "rules": [
        {"entity": "SECRET", "action": "block", "threshold": 0.35},
        {"entity": "IBAN", "action": "redact", "threshold": 0.40},
        {"entity": "PERSON", "action": "pseudonymize", "threshold": 0.50},
        {"entity": "EMAIL", "action": "pseudonymize", "threshold": 0.40},
        {"entity": "ORG", "action": "allow", "threshold": 0.50},
    ]}
    rules = _check_policy(policy)
    types = ["SECRET", "IBAN", "PERSON", "EMAIL", "ORG", "PHONE"]  # PHONE has no rule
    for trial in range(trials):
        hits = []
        for _ in range(rng.randint(0, 7)):
            start = rng.randint(0, 36)
            hits.append({"type": rng.choice(types), "start": start, "end": start + rng.randint(1, 12),
                         "source": rng.choice(SOURCES), "confidence": rng.choice([0.1, 0.4, 0.5, 0.9, 1.0])})
        baseline = rng.choice(BASELINES)
        full = evaluate(policy, hits, baseline)
        rule_hits = [h for h in hits if h["source"] == "rule"]
        only_rules = evaluate(policy, rule_hits, baseline)

        # INV-03: model hits never weaken the decision reached by rule hits alone
        report.check("property", RANK[full["decision"]] >= RANK[only_rules["decision"]],
                     f"trial {trial}: decision weakened by model hits")
        # R8: every hit above ALLOW is covered by exactly one segment of at least its action
        for hit in hits:
            action = hit_action(rules, policy["uncertain"], hit)
            if action == "allow":
                continue
            covering = [s for s in full["segments"] if s["start"] <= hit["start"] and hit["end"] <= s["end"]]
            report.check("property", len(covering) == 1 and RANK[covering[0]["action"]] >= RANK[action],
                         f"trial {trial}: hit not covered by a segment of sufficient strength")
        # segments are sorted, disjoint and never adjacent-overlapping
        for left, right in zip(full["segments"], full["segments"][1:]):
            report.check("property", left["end"] <= right["start"], f"trial {trial}: segments overlap")
        # order independence
        for _ in range(5):
            shuffled = rng.sample(hits, len(hits))
            report.check("property", evaluate(policy, shuffled, baseline) == full,
                         f"trial {trial}: result depends on input order")
        # purity: input is not mutated
        snapshot = json.dumps(hits, sort_keys=True)
        evaluate(policy, hits, baseline)
        report.check("property", json.dumps(hits, sort_keys=True) == snapshot, f"trial {trial}: input mutated")


def check_contract(report: Report) -> None:
    """R12: invalid input raises ContractError instead of returning a decision."""
    policy = {"uncertain": "block", "rules": [{"entity": "PERSON", "action": "pseudonymize", "threshold": 0.5}]}
    good = {"type": "PERSON", "start": 0, "end": 4, "source": "model", "confidence": 0.9}
    bad_inputs = [
        (policy, [dict(good, start=4, end=4)], "allow"),          # empty span
        (policy, [dict(good, start=-1)], "allow"),                # negative offset
        (policy, [dict(good, source="client")], "allow"),         # unknown source
        (policy, [dict(good, confidence=1.5)], "allow"),          # confidence out of range
        (policy, [good], "pseudonymize"),                         # baseline outside allow|block
        ({"uncertain": "block", "rules": policy["rules"] * 2}, [good], "allow"),  # duplicate rule
        ({"rules": policy["rules"]}, [good], "allow"),            # uncertain missing
        (dict(policy, platform_minimum={"PERSON": "hide"}), [good], "allow"),  # unknown floor action
        (policy, [dict(good, value="x")], "allow"),               # extra hit field (no raw values)
        (policy, [{k: v for k, v in good.items() if k != "source"}], "allow"),  # missing hit field
        ({"uncertain": "block", "rules": [dict(policy["rules"][0], action="mask")]}, [good], "allow"),  # unknown rule action
        ({"uncertain": "block", "rules": [dict(policy["rules"][0], threshold=1.5)]}, [good], "allow"),  # threshold out of range
        ({"uncertain": "block"}, [good], "allow"),                # rules missing
        (policy, [dict(good, confidence=True)], "allow"),         # boolean is not a number
    ]
    for index, (pol, hits, baseline) in enumerate(bad_inputs):
        try:
            evaluate(pol, hits, baseline)
            report.check("contract", False, f"invalid input {index} was accepted")
        except ContractError:
            report.check("contract", True, "")


def main() -> int:
    report = Report()
    check_tables(report)
    cases = load_cases()
    check_cases(report, cases)
    permutations = check_permutations(report, cases)
    check_tie_breaker_keys(report, cases)
    check_properties(report)
    check_contract(report)
    print(f"cases: {len(cases)}")
    print(f"permutations evaluated: {permutations}")
    for group in ("table", "case", "permutation", "tie-breaker", "property", "contract"):
        print(f"checks {group}: {report.counts.get(group, 0)}")
    print(f"failures: {len(report.failures)}")
    for failure in report.failures[:20]:
        print("FAIL " + failure)
    print("RESULT: " + ("PASS" if not report.failures else "FAIL"))
    return 0 if not report.failures else 1


if __name__ == "__main__":
    sys.exit(main())
