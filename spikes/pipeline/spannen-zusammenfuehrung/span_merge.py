#!/usr/bin/env python3
"""Spike: span model and deterministic merge of overlapping findings.

Throwaway validation code for the concept phase. Not product code.
Standard library only. Usage:

    python3 span_merge.py          # run the self-test (vectors, fail-closed checks,
                                   # rule-precedence counterexamples, property tests,
                                   # permutation tests, tie-breaker table)

Specification: docs/design/pipeline/core/spannen-zusammenfuehrung.md (INV-SPM-01 to INV-SPM-12).

The merge never sees the text itself, only its length in Unicode code points.
Output and error codes never contain text content.
"""
from __future__ import annotations

import itertools
import json
import random
import re
import sys
import time
from bisect import bisect_right
from pathlib import Path
from typing import NamedTuple

HERE = Path(__file__).resolve().parent

# Master v0.2 section 03 data classes without UNKNOWN (assumption A2).
DATA_CLASSES = frozenset(
    {"SECRET", "HIGH_RISK", "CH_ID", "FINANCIAL", "CONTACT", "PERSON", "CONFIDENTIAL"}
)
RANK = {"ALLOW": 0, "PSEUDONYMIZE": 1, "REDACT": 2, "BLOCK": 3}
SOURCE_ORDER = {"rule": 0, "model": 1}
FIELDS = frozenset({"type", "source", "action", "start", "end", "confidence"})
MAX_TEXT_CODEPOINTS = 65536   # assumption A5: 64 KiB body limit, section 02 / 06
MAX_FINDINGS = 10000          # assumption A6


class Finding(NamedTuple):
    type: str
    source: str
    action: str
    start: int
    end: int
    confidence: float


class Segment(NamedTuple):
    start: int
    end: int
    action: str
    type: str
    source: str


class MergeResult(NamedTuple):
    decision: str          # strongest action over all findings; BLOCK on any error
    segments: tuple        # sorted, disjoint Segment tuple; empty on error
    error: str | None      # content-free error code or None


def _block(code: str) -> MergeResult:
    return MergeResult("BLOCK", (), code)


# --------------------------------------------------------------------------- validation

