#!/usr/bin/env python3
"""Reference checker for the fail-closed decision table (spike, not product code).

Checks:
  C1 completeness: every state x every setting combination has exactly one row
  C2 no duplicate rows, no unknown state, no setting value outside the domain
  C3 no failure state leads to ALLOW or CONTINUE; the value ALLOW never appears
  C4 each row matches the rule-derived expectation (rules RF-1..RF-6 in the doc);
     the failure flag and the declared cause_classes mapping agree with the rules
  C5 HTTP status, error code, audit status and header are consistent (403 <->
     blocked_input, 503 <-> privacy_unavailable); reason code is in the
     vocabulary of its audit status
  C6 every state is mapped to at least one of T03, T16, T17, T18
  C7 precedence lists every state exactly once; all platform_fault states
     come first, the clean state comes last
  C8 audit rows contain no free-text fields (allowlist of keys)
  M  mutation self-test: each deliberately broken copy must be rejected

Standard library only. Usage: python3 check_table.py [path-to-table.json]
"""
from __future__ import annotations

import copy
import itertools
import json
import sys
from pathlib import Path

DEFAULT = Path(__file__).with_name("failure-decision-table.json")
ROW_KEYS = {"state", "setting", "decision", "http_status", "error_code",
            "x_privacy_decision", "audit"}
AUDIT_KEYS = {"event_type", "status", "reason_code"}


def combos(table: dict) -> list[tuple]:
    dims = table["setting_dimensions"]
    names = list(dims)
    return [tuple(zip(names, c)) for c in itertools.product(*(dims[n] for n in names))]


def expected(state: dict, setting: dict, table: dict) -> dict:
    """Derive the expected row from the rules, independent of the rows."""
    cc = state["cause_class"]
    if cc == "clean":
        approved = (setting["unknown_content"] == "block_unless_approved_low_risk_use_case"
                    and setting["low_risk_use_case_approved"] is True)
        if approved:  # RF-5: baseline allow, evaluation continues
            return {"decision": "CONTINUE", "http_status": None, "error_code": None,
                    "audit_status": "by_evaluation"}
        return {"decision": "BLOCK", "http_status": 403, "error_code": "POLICY_BLOCKED",
                "audit_status": "blocked_input"}
    if cc == "platform_fault":  # RF-2
        return {"decision": "BLOCK", "http_status": 503, "error_code": "PRIVACY_UNAVAILABLE",
                "audit_status": "privacy_unavailable"}
    # RF-3: config_absent, result_unusable, content_policy
    return {"decision": "BLOCK", "http_status": 403, "error_code": "POLICY_BLOCKED",
            "audit_status": "blocked_input"}


def vocab(table: dict, status: str) -> set[str]:
    v = table["audit_vocabulary"].get(status, {})
    return set(v.get("existing", [])) | set(v.get("moved_by_proposal", [])) | set(v.get("new_by_proposal", []))


def check(table: dict) -> list[str]:
    errs: list[str] = []
    states = {s["id"]: s for s in table["states"]}
    if len(states) != len(table["states"]):
        errs.append("C2 duplicate state id")
    # C4b: failure flag and declared cause-class mapping agree with the rules
    for sid, st in states.items():
        if st["failure"] != (st["cause_class"] != "clean"):
            errs.append(f"C4 {sid}: failure flag inconsistent with cause_class {st['cause_class']}")
    for cc, m in table["cause_classes"].items():
        probe = {"cause_class": cc}
        setting = {"unknown_content": "block", "low_risk_use_case_approved": False}
        exp = expected(probe, setting, table)
        if cc != "clean" and (m["http_status"], m["error_code"], m["audit_status"]) != (
                exp["http_status"], exp["error_code"], exp["audit_status"]):
            errs.append(f"C4 cause_classes[{cc}] disagrees with rules RF-2/RF-3")
    dims = table["setting_dimensions"]
    all_combos = set(combos(table))
    seen: dict[tuple, int] = {}
    for i, r in enumerate(table["rows"]):
        if set(r) != ROW_KEYS:
            errs.append(f"C8 row {i}: keys {sorted(set(r) ^ ROW_KEYS)}")
            continue
        if set(r["audit"]) != AUDIT_KEYS:
            errs.append(f"C8 row {i}: audit keys not allowlisted")
        sid = r["state"]
        if sid not in states:
            errs.append(f"C2 row {i}: unknown state {sid}")
            continue
        if set(r["setting"]) != set(dims):
            errs.append(f"C2 row {i}: setting keys")
            continue
        for k, v in r["setting"].items():
            if v not in dims[k] or type(v) is not type(dims[k][0]):
                errs.append(f"C2 row {i}: {k}={v!r} outside domain")
        key = (sid, tuple((n, r["setting"][n]) for n in dims))
        if key in seen:
            errs.append(f"C2 duplicate row {sid} {dict(key[1])} (rows {seen[key]} and {i})")
            continue
        seen[key] = i
        st = states[sid]
        # C3
        if r["decision"] not in table["decisions"] or r["decision"] == "ALLOW":
            errs.append(f"C3 row {i}: decision {r['decision']}")
        if st["failure"] and r["decision"] != "BLOCK":
            errs.append(f"C3 {sid}: failure state with decision {r['decision']}")
        # C4
        exp = expected(st, r["setting"], table)
        got = {"decision": r["decision"], "http_status": r["http_status"],
               "error_code": r["error_code"], "audit_status": r["audit"]["status"]}
        if got != exp:
            errs.append(f"C4 {sid} {r['setting']}: got {got}, expected {exp}")
        # C5
        a = r["audit"]
        if r["decision"] == "BLOCK":
            if a["event_type"] != "completed":
                errs.append(f"C5 {sid}: event_type {a['event_type']}")
            if (r["http_status"], r["error_code"], a["status"]) not in {
                    (403, "POLICY_BLOCKED", "blocked_input"),
                    (503, "PRIVACY_UNAVAILABLE", "privacy_unavailable")}:
                errs.append(f"C5 {sid}: inconsistent {r['http_status']}/{r['error_code']}/{a['status']}")
            if a["reason_code"] != st["reason_code"] or a["reason_code"] not in vocab(table, a["status"]):
                errs.append(f"C5 {sid}: reason_code {a['reason_code']} not allowed for {a['status']}")
            want_hdr = "block" if r["http_status"] == 403 else None
            if r["x_privacy_decision"] != want_hdr:
                errs.append(f"C5 {sid}: header {r['x_privacy_decision']}")
        else:
            if a["reason_code"] is not None or r["x_privacy_decision"] != "by_evaluation":
                errs.append(f"C5 {sid}: CONTINUE row carries reason or fixed header")
    # C1
    for sid in states:
        for c in all_combos:
            if (sid, c) not in seen:
                errs.append(f"C1 missing row {sid} {dict(c)}")
    # C6
    allowed = set(table["allowed_tests"])
    for sid, st in states.items():
        if not st["tests"] or not set(st["tests"]) <= allowed:
            errs.append(f"C6 {sid}: tests {st['tests']}")
    # C7
    prec = table["precedence"]
    if sorted(prec) != sorted(states) or len(prec) != len(set(prec)):
        errs.append("C7 precedence does not list every state exactly once")
    else:
        classes = [states[s]["cause_class"] for s in prec]
        n_pf = classes.count("platform_fault")
        if any(c != "platform_fault" for c in classes[:n_pf]):
            errs.append("C7 platform_fault states not first")
        if classes[-1] != "clean" or classes.count("clean") != 1:
            errs.append("C7 clean state not last")
    return errs


