#!/usr/bin/env python3
"""Throwaway spike: effective policy = platform minimum + tenant policy + scope resolution.

Standard library only. Not product code. Run:
    python3 -B merge_policy.py
Exit code 0 only if every check passes.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import os
import re
import sys
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))

ACTIONS = ("allow", "pseudonymize", "redact", "block")  # weakest -> strongest
RANK = {a: i for i, a in enumerate(ACTIONS)}
UNKNOWN_CONTENT = ("block_unless_approved_low_risk_use_case", "block")  # weaker -> stronger
UC_RANK = {v: i for i, v in enumerate(UNKNOWN_CONTENT)}
LANGS = ("de", "en", "fr")
# Closed entity list of policy schema v1 (docs/design/pipeline/policy/policy-schema.md, section 4)
ENTITIES = ("SECRET", "HIGH_RISK", "CH_AHV", "IBAN", "PAYMENT_CARD", "EMAIL", "PHONE",
            "ADDRESS", "PERSON", "CONFIDENTIAL")
TENANT_FIELDS = {"schema_version", "mode", "route", "supported_languages", "unknown_language",
                 "rules", "uncertain", "unknown_content", "output_mode"}
MIN_FIELDS = {"minimum_id", "minimum_version", "status", "route_kind", "derived_from",
              "supported_languages", "unknown_language", "uncertain", "unknown_content", "mode",
              "output_mode", "rules", "derivation"}
ROUTE_RE = re.compile(r"[a-z0-9][a-z0-9._-]{0,63}")
SCOPE_TYPES = ("tenant", "route", "team")


class ContractError(Exception):
    """Input violates the contract; caller must block (fail closed)."""


class Blocked(Exception):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def stronger(a: str, b: str) -> str:
    return a if RANK[a] >= RANK[b] else b


# ---------------------------------------------------------------- validation
def _check_threshold(v, where):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or not 0 <= v <= 1:
        raise ContractError(f"threshold {where}")


def _check_rules(rules, extra_keys=()):
    if not isinstance(rules, list) or not rules or len(rules) > 64:
        raise ContractError("rules")
    seen = {}
    for r in rules:
        if not isinstance(r, dict) or set(r) != {"entity", "action", "threshold", *extra_keys}:
            raise ContractError("rule fields")
        if r["entity"] not in ENTITIES or r["action"] not in ACTIONS:
            raise ContractError("rule enum")
        _check_threshold(r["threshold"], r["entity"])
        if r["entity"] in seen:
            raise ContractError("duplicate entity")
        seen[r["entity"]] = {"action": r["action"], "threshold": float(r["threshold"])}
    return seen


def _check_globals(p):
    if p["mode"] != "enforce" or p["output_mode"] != "enforce":
        raise ContractError("mode")
    if p["unknown_language"] != "block" or p["uncertain"] != "block":
        raise ContractError("unknown_language/uncertain")
    if p["unknown_content"] not in UC_RANK:
        raise ContractError("unknown_content")
    langs = p["supported_languages"]
    if (not isinstance(langs, list) or not langs or len(set(langs)) != len(langs)
            or any(x not in LANGS for x in langs)):
        raise ContractError("supported_languages")


def validate_tenant(p) -> dict:
    if not isinstance(p, dict) or set(p) != TENANT_FIELDS:
        raise ContractError("tenant fields")
    if p["schema_version"] != 1 or isinstance(p["schema_version"], bool):
        raise ContractError("schema_version")
    if not isinstance(p["route"], str) or not ROUTE_RE.fullmatch(p["route"]):
        raise ContractError("route")
    _check_globals(p)
    return _check_rules(p["rules"])


def validate_minimum(m) -> dict:
    if not isinstance(m, dict) or set(m) != MIN_FIELDS:
        raise ContractError("minimum fields")
    _check_globals(m)
    return _check_rules(m["rules"], extra_keys=("data_class",))


# ---------------------------------------------------------------- merge (rules M1-M10)
def eval_action(rule, uncertain, conf):
    """Action of one hit per evaluation R2-R3 (auswertungssemantik.md); rule None -> block."""
    if rule is None:
        return "block"
    if conf >= rule["threshold"]:
        return rule["action"]
    return stronger(rule["action"], uncertain)


def weaker_than(base, cand, u_base, u_cand) -> bool:
    """True if cand yields a weaker action than base for at least one confidence (analytic)."""
    if RANK[cand["action"]] < RANK[base["action"]]:
        return True
    if cand["threshold"] < base["threshold"]:
        # confidences in [cand.t, base.t): cand -> cand.action, base -> max(base.action, u_base)
        return RANK[cand["action"]] < RANK[stronger(base["action"], u_base)]
    # confidences below base.t (only if base.t > 0): cand -> max(cand.action, u_cand)
    return base["threshold"] > 0 and RANK[stronger(cand["action"], u_cand)] < RANK[stronger(base["action"], u_base)]


def merge_rule(m, t, threshold_mode="max"):
    """M2-M5. threshold_mode='min' exists only to demonstrate the counterexample."""
    if m and t:
        pick = max if threshold_mode == "max" else min
        return {"action": stronger(m["action"], t["action"]),
                "threshold": pick(m["threshold"], t["threshold"]), "source": "merged"}
    if m:
        return {**m, "source": "minimum"}
    if t:
        return {**t, "source": "tenant"}
    return {"action": "block", "threshold": 0.0, "source": "default_deny"}


def merge(minimum: dict, tenant: dict, threshold_mode="max"):
    m_rules = validate_minimum(minimum)
    t_rules = validate_tenant(tenant)
    rules, violations = {}, []
    for e in ENTITIES:
        m, t = m_rules.get(e), t_rules.get(e)
        rules[e] = merge_rule(m, t, threshold_mode)
        if m and t and weaker_than(m, t, minimum["uncertain"], tenant["uncertain"]):
            violations.append(e)
    langs = [x for x in LANGS if x in minimum["supported_languages"] and x in tenant["supported_languages"]]
    if not set(tenant["supported_languages"]) <= set(minimum["supported_languages"]):
        violations.append("supported_languages")
    uc = max(minimum["unknown_content"], tenant["unknown_content"], key=UC_RANK.__getitem__)
    if UC_RANK[tenant["unknown_content"]] < UC_RANK[minimum["unknown_content"]]:
        violations.append("unknown_content")
    eff = {
        "schema_version": 1,
        "mode": "enforce",
        "output_mode": "enforce",
        "route": tenant["route"],
        "supported_languages": langs,
        "unknown_language": stronger(minimum["unknown_language"], tenant["unknown_language"]),
        "uncertain": stronger(minimum["uncertain"], tenant["uncertain"]),
        "unknown_content": uc,
        "rules": [{"entity": e, "action": r["action"], "threshold": r["threshold"]} for e, r in rules.items()],
        "platform_minimum": {e: r["action"] for e, r in m_rules.items()},
    }
    report = {"sources": {e: r["source"] for e, r in rules.items()},
              "violations": violations, "all_languages_blocked": not langs}
    return eff, report


# ---------------------------------------------------------------- scope resolution (rules S1-S8)
def _ts(s):
    return datetime.fromisoformat(s)


def resolve_scope(ctx, activations, at):
    at_t = _ts(at)
    matches = []
    for a in activations:
        if a.get("tenant_id") != ctx["tenant_id"]:
            raise ContractError("foreign tenant activation")
        st = a.get("scope_type")
        if st not in SCOPE_TYPES:
            raise ContractError("scope_type")
        if (st == "route") != (a.get("model_route_id") is not None) or \
           (st == "team") != (a.get("team_id") is not None):
            raise ContractError("scope fields")
        if a.get("approved_by") is None or a.get("active_from") is None:
            continue  # S2: pending, never effective
        if _ts(a["active_from"]) > at_t:
            continue
        if a.get("revoked_at") is not None and _ts(a["revoked_at"]) <= at_t:
            continue  # half-open [active_from, revoked_at)
        if st == "tenant" or (st == "route" and a["model_route_id"] == ctx["route"]["id"]) or \
           (st == "team" and a["team_id"] in ctx.get("team_ids", [])):
            matches.append(a)
    if not matches:
        raise Blocked("NO_ACTIVE_POLICY")
    specific = [a for a in matches if a["scope_type"] in ("route", "team")]
    level = specific if specific else matches
    policy_ids = sorted({a["policy_id"] for a in level})
    if len(policy_ids) != 1:
        raise Blocked("AMBIGUOUS_SCOPE")
    return policy_ids[0], sorted({a["scope_type"] for a in level})


def canonical_digest(obj):
    raw = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def effective_policy(ctx, activations, policies, minima, at):
    """Full pipeline step 'effective policy' (Master v0.2 §02 lifecycle 3). Never raises."""
    try:
        kind = ctx["route"]["route_kind"]
        if kind not in minima:
            raise Blocked("MINIMUM_MISSING")
        pid, scope = resolve_scope(ctx, activations, at)
        if pid not in policies:
            raise Blocked("POLICY_NOT_FOUND")
        policy = policies[pid]
        validate_tenant(policy)
        if minima[kind]["route_kind"] != kind:
            raise ContractError("minimum route_kind")
        if policy["route"] not in (ctx["route"]["alias"], f"{kind}-approved"):
            raise Blocked("ROUTE_MISMATCH")
        eff, report = merge(minima[kind], policy)
        ref = {"policy_id": pid, "minimum_version": minima[kind]["minimum_version"],
               "effective_digest": canonical_digest(eff)}
        return {"status": "ok", "policy_id": pid, "scope": scope, "effective": eff,
                "report": report, "ref": ref}
    except Blocked as b:
        return {"status": "block", "reason": b.reason}
    except ContractError as c:
        return {"status": "block", "reason": "CONTRACT_ERROR", "detail": str(c)}


# ---------------------------------------------------------------- fixtures for cases
TENANT_ID = "00000000-0000-4000-8000-0000000000a1"
ROUTES = {
    "ext": {"id": "00000000-0000-4000-8000-0000000000e1", "alias": "approved-general", "route_kind": "external"},
    "ext2": {"id": "00000000-0000-4000-8000-0000000000e2", "alias": "approved-second", "route_kind": "external"},
    "loc": {"id": "00000000-0000-4000-8000-0000000000c1", "alias": "local-general", "route_kind": "local"},
}
# Master v0.2 §03 illustrative policy as schema v1 JSON
BASE_TENANT = {
    "schema_version": 1, "mode": "enforce", "route": "external-approved",
    "supported_languages": ["de", "en", "fr"], "unknown_language": "block",
    "rules": [
        {"entity": "SECRET", "action": "block", "threshold": 0.35},
        {"entity": "CH_AHV", "action": "block", "threshold": 0.35},
        {"entity": "HIGH_RISK", "action": "block", "threshold": 0.35},
        {"entity": "PERSON", "action": "pseudonymize", "threshold": 0.50},
        {"entity": "EMAIL", "action": "pseudonymize", "threshold": 0.40},
        {"entity": "IBAN", "action": "redact", "threshold": 0.40},
    ],
    "uncertain": "block", "unknown_content": "block_unless_approved_low_risk_use_case",
    "output_mode": "enforce",
}


def apply_patch(base, patch):
    if "raw" in patch:
        return copy.deepcopy(patch["raw"])
    p = copy.deepcopy(base)
    for k, v in patch.get("set", {}).items():
        p[k] = v
    remove = set(patch.get("rules_remove", []))
    rules = [r for r in p["rules"] if r["entity"] not in remove]
    for r in patch.get("rules_upsert", []):
        rules = [x for x in rules if x["entity"] != r["entity"]] + [r]
    rules += patch.get("rules_append", [])  # appended without dedup (contract tests)
    p["rules"] = rules
    return p


def build_case(case, minimum_file):
    policies = {pid: apply_patch(BASE_TENANT, patch) for pid, patch in case.get("policies", {"P1": {}}).items()}
    minimum = apply_patch(minimum_file, case.get("minimum_patch", {})) if "minimum_patch" in case else minimum_file
    minima = {"external": minimum}
    acts = []
    for i, a in enumerate(case.get("activations", [{"policy_id": "P1", "scope_type": "tenant"}])):
        act = {"id": f"act-{i}", "tenant_id": a.get("tenant_id", TENANT_ID), "policy_id": a["policy_id"],
               "scope_type": a["scope_type"],
               "model_route_id": ROUTES[a["route"]]["id"] if "route" in a else None,
               "team_id": a.get("team_id"),
               "approved_by": None if a.get("pending") else "m-approver",
               "active_from": None if a.get("pending") else a.get("active_from", "2026-12-01T00:00:00+00:00"),
               "revoked_at": a.get("revoked_at")}
        acts.append(act)
    ctx = {"tenant_id": TENANT_ID, "route": ROUTES[case.get("route", "ext")], "team_ids": case.get("teams", [])}
    return ctx, acts, policies, minima, case.get("at", "2026-12-15T12:00:00+00:00")


def check_case(case, minimum_file):
    res = effective_policy(*build_case(case, minimum_file))
    exp, errs = case["expect"], []
    if res["status"] != exp["status"]:
        errs.append(f"status {res['status']}/{res.get('reason')} != {exp['status']}")
        return errs
    if exp["status"] == "block":
        if res["reason"] != exp["reason"]:
            errs.append(f"reason {res['reason']} != {exp['reason']}")
        return errs
    if "policy_id" in exp and res["policy_id"] != exp["policy_id"]:
        errs.append(f"policy_id {res['policy_id']}")
    rules = {r["entity"]: r for r in res["effective"]["rules"]}
    for e, (act, thr, src) in exp.get("rules", {}).items():
        got = (rules[e]["action"], rules[e]["threshold"], res["report"]["sources"][e])
        if got != (act, thr, src):
            errs.append(f"{e} {got} != {(act, thr, src)}")
    for k, v in exp.get("globals", {}).items():
        if res["effective"][k] != v:
            errs.append(f"{k} {res['effective'][k]} != {v}")
    if "violations" in exp and res["report"]["violations"] != exp["violations"]:
        errs.append(f"violations {res['report']['violations']} != {exp['violations']}")
    return errs


# ---------------------------------------------------------------- decision table (16 + missing)
EXPECTED_TABLE = {  # written independently of stronger(); rows = minimum, cols = tenant
    "block":        {"block": "block", "redact": "block", "pseudonymize": "block", "allow": "block", None: "block"},
    "redact":       {"block": "block", "redact": "redact", "pseudonymize": "redact", "allow": "redact", None: "redact"},
    "pseudonymize": {"block": "block", "redact": "redact", "pseudonymize": "pseudonymize", "allow": "pseudonymize", None: "pseudonymize"},
    "allow":        {"block": "block", "redact": "redact", "pseudonymize": "pseudonymize", "allow": "allow", None: "allow"},
    None:           {"block": "block", "redact": "redact", "pseudonymize": "pseudonymize", "allow": "allow", None: "block"},
}


def check_table():
    fails = 0
    for m_a, row in EXPECTED_TABLE.items():
        for t_a, want in row.items():
            m = {"action": m_a, "threshold": 0.5} if m_a else None
            t = {"action": t_a, "threshold": 0.5} if t_a else None
            if merge_rule(m, t)["action"] != want:
                fails += 1
    return 25, fails


# ---------------------------------------------------------------- property tests
THRESHOLDS = (0.0, 0.2, 0.35, 0.5, 0.8, 1.0)


def confidences():
    pts = {0.0, 1.0} | {round(i / 20, 4) for i in range(21)}
    for t in THRESHOLDS:
        pts |= {t, max(0.0, t - 1e-9), min(1.0, t + 1e-9)}
    return sorted(pts)


def property_rules(threshold_mode="max"):
    """Enumerate minimum rule x tenant rule x uncertain(min) x uncertain(tenant); check pointwise."""
    opts = [None] + [{"action": a, "threshold": t} for a in ACTIONS for t in THRESHOLDS]
    confs = confidences()
    checks = viol = analytic_mismatch = 0
    for m in opts:
        for t in opts:
            for um in ACTIONS:
                for ut in ACTIONS:
                    eff = merge_rule(m, t, threshold_mode)
                    ue = stronger(um, ut)
                    for c in confs:
                        checks += 1
                        ea = RANK[eval_action(eff, ue, c)]
                        if m is not None and ea < RANK[eval_action(m, um, c)]:
                            viol += 1
                        if t is not None and ea < RANK[eval_action(t, ut, c)]:
                            viol += 1
                        if m is None and t is None and ea != RANK["block"]:
                            viol += 1
                    if threshold_mode == "max" and m and t:
                        brute = any(RANK[eval_action(t, ut, c)] < RANK[eval_action(m, um, c)] for c in confs)
                        if brute != weaker_than(m, t, um, ut):
                            analytic_mismatch += 1
    return checks, viol, analytic_mismatch


def property_globals(minimum_file):
    """Every language subset and unknown_content pair: effective never weaker than minimum."""
    subsets = [[LANGS[i] for i in range(3) if mask >> i & 1] for mask in range(1, 8)]
    checks = viol = 0
    for ml in subsets:
        for tl in subsets:
            for muc in UNKNOWN_CONTENT:
                for tuc in UNKNOWN_CONTENT:
                    m = dict(minimum_file, supported_languages=ml, unknown_content=muc)
                    t = dict(BASE_TENANT, supported_languages=tl, unknown_content=tuc)
                    eff, _ = merge(m, t)
                    checks += 1
                    if not set(eff["supported_languages"]) <= set(ml) or not set(eff["supported_languages"]) <= set(tl):
                        viol += 1
                    if UC_RANK[eff["unknown_content"]] < max(UC_RANK[muc], UC_RANK[tuc]):
                        viol += 1
                    if (eff["uncertain"], eff["unknown_language"], eff["mode"], eff["output_mode"]) != \
                            ("block", "block", "enforce", "enforce"):
                        viol += 1
    return checks, viol


def property_full_policies(minimum_file):
    """All tenant policies over the floor types (absent or 4 actions x 3 thresholds each)."""
    opts = [None] + [{"action": a, "threshold": t} for a in ACTIONS for t in (0.1, 0.35, 0.9)]
    floor = [r["entity"] for r in minimum_file["rules"]]
    m_rules = {r["entity"]: r for r in minimum_file["rules"]}
    checks = viol = 0
    for combo in [(a, b, c) for a in opts for b in opts for c in opts]:
        rules = [{"entity": e, **o} for e, o in zip(floor, combo) if o] or \
                [{"entity": "EMAIL", "action": "allow", "threshold": 0.5}]
        eff, _ = merge(minimum_file, dict(BASE_TENANT, rules=rules))
        er = {r["entity"]: r for r in eff["rules"]}
        for e in floor:
            for c in (0.0, 0.1, 0.35, 0.5, 0.9, 1.0):
                checks += 1
                if RANK[eval_action(er[e], eff["uncertain"], c)] < RANK[eval_action(m_rules[e], "block", c)]:
                    viol += 1
    return checks, viol


def check_minimum_file(m):
    errs = []
    try:
        validate_minimum(m)
    except ContractError as c:
        errs.append(f"invalid: {c}")
    classes = {d["data_class"] for d in m["derivation"]}
    if classes != {"SECRET", "HIGH_RISK", "CH_ID", "FINANCIAL", "CONTACT", "PERSON", "CONFIDENTIAL", "UNKNOWN"}:
        errs.append("derivation does not cover the 8 classes of §03")
    floors = {d["data_class"]: d["floor"] for d in m["derivation"]}
    for r in m["rules"]:
        if floors.get(r["data_class"]) != r["action"]:
            errs.append(f"rule {r['entity']} not backed by derivation")
    return errs


def main():
    with open(os.path.join(HERE, "platform-minimum-external.json"), encoding="utf-8") as f:
        minimum = json.load(f)
    failures = 0
    errs = check_minimum_file(minimum)
    print(f"minimum file: {'ok' if not errs else errs}")
    failures += len(errs)

    n, f_ = check_table()
    print(f"decision table: {n} cells (16 action pairs + 9 with missing rule), mismatches: {f_}")
    failures += f_

    cases = []
    with open(os.path.join(HERE, "cases.jsonl"), encoding="utf-8") as f:
        for line in f:
            if line.strip():
                cases.append(json.loads(line))
    ids = [c["id"] for c in cases]
    if len(set(ids)) != len(ids):
        print("duplicate case ids")
        failures += 1
    for c in cases:
        e = check_case(c, minimum)
        print(f"{'ok  ' if not e else 'FAIL'} {c['id']}: {c['expect']['status']}"
              f"{' ' + c['expect'].get('reason', '') if c['expect']['status'] == 'block' else ''}"
              f"{'' if not e else ' ' + '; '.join(e)}")
        failures += bool(e)
    weak = sum(1 for c in cases if "weakening" in c["tags"])
    print(f"cases: {len(cases)} (weakening attempts: {weak})")

    chk, viol, mism = property_rules("max")
    print(f"property rules (threshold=max): {chk} checks, violations: {viol}, analytic/brute mismatches: {mism}")
    failures += viol + mism
    chk2, viol2, _ = property_rules("min")
    print(f"counter-check (threshold=min): {chk2} checks, violations: {viol2} (expected > 0)")
    failures += 0 if viol2 > 0 else 1
    chk3, viol3 = property_globals(minimum)
    print(f"property globals: {chk3} combinations, violations: {viol3}")
    failures += viol3
    chk4, viol4 = property_full_policies(minimum)
    print(f"property full policies vs proposal: {chk4} checks, violations: {viol4}")
    failures += viol4

    print(f"failures: {failures}")
    print("RESULT: PASS" if failures == 0 else "RESULT: FAIL")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