def _is_int(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def validate(findings, text_length, known_types=DATA_CLASSES):
    """V1 to V10. Returns (list_of_Finding, None) or (None, error_code)."""
    if not _is_int(text_length) or not 0 <= text_length <= MAX_TEXT_CODEPOINTS:
        return None, "TEXT_LENGTH_INVALID"
    if not isinstance(findings, (list, tuple)):
        return None, "FINDINGS_NOT_LIST"
    if len(findings) > MAX_FINDINGS:
        return None, "TOO_MANY_FINDINGS"
    out = []
    for raw in findings:
        if not isinstance(raw, dict):
            return None, "FINDING_NOT_OBJECT"
        if set(raw) != FIELDS:
            return None, "FINDING_FIELDS"
        ftype, source, action = raw["type"], raw["source"], raw["action"]
        start, end, conf = raw["start"], raw["end"], raw["confidence"]
        if not isinstance(ftype, str) or ftype not in known_types:
            return None, "TYPE_UNKNOWN"
        if not isinstance(source, str) or source not in SOURCE_ORDER:
            return None, "SOURCE_UNKNOWN"
        if not isinstance(action, str) or action not in RANK:
            return None, "ACTION_UNKNOWN"
        if not _is_int(start) or not _is_int(end):
            return None, "OFFSET_NOT_INTEGER"
        if not start < end:
            return None, "SPAN_EMPTY_OR_INVERTED"
        if start < 0 or end > text_length:
            return None, "SPAN_OUT_OF_RANGE"
        if isinstance(conf, bool) or not isinstance(conf, (int, float)) or not 0.0 <= conf <= 1.0:
            return None, "CONFIDENCE_INVALID"
        out.append(Finding(ftype, source, action, start, end, float(conf)))
    return out, None


# --------------------------------------------------------------------------- merge

def winner_key(f: Finding) -> tuple:
    """Total order over distinct findings; the smallest key wins the segment label.

    K1 strongest action, K2 rule before model (change proposal CP-1),
    K3 longest span, K4 smaller start, K5 type by code point, K6 higher confidence.
    K1 to K5 fix (start, end, action, type, source); K6 only completes the order.
    """
    return (-RANK[f.action], SOURCE_ORDER[f.source], -(f.end - f.start), f.start, f.type, -f.confidence)


def _cluster(items: list) -> list:
    """Union of transitively overlapping spans (strict overlap, touching is not overlap)."""
    ordered = sorted(items, key=lambda f: (f.start, f.end) + winner_key(f))
    clusters = []
    for f in ordered:
        if clusters and f.start < clusters[-1][1]:
            clusters[-1][1] = max(clusters[-1][1], f.end)
            clusters[-1][2].append(f)
        else:
            clusters.append([f.start, f.end, [f]])
    segments = []
    for start, end, members in clusters:
        win = min(members, key=winner_key)
        segments.append(Segment(start, end, win.action, win.type, win.source))
    return segments


def _subtract(base: list, cut: list) -> list:
    """Parts of the sorted disjoint segments `base` not covered by sorted disjoint `cut`."""
    pieces = []
    j = 0
    for seg in base:
        pos = seg.start
        while j < len(cut) and cut[j].end <= pos:
            j += 1
        k = j
        while k < len(cut) and cut[k].start < seg.end:
            if cut[k].start > pos:
                pieces.append(seg._replace(start=pos, end=cut[k].start))
            pos = max(pos, cut[k].end)
            k += 1
        if pos < seg.end:
            pieces.append(seg._replace(start=pos, end=seg.end))
    return pieces


def _coalesce(segments: list) -> list:
    """Merge touching neighbours with equal action and equal type (step S5)."""
    out = []
    for seg in segments:
        if out and out[-1].end == seg.start and out[-1].action == seg.action and out[-1].type == seg.type:
            prev = out[-1]
            source = "rule" if "rule" in (prev.source, seg.source) else "model"
            out[-1] = Segment(prev.start, seg.end, prev.action, prev.type, source)
        else:
            out.append(seg)
    return out


def _postconditions_hold(segments: list, items: list, text_length: int) -> bool:
    """Runtime self-check (INV-SPM-01, -02, -04, -05); a violation blocks."""
    last_end = 0
    for seg in segments:
        if not (last_end <= seg.start < seg.end <= text_length):
            return False
        last_end = seg.end
    starts = [seg.start for seg in segments]
    for f in items:
        i = bisect_right(starts, f.start) - 1
        if i < 0 or segments[i].end <= f.start:
            return False      # start not covered
        if f.action == "ALLOW":
            pos = segments[i].end
            while pos < f.end:      # ALLOW findings may be split, but never left with a gap
                i += 1
                if i >= len(segments) or segments[i].start != pos:
                    return False
                pos = segments[i].end
            continue
        if segments[i].end < f.end:
            return False      # protective finding not contained in exactly one segment
        seg = segments[i]
        if RANK[seg.action] < RANK[f.action]:
            return False
        if f.source == "rule" and f.action != "ALLOW" and seg.action == f.action and seg.source != "rule":
            return False      # model relabelled a rule hit with the same action
    return True


def merge(findings, text_length, known_types=DATA_CLASSES) -> MergeResult:
    """S1 to S6. Pure function; deterministic; independent of input order."""
    items, error = validate(findings, text_length, known_types)
    if error:
        return _block(error)
    decision = "ALLOW"
    for f in items:
        if RANK[f.action] > RANK[decision]:
            decision = f.action
    protective = _cluster([f for f in items if f.action != "ALLOW"])
    allowed = _subtract(_cluster([f for f in items if f.action == "ALLOW"]), protective)
    segments = _coalesce(sorted(protective + allowed, key=lambda s: s.start))
    if not _postconditions_hold(segments, items, text_length):
        return _block("INTERNAL_INVARIANT")
    return MergeResult(decision, tuple(segments), None)


# --------------------------------------------------------------------------- oracle

def oracle(items: list, text_length: int) -> tuple:
    """Independent reference: union-find components plus code point labelling."""
    def components(group):
        parent = list(range(len(group)))

        def find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x
        for a, b in itertools.combinations(range(len(group)), 2):
            if group[a].start < group[b].end and group[b].start < group[a].end:
                parent[find(a)] = find(b)
        comps = {}
        for idx, f in enumerate(group):
            comps.setdefault(find(idx), []).append(f)
        return comps.values()

    label = [None] * text_length
    for comp in components([f for f in items if f.action == "ALLOW"]):
        win = min(comp, key=winner_key)
        for f in comp:
            for cp in range(f.start, f.end):
                label[cp] = (win.action, win.type, win.source)
    for comp in components([f for f in items if f.action != "ALLOW"]):
        win = min(comp, key=winner_key)
        for f in comp:
            for cp in range(f.start, f.end):
                label[cp] = (win.action, win.type, win.source)
    runs = []
    for cp, lab in enumerate(label):
        if lab is None:
            continue
        if runs and runs[-1][1] == cp and runs[-1][2] == lab[0] and runs[-1][3] == lab[1]:
            runs[-1][1] = cp + 1
            runs[-1][4] = runs[-1][4] or lab[2] == "rule"
        else:
            runs.append([cp, cp + 1, lab[0], lab[1], lab[2] == "rule"])
    return tuple(Segment(s, e, a, t, "rule" if r else "model") for s, e, a, t, r in runs)


# --------------------------------------------------------------------------- self-test

class Report:
    def __init__(self) -> None:
        self.counts: dict = {}
        self.failures: list = []

    def check(self, group: str, ok: bool, detail: str) -> None:
        self.counts[group] = self.counts.get(group, 0) + 1
        if not ok:
            self.failures.append(f"{group}: {detail}")


def fd(ftype, source, action, start, end, confidence=0.9) -> dict:
    return {"type": ftype, "source": source, "action": action,
            "start": start, "end": end, "confidence": confidence}


def _ahv_ok(digits: str) -> bool:
    body, check = digits[:12], int(digits[12])
    total = sum(int(c) * (1 if i % 2 == 0 else 3) for i, c in enumerate(body))
    return (10 - total % 10) % 10 == check


def _iban_ok(iban: str) -> bool:
    compact = iban.replace(" ", "")
    moved = compact[4:] + compact[:4]
    return int("".join(str(int(ch, 36)) for ch in moved)) % 97 == 1


def check_vectors(report: Report) -> int:
    rows = [json.loads(line) for line in (HERE / "vectors.jsonl").read_text("utf-8").splitlines() if line.strip()]
    ids = set()
    for row in rows:
        vid = row["id"]
        report.check("vectors", vid not in ids, f"{vid}: duplicate id")
        ids.add(vid)
        text = row["text"]
        for m in re.finditer(r"756\.\d{4}\.\d{4}\.\d{2}", text):
            report.check("vectors", _ahv_ok(m.group().replace(".", "")), f"{vid}: AHV check digit")
        for m in re.finditer(r"CH\d{2}(?: \w{4}){4} \w", text):
            report.check("vectors", _iban_ok(m.group()), f"{vid}: IBAN MOD-97")
        result = merge(row["findings"], len(text))
        got = [{"type": s.type, "start": s.start, "end": s.end, "action": s.action, "source": s.source}
               for s in result.segments]
        report.check("vectors", got == row["expect"], f"{vid}: segments differ")
        report.check("vectors", result.decision == row["expect_decision"], f"{vid}: decision")
        report.check("vectors", result.error == row["expect_error"], f"{vid}: error code")
        for exp in row["expect"]:
            report.check("vectors", 0 <= exp["start"] < exp["end"] <= len(text), f"{vid}: expect range")
    return len(rows)


def check_fail_closed(report: Report) -> None:
    ok = fd("PERSON", "model", "PSEUDONYMIZE", 0, 4)
    cases = [
        (None, 10, "FINDINGS_NOT_LIST"),
        ({"a": 1}, 10, "FINDINGS_NOT_LIST"),
        ([ok], -1, "TEXT_LENGTH_INVALID"),
        ([ok], True, "TEXT_LENGTH_INVALID"),
        ([ok], 10.0, "TEXT_LENGTH_INVALID"),
        ([ok], MAX_TEXT_CODEPOINTS + 1, "TEXT_LENGTH_INVALID"),
        ([ok] * (MAX_FINDINGS + 1), 10, "TOO_MANY_FINDINGS"),
        (["PERSON"], 10, "FINDING_NOT_OBJECT"),
        ([{**ok, "value": "x"}], 10, "FINDING_FIELDS"),
        ([{k: v for k, v in ok.items() if k != "confidence"}], 10, "FINDING_FIELDS"),
        ([{**ok, "type": "UNKNOWN"}], 10, "TYPE_UNKNOWN"),
        ([{**ok, "type": "person"}], 10, "TYPE_UNKNOWN"),
        ([{**ok, "type": 7}], 10, "TYPE_UNKNOWN"),
        ([{**ok, "source": "llm"}], 10, "SOURCE_UNKNOWN"),
        ([{**ok, "action": "MASK"}], 10, "ACTION_UNKNOWN"),
        ([{**ok, "action": "block"}], 10, "ACTION_UNKNOWN"),
        ([{**ok, "start": True}], 10, "OFFSET_NOT_INTEGER"),
        ([{**ok, "end": 4.0}], 10, "OFFSET_NOT_INTEGER"),
        ([{**ok, "start": "0"}], 10, "OFFSET_NOT_INTEGER"),
        ([{**ok, "start": 4, "end": 4}], 10, "SPAN_EMPTY_OR_INVERTED"),
        ([{**ok, "start": 5, "end": 4}], 10, "SPAN_EMPTY_OR_INVERTED"),
        ([{**ok, "start": -1}], 10, "SPAN_OUT_OF_RANGE"),
        ([{**ok, "end": 11}], 10, "SPAN_OUT_OF_RANGE"),
        ([ok], 0, "SPAN_OUT_OF_RANGE"),
        ([{**ok, "confidence": 1.5}], 10, "CONFIDENCE_INVALID"),
        ([{**ok, "confidence": float("nan")}], 10, "CONFIDENCE_INVALID"),
        ([{**ok, "confidence": None}], 10, "CONFIDENCE_INVALID"),
        ([ok, {**ok, "end": 99}], 10, "SPAN_OUT_OF_RANGE"),
    ]
    for findings, length, code in cases:
        res = merge(findings, length)
        report.check("fail_closed", res == MergeResult("BLOCK", (), code), f"expected {code}, got {res.error}")
    # error codes are fixed identifiers, never content
    report.check("fail_closed", all(re.fullmatch(r"[A-Z_]+", c[2]) for c in cases), "code format")


def check_rule_precedence(report: Report) -> None:
    """INV-SPM-05: named counterexample attempts against 'model never overrides a rule hit'."""
    rule = fd("FINANCIAL", "rule", "REDACT", 10, 36, 1.0)
    attempts = {
        "model ALLOW over rule, longer": [rule, fd("FINANCIAL", "model", "ALLOW", 0, 50)],
        "model ALLOW exactly on rule": [rule, fd("FINANCIAL", "model", "ALLOW", 10, 36)],
        "model shorter inside rule, weaker": [rule, fd("PERSON", "model", "PSEUDONYMIZE", 12, 20)],
        "model shorter inside rule, same action other type": [rule, fd("CONTACT", "model", "REDACT", 12, 20)],
        "model same span contradictory type": [rule, fd("PERSON", "model", "REDACT", 10, 36, 1.0)],
        "model longer same action contradictory type": [rule, fd("CONTACT", "model", "REDACT", 0, 50, 1.0)],
        "model partial overlap left, weaker": [rule, fd("PERSON", "model", "PSEUDONYMIZE", 4, 14)],
        "model partial overlap right, ALLOW": [rule, fd("PERSON", "model", "ALLOW", 30, 45)],
        "model many short ALLOW pieces": [rule] + [fd("PERSON", "model", "ALLOW", i, i + 2) for i in range(0, 48, 2)],
        "model touching left, same type": [rule, fd("FINANCIAL", "model", "PSEUDONYMIZE", 0, 10)],
    }
    for name, findings in attempts.items():
        for perm in (findings, list(reversed(findings))):
            res = merge(perm, 50)
            seg = [s for s in res.segments if s.start <= 10 and 36 <= s.end]
            good = (res.error is None and len(seg) == 1 and RANK[seg[0].action] >= RANK["REDACT"]
                    and (seg[0].action != "REDACT" or (seg[0].source == "rule" and seg[0].type == "FINANCIAL")))
            report.check("rule_precedence", good, name)
    # stronger model finding may escalate, never weaken
    res = merge([fd("CONTACT", "rule", "PSEUDONYMIZE", 5, 20), fd("HIGH_RISK", "model", "BLOCK", 0, 30)], 30)
    report.check("rule_precedence", res.decision == "BLOCK" and res.segments[0].action == "BLOCK", "escalation")


def random_findings(rng: random.Random, length: int, n: int, sources=("rule", "model")) -> list:
    grid = sorted(rng.sample(range(length + 1), min(length + 1, 6)))   # shared edges -> many ties
    types = sorted(DATA_CLASSES)
    out = []
    for _ in range(n):
        if rng.random() < 0.5 and len(grid) >= 2:
            start, end = sorted(rng.sample(grid, 2))
        else:
            start = rng.randrange(length)
            end = rng.randrange(start + 1, length + 1)
        out.append(fd(rng.choice(types), rng.choice(sources),
                      rng.choices(list(RANK), weights=(3, 4, 3, 1))[0], start, end,
                      rng.choice((0.2, 0.5, 0.5, 0.9, 1.0))))
    return out


def check_properties(report: Report, trials: int, seed: int) -> None:
    rng = random.Random(seed)
    for trial in range(trials):
        length = rng.randint(1, 60)
        raw = random_findings(rng, length, rng.randint(0, 10))
        res = merge(raw, length)
        items, _ = validate(raw, length)
        segs = res.segments
        report.check("prop", res.error is None, f"trial {trial}: unexpected error {res.error}")
        # INV-SPM-01 sorted, disjoint, in range, canonical (no equal touching neighbours)
        report.check("prop", all(s.start < s.end for s in segs), f"trial {trial}: empty segment")
        report.check("prop", all(a.end <= b.start for a, b in zip(segs, segs[1:])), f"trial {trial}: overlap/unsorted")
        report.check("prop", all(not (a.end == b.start and (a.action, a.type) == (b.action, b.type))
                                 for a, b in zip(segs, segs[1:])), f"trial {trial}: not canonical")
        cover = [None] * length
        for s in segs:
            for cp in range(s.start, s.end):
                cover[cp] = s
        strongest = [-1] * length
        for f in items:
            for cp in range(f.start, f.end):
                strongest[cp] = max(strongest[cp], RANK[f.action])
        # INV-SPM-02 coverage equals the union of inputs; INV-SPM-03 protective points stay covered
        report.check("prop", all((cover[cp] is None) == (strongest[cp] < 0) for cp in range(length)),
                     f"trial {trial}: coverage differs from input union")
        # INV-SPM-04 action per code point never weaker
        report.check("prop", all(cover[cp] is None or RANK[cover[cp].action] >= strongest[cp]
                                 for cp in range(length)), f"trial {trial}: weaker action")
        # INV-SPM-06 overall decision
        expect_dec = max((f.action for f in items), key=RANK.get, default="ALLOW")
        report.check("prop", res.decision == expect_dec, f"trial {trial}: decision")
        report.check("prop", (res.decision == "BLOCK") == any(f.action == "BLOCK" for f in items),
                     f"trial {trial}: block")
        # INV-SPM-07 equality with the independent oracle
        report.check("prop", segs == oracle(items, length), f"trial {trial}: oracle mismatch")
        # INV-SPM-08 order independence (shuffles and reversal)
        for _ in range(3):
            perm = raw[:]
            rng.shuffle(perm)
            report.check("perm", merge(perm, length) == res, f"trial {trial}: order dependent")
        report.check("perm", merge(list(reversed(raw)), length) == res, f"trial {trial}: reversal")


def check_model_monotonic(report: Report, trials: int, seed: int) -> None:
    """INV-SPM-05 / -09: adding model findings never weakens or shortens rule results."""
    rng = random.Random(seed)
    for trial in range(trials):
        length = rng.randint(1, 50)
        rules = random_findings(rng, length, rng.randint(1, 5), sources=("rule",))
        models = random_findings(rng, length, rng.randint(1, 6), sources=("model",))
        base = merge(rules, length)
        both = merge(rules + models, length)
        act_base = [-1] * length
        act_both = [-1] * length
        for s in base.segments:
            for cp in range(s.start, s.end):
                act_base[cp] = RANK[s.action]
        for s in both.segments:
            for cp in range(s.start, s.end):
                act_both[cp] = RANK[s.action]
        report.check("model_monotonic", all(act_both[cp] >= act_base[cp] for cp in range(length)),
                     f"trial {trial}: model weakened a rule result")
        for r in rules:
            if r["action"] == "ALLOW":
                continue
            seg = [s for s in both.segments if s.start <= r["start"] and r["end"] <= s.end]
            report.check("model_monotonic", len(seg) == 1, f"trial {trial}: rule hit shortened or split")
            if seg and seg[0].action == r["action"]:
                report.check("model_monotonic", seg[0].source == "rule", f"trial {trial}: rule hit relabelled")
        if all(m["action"] == "ALLOW" for m in models):
            prot = lambda res: [s for s in res.segments if s.action != "ALLOW"]  # noqa: E731
            report.check("model_monotonic", prot(both) == prot(base), f"trial {trial}: ALLOW changed protection")


def check_exhaustive_permutations(report: Report, sets: int, seed: int) -> None:
    rng = random.Random(seed)
    for trial in range(sets):
        length = rng.randint(1, 20)
        raw = random_findings(rng, length, rng.randint(2, 5))
        ref = merge(raw, length)
        report.check("perm_exhaustive", all(merge(list(p), length) == ref for p in itertools.permutations(raw)),
                     f"set {trial}: order dependent")


def check_tie_breaker(report: Report) -> None:
    """Each row of the tie-breaker table: two findings differing from K_i on; the expected one wins."""
    a = Finding("PERSON", "model", "PSEUDONYMIZE", 2, 8, 0.5)
    rows = [
        ("K1 action", a._replace(action="REDACT"), a),
        ("K2 source", a._replace(source="rule"), a._replace(start=0, end=10)),
        ("K3 length", a._replace(start=1, end=8), a),
        ("K4 start", a, a._replace(start=3, end=9)),
        ("K5 type", a._replace(type="CONTACT"), a),
        ("K6 confidence", a._replace(confidence=0.9), a),
    ]
    for name, winner, loser in rows:
        report.check("tie_breaker", winner_key(winner) < winner_key(loser), name)
    report.check("tie_breaker", winner_key(a) == winner_key(Finding(*a)), "equal keys only for equal findings")
    rng = random.Random(7)
    pool = [Finding(*[rng.choice(v) for v in (sorted(DATA_CLASSES), ("rule", "model"), list(RANK))],
                    s, s + rng.randint(1, 3), rng.choice((0.1, 0.5))) for s in range(0, 30)]
    for x, y in itertools.combinations(pool, 2):
        report.check("tie_breaker", (winner_key(x) == winner_key(y)) == (x == y), "total order over distinct")


def main() -> int:
    t0 = time.perf_counter()
    report = Report()
    n_vectors = check_vectors(report)
    check_fail_closed(report)
    check_rule_precedence(report)
    check_tie_breaker(report)
    check_properties(report, trials=5000, seed=20261214)
    check_model_monotonic(report, trials=2000, seed=20261215)
    check_exhaustive_permutations(report, sets=200, seed=20261216)
    elapsed = time.perf_counter() - t0
    report.check("budget", elapsed < 30.0, f"self-test took {elapsed:.1f} s")
    print(f"vectors: {n_vectors} rows")
    for group, count in report.counts.items():
        print(f"{group:16s} {count:7d} checks")
    print(f"elapsed: {elapsed:.2f} s (seeds 20261214, 20261215, 20261216)")
    if report.failures:
        for line in report.failures[:20]:
            print("FAIL", line)
        print(f"RESULT: FAIL ({len(report.failures)} failures)")
        return 1
    print("RESULT: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