def mutations(table: dict):
    def m(desc, fn):
        t = copy.deepcopy(table)
        fn(t)
        return desc, t
    yield m("drop one row", lambda t: t["rows"].pop(7))
    yield m("duplicate one row", lambda t: t["rows"].append(copy.deepcopy(t["rows"][0])))
    yield m("failure state to CONTINUE", lambda t: t["rows"][0].update(decision="CONTINUE"))
    yield m("value ALLOW", lambda t: t["rows"][40].update(decision="ALLOW"))
    yield m("403 with privacy_unavailable",
            lambda t: t["rows"][45]["audit"].update(status="privacy_unavailable"))
    yield m("timeout mapped to 403",
            lambda t: [r.update(http_status=403, error_code="POLICY_BLOCKED")
                       for r in t["rows"] if r["state"] == "FS-05"])
    yield m("clean state CONTINUE without approval",
            lambda t: [r.update(decision="CONTINUE") for r in t["rows"]
                       if r["state"] == "FS-25" and not r["setting"]["low_risk_use_case_approved"]])
    yield m("uncertain: allow in domain",
            lambda t: t["setting_dimensions"]["uncertain"].append("allow"))
    yield m("state without test mapping", lambda t: t["states"][3].update(tests=["T01"]))
    yield m("free-text field in audit",
            lambda t: t["rows"][2]["audit"].update(detail="raw"))
    yield m("unknown reason code", lambda t: t["rows"][5]["audit"].update(reason_code="oops"))
    yield m("failure flag cleared", lambda t: t["states"][4].update(failure=False))
    yield m("cause class platform_fault declared as 403",
            lambda t: t["cause_classes"]["platform_fault"].update(
                http_status=403, error_code="POLICY_BLOCKED", audit_status="blocked_input"))


def main() -> int:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT
    table = json.loads(path.read_text(encoding="utf-8"))
    errs = check(table)
    n_states = len(table["states"])
    n_combos = len(combos(table))
    rows = table["rows"]
    by_id = {s["id"]: s for s in table["states"]}
    fail_rows = [r for r in rows if by_id[r["state"]]["failure"]]
    print(f"states={n_states} setting_combinations={n_combos} expected_rows={n_states * n_combos} rows={len(rows)}")
    print(f"failure_rows={len(fail_rows)} failure_rows_not_block={sum(r['decision'] != 'BLOCK' for r in fail_rows)}")
    print("by_outcome:", {k: sum(1 for r in rows if (r['decision'], r['http_status']) == k)
                          for k in sorted({(r['decision'], r['http_status']) for r in rows}, key=str)})
    for e in errs:
        print("FAIL", e)
    killed = 0
    total = 0
    for desc, t in mutations(table):
        total += 1
        caught = bool(check(t))
        killed += caught
        print(f"{'ok  ' if caught else 'MISS'} mutation: {desc}")
    ok = not errs and killed == total
    print(f"checks={'passed' if not errs else 'failed'} errors={len(errs)} mutations_caught={killed}/{total}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
