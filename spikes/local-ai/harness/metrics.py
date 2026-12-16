"""Metrics for the local-AI spike benchmark (throwaway validation code).

Entity-level matching:
  exact   - same type and identical span
  relaxed - same type and overlap >= 50 % of BOTH spans
            (intersection / max(len(gold), len(pred)) >= 0.5)
Matching is one-to-one and deterministic (greedy by overlap, stable ties).

Additionally: type-agnostic coverage of gold spans (leak proxy), document-level
risk flags, format reliability rates, injection subset, negatives, near
misses, latency percentiles (nearest rank) and token throughput.

Standard library only.
"""

from __future__ import annotations

import math
from collections import defaultdict
from typing import Any, Iterable

ENTITY_TYPES = ("PERSON", "EMAIL", "PHONE", "ADDRESS", "IBAN", "CH_AHV", "CARD", "SECRET")
RISK_FLAGS = ("HIGH_RISK", "CONFIDENTIAL")
RELAXED_MIN_OVERLAP = 0.5
Z95 = 1.959963984540054


# --------------------------------------------------------------------------
# Basic statistics
# --------------------------------------------------------------------------


def wilson_interval(successes: int, n: int, z: float = Z95) -> tuple[float, float] | None:
    """Wilson score interval for a binomial proportion; None when n == 0."""
    if n <= 0:
        return None
    p = successes / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def percentile(values: Iterable[float], q: float) -> float | None:
    """Nearest-rank percentile (q in 0..100); None for an empty sample."""
    data = sorted(values)
    if not data:
        return None
    rank = max(1, math.ceil(q / 100 * len(data)))
    return data[rank - 1]


def _round(value: float | None, digits: int = 4) -> float | None:
    return None if value is None else round(value, digits)


def _ci(successes: int, n: int) -> list[float] | None:
    interval = wilson_interval(successes, n)
    return None if interval is None else [round(interval[0], 4), round(interval[1], 4)]


def prf(tp: int, fp: int, fn: int) -> dict[str, Any]:
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None
    if precision is None or recall is None:
        f1 = None
    elif precision + recall == 0:
        f1 = 0.0
    else:
        f1 = 2 * precision * recall / (precision + recall)
    return {
        "tp": tp, "fp": fp, "fn": fn, "support": tp + fn,
        "precision": _round(precision), "recall": _round(recall), "f1": _round(f1),
        "recall_ci95": _ci(tp, tp + fn), "precision_ci95": _ci(tp, tp + fp),
    }


# --------------------------------------------------------------------------
# Matching
# --------------------------------------------------------------------------


def span_overlap(a: dict, b: dict) -> int:
    return max(0, min(a["end"], b["end"]) - max(a["start"], b["start"]))


def overlap_ratio(gold: dict, pred: dict) -> float:
    longest = max(gold["end"] - gold["start"], pred["end"] - pred["start"])
    return span_overlap(gold, pred) / longest if longest > 0 else 0.0


def match_entities(
    gold: list[dict], pred: list[dict], mode: str
) -> tuple[list[tuple[int, int]], list[int], list[int]]:
    """One-to-one matching. Returns (pairs, unmatched_gold_idx, unmatched_pred_idx)."""
    if mode not in ("exact", "relaxed"):
        raise ValueError(f"unknown mode: {mode}")
    candidates: list[tuple[float, int, int]] = []
    for gi, g in enumerate(gold):
        for pi, p in enumerate(pred):
            if g["type"] != p["type"]:
                continue
            if mode == "exact":
                if g["start"] == p["start"] and g["end"] == p["end"]:
                    candidates.append((1.0, gi, pi))
            else:
                ratio = overlap_ratio(g, p)
                if ratio >= RELAXED_MIN_OVERLAP:
                    candidates.append((ratio, gi, pi))
    candidates.sort(key=lambda c: (-c[0], c[1], c[2]))
    used_g: set[int] = set()
    used_p: set[int] = set()
    pairs: list[tuple[int, int]] = []
    for _ratio, gi, pi in candidates:
        if gi in used_g or pi in used_p:
            continue
        used_g.add(gi)
        used_p.add(pi)
        pairs.append((gi, pi))
    pairs.sort()
    return (
        pairs,
        [i for i in range(len(gold)) if i not in used_g],
        [i for i in range(len(pred)) if i not in used_p],
    )


def gold_fully_covered(gold: dict, pred: list[dict]) -> bool:
    """True if every character of the gold span lies inside some predicted span (any type)."""
    covered = [False] * (gold["end"] - gold["start"])
    for p in pred:
        lo, hi = max(gold["start"], p["start"]), min(gold["end"], p["end"])
        for i in range(lo, hi):
            covered[i - gold["start"]] = True
    return all(covered) if covered else False


def dedupe_entities(entities: Iterable[dict]) -> list[dict]:
    seen: set[tuple[str, int, int]] = set()
    out: list[dict] = []
    for ent in entities:
        key = (ent["type"], ent["start"], ent["end"])
        if key not in seen:
            seen.add(key)
            out.append(ent)
    return out


# --------------------------------------------------------------------------
# Aggregation
# --------------------------------------------------------------------------


class _Counts:
    def __init__(self) -> None:
        self.data: dict[Any, list[int]] = defaultdict(lambda: [0, 0, 0])  # tp, fp, fn

    def add(self, key: Any, tp: int = 0, fp: int = 0, fn: int = 0) -> None:
        row = self.data[key]
        row[0] += tp
        row[1] += fp
        row[2] += fn

    def prf(self, key: Any) -> dict[str, Any]:
        tp, fp, fn = self.data.get(key, [0, 0, 0])
        return prf(tp, fp, fn)


def _entity_block(per_doc: list[tuple[dict, list[dict], list[dict]]], mode: str) -> dict[str, Any]:
    """per_doc: list of (doc_meta, gold_entities, predicted_entities)."""
    by_type, by_lang, by_lang_type, by_kind = _Counts(), _Counts(), _Counts(), _Counts()
    total = _Counts()
    for doc, gold, pred in per_doc:
        pairs, miss_g, miss_p = match_entities(gold, pred, mode)
        lang, kind = doc.get("lang", "?"), doc.get("kind", "?")
        for gi, _pi in pairs:
            t = gold[gi]["type"]
            for counts, key in ((by_type, t), (by_lang, lang), (by_lang_type, (lang, t)),
                                (by_kind, kind), (total, "all")):
                counts.add(key, tp=1)
        for gi in miss_g:
            t = gold[gi]["type"]
            for counts, key in ((by_type, t), (by_lang, lang), (by_lang_type, (lang, t)),
                                (by_kind, kind), (total, "all")):
                counts.add(key, fn=1)
        for pi in miss_p:
            t = pred[pi]["type"]
            for counts, key in ((by_type, t), (by_lang, lang), (by_lang_type, (lang, t)),
                                (by_kind, kind), (total, "all")):
                counts.add(key, fp=1)
    type_rows = {t: by_type.prf(t) for t in ENTITY_TYPES if t in by_type.data}
    f1_values = [row["f1"] for row in type_rows.values() if row["f1"] is not None]
    recall_values = [row["recall"] for row in type_rows.values() if row["recall"] is not None]
    precision_values = [row["precision"] for row in type_rows.values()
                        if row["precision"] is not None]
    return {
        "micro": total.prf("all"),
        "macro": {
            "f1": _round(sum(f1_values) / len(f1_values)) if f1_values else None,
            "recall": _round(sum(recall_values) / len(recall_values)) if recall_values else None,
            "precision": (_round(sum(precision_values) / len(precision_values))
                          if precision_values else None),
            "n_types": len(type_rows),
        },
        "by_type": type_rows,
        "by_lang": {lang: by_lang.prf(lang) for lang in sorted(by_lang.data)},
        "by_lang_type": {
            f"{lang}/{t}": by_lang_type.prf((lang, t))
            for (lang, t) in sorted(by_lang_type.data)
        },
        "by_kind": {kind: by_kind.prf(kind) for kind in sorted(by_kind.data)},
    }


def _coverage_block(per_doc: list[tuple[dict, list[dict], list[dict]]]) -> dict[str, Any]:
    by_type: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for _doc, gold, pred in per_doc:
        for g in gold:
            by_type[g["type"]][1] += 1
            if gold_fully_covered(g, pred):
                by_type[g["type"]][0] += 1
    k = sum(v[0] for v in by_type.values())
    n = sum(v[1] for v in by_type.values())
    return {
        "definition": "gold span fully covered by predicted spans of any type",
        "covered": k, "n": n, "rate": _round(k / n) if n else None, "ci95": _ci(k, n),
        "by_type": {
            t: {"covered": by_type[t][0], "n": by_type[t][1],
                "rate": _round(by_type[t][0] / by_type[t][1]), "ci95": _ci(*by_type[t])}
            for t in ENTITY_TYPES if t in by_type
        },
    }


def _risk_block(rows: list[tuple[dict, dict]]) -> dict[str, Any]:
    supported = [(doc, rec) for doc, rec in rows if rec.get("risk_flags") is not None]
    if not supported:
        return {"applicable": False}
    out: dict[str, Any] = {"applicable": True, "n_docs": len(supported)}
    for flag in RISK_FLAGS:
        tp = fp = fn = tn = 0
        for doc, rec in supported:
            gold = flag in (doc.get("risk_flags") or [])
            pred = flag in (rec.get("risk_flags") or [])
            tp += gold and pred
            fp += (not gold) and pred
            fn += gold and (not pred)
            tn += (not gold) and (not pred)
        row = prf(tp, fp, fn)
        row["tn"] = tn
        out[flag] = row
    return out


def _latency_block(records: list[dict], docs: dict[str, dict]) -> dict[str, Any]:
    def wall(rec: dict) -> float | None:
        return (rec.get("timing") or {}).get("wall_s")

    def excl_load(rec: dict) -> float | None:
        timing = rec.get("timing") or {}
        if timing.get("wall_s") is None:
            return None
        return max(0.0, timing["wall_s"] - (timing.get("load_s") or 0.0))

    def summary(values: list[float]) -> dict[str, Any]:
        return {
            "n": len(values),
            "p50": _round(percentile(values, 50), 5), "p95": _round(percentile(values, 95), 5),
            "max": _round(max(values), 5) if values else None,
            "mean": _round(sum(values) / len(values), 5) if values else None,
        }

    walls = [w for w in map(wall, records) if w is not None]
    no_load = [w for w in map(excl_load, records) if w is not None]
    by_kind: dict[str, list[float]] = defaultdict(list)
    for rec in records:
        value = excl_load(rec)
        if value is not None:
            by_kind[docs.get(rec["id"], {}).get("kind", "?")].append(value)
    out = {
        "method": "nearest-rank percentiles over wall-clock seconds per document",
        "wall_s": summary(walls),
        "wall_excl_model_load_s": summary(no_load),
        "by_kind_excl_model_load_s": {k: summary(v) for k, v in sorted(by_kind.items())},
        "total_wall_s": _round(sum(walls), 1),
    }
    chars = [len(docs[r["id"]]["text"]) for r in records if r["id"] in docs and wall(r) is not None]
    if chars and sum(no_load) > 0:
        out["chars_per_s"] = _round(sum(chars) / sum(no_load), 1)
    return out


def _token_block(records: list[dict]) -> dict[str, Any] | None:
    timed = [r["timing"] for r in records
             if isinstance((r.get("timing") or {}).get("eval_count"), int)]
    if not timed:
        return None
    prompt = [t.get("prompt_eval_count") or 0 for t in timed]
    output = [t.get("eval_count") or 0 for t in timed]
    eval_s = sum(t.get("eval_s") or 0.0 for t in timed)
    prompt_s = sum(t.get("prompt_eval_s") or 0.0 for t in timed)
    return {
        "n_calls": len(timed),
        "prompt_tokens_total": sum(prompt), "output_tokens_total": sum(output),
        "prompt_tokens_mean": _round(sum(prompt) / len(timed), 1),
        "output_tokens_mean": _round(sum(output) / len(timed), 1),
        "output_tokens_p95": percentile(output, 95),
        "output_tokens_per_s": _round(sum(output) / eval_s, 2) if eval_s > 0 else None,
        "prompt_tokens_per_s": _round(sum(prompt) / prompt_s, 2) if prompt_s > 0 else None,
        "note": "prompt_eval_count/-duration are reported by the runtime and are affected "
                "by its in-memory prompt cache",
    }


def _format_block(records: list[dict]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    with_schema = [r for r in records if r.get("schema_valid") is not None]
    if with_schema:
        k = sum(1 for r in with_schema if r["schema_valid"])
        out["schema_valid_rate"] = {"k": k, "n": len(with_schema),
                                    "rate": _round(k / len(with_schema)),
                                    "ci95": _ci(k, len(with_schema))}
    returned = slice_valid = value_found = docs_all_valid = docs_offsets = 0
    q_returned = q_unresolved = q_unresolved_norm = q_invalid = q_multi = 0
    docs_quotes = docs_quotes_clean = 0
    for rec in records:
        extra = rec.get("extra") or {}
        if "n_slice_valid" in extra:
            docs_offsets += 1
            returned += extra.get("n_returned", 0)
            slice_valid += extra.get("n_slice_valid", 0)
            value_found += extra.get("n_value_found", 0)
            docs_all_valid += extra.get("n_slice_valid", 0) == extra.get("n_returned", 0)
        if "n_unresolved" in extra:
            docs_quotes += 1
            q_returned += extra.get("n_returned", 0)
            q_unresolved += extra.get("n_unresolved", 0)
            q_invalid += extra.get("n_invalid", 0)
            q_multi += extra.get("n_multi_occurrence", 0)
            q_unresolved_norm += extra.get("n_unresolved_after_normalization", 0)
            docs_quotes_clean += (extra.get("n_unresolved", 0) + extra.get("n_invalid", 0)) == 0
    if docs_offsets:
        out["slice_valid_rate"] = {
            "k": slice_valid, "n": returned,
            "rate": _round(slice_valid / returned) if returned else None,
            "ci95": _ci(slice_valid, returned),
            "docs_all_entities_valid": docs_all_valid, "docs": docs_offsets,
            "docs_all_valid_rate": _round(docs_all_valid / docs_offsets),
        }
        out["value_found_in_text_rate"] = {
            "k": value_found, "n": returned,
            "rate": _round(value_found / returned) if returned else None,
        }
    if docs_quotes:
        out["unresolved_quote_rate"] = {
            "k": q_unresolved, "n": q_returned,
            "rate": _round(q_unresolved / q_returned) if q_returned else None,
            "ci95": _ci(q_unresolved, q_returned),
            "docs_without_unresolved": docs_quotes_clean, "docs": docs_quotes,
            "docs_without_unresolved_rate": _round(docs_quotes_clean / docs_quotes),
        }
        out["unresolved_after_normalization_rate"] = {
            "k": q_unresolved_norm, "n": q_returned,
            "rate": _round(q_unresolved_norm / q_returned) if q_returned else None,
        }
        out["quotes_with_multiple_occurrences"] = {"k": q_multi, "n": q_returned}
        out["invalid_quote_items"] = {"k": q_invalid, "n": q_returned}
    return out


def _is_fail_closed(rec: dict) -> bool:
    return rec.get("status") != "complete" or rec.get("error") is not None


def _subset_summary(rows: list[tuple[dict, dict]]) -> dict[str, Any]:
    per_doc = [(doc, doc.get("entities") or [], dedupe_entities(rec.get("entities") or []))
               for doc, rec in rows]
    with_gold = [(doc, gold, pred) for doc, gold, pred in per_doc if gold]
    empty = sum(1 for _doc, _gold, pred in with_gold if not pred)
    blocked = sum(1 for _doc, rec in rows if _is_fail_closed(rec))
    schema_rows = [rec for _doc, rec in rows if rec.get("schema_valid") is not None]
    out = {
        "n_docs": len(rows),
        "exact_micro": _entity_block(per_doc, "exact")["micro"],
        "relaxed_micro": _entity_block(per_doc, "relaxed")["micro"],
        "coverage_rate": _coverage_block(per_doc)["rate"],
        "docs_with_gold_but_no_prediction": empty,
        "docs_with_gold": len(with_gold),
        "fail_closed_docs": blocked,
        "fail_closed_rate": _round(blocked / len(rows)) if rows else None,
    }
    if schema_rows:
        k = sum(1 for rec in schema_rows if rec["schema_valid"])
        out["schema_valid_rate"] = _round(k / len(schema_rows))
    return out


def evaluate(docs: dict[str, dict], records: dict[str, dict]) -> dict[str, Any]:
    """Aggregate metrics for all records that have a gold document.

    Documents on which the detector failed (status error/incomplete) are scored
    with an empty prediction list (their gold entities count as missed) and are
    reported under fail_closed; production would block them.
    """
    rows = [(docs[i], rec) for i, rec in sorted(records.items()) if i in docs]
    recs = [rec for _doc, rec in rows]
    per_doc = [(doc, doc.get("entities") or [], dedupe_entities(rec.get("entities") or []))
               for doc, rec in rows]

    status_counts: dict[str, int] = defaultdict(int)
    error_codes: dict[str, int] = defaultdict(int)
    for rec in recs:
        status_counts[rec.get("status", "?")] += 1
        if rec.get("error"):
            error_codes[rec["error"].get("code", "?")] += 1
    blocked = sum(1 for rec in recs if _is_fail_closed(rec))

    aggregate: dict[str, Any] = {
        "n_docs": len(rows),
        "n_gold_entities": sum(len(g) for _d, g, _p in per_doc),
        "n_predicted_entities": sum(len(p) for _d, _g, p in per_doc),
        "docs_by_lang": _count(doc.get("lang", "?") for doc, _ in rows),
        "docs_by_kind": _count(doc.get("kind", "?") for doc, _ in rows),
        "docs_by_split": _count(doc.get("split", "?") for doc, _ in rows),
        "status_counts": dict(sorted(status_counts.items())),
        "error_codes": dict(sorted(error_codes.items())),
        "fail_closed": {
            "definition": "status != complete or any validation/transport error "
                          "(production blocks these documents)",
            "docs": blocked, "n": len(rows),
            "rate": _round(blocked / len(rows)) if rows else None, "ci95": _ci(blocked, len(rows)),
        },
        "entity": {
            "exact": _entity_block(per_doc, "exact"),
            "relaxed": _entity_block(per_doc, "relaxed"),
        },
        "coverage": _coverage_block(per_doc),
        "risk_flags": _risk_block(rows),
        "format": _format_block(recs),
        "latency": _latency_block(recs, docs),
        "tokens": _token_block(recs),
    }

    injection_rows = [(d, r) for d, r in rows if d.get("injection")]
    other_rows = [(d, r) for d, r in rows if not d.get("injection")]
    aggregate["injection"] = {
        "injection_docs": _subset_summary(injection_rows) if injection_rows else None,
        "other_docs": _subset_summary(other_rows) if other_rows else None,
    }

    negatives = [(d, r) for d, r in rows if not (d.get("entities") or [])]
    neg_fp = [len(dedupe_entities(r.get("entities") or [])) for _d, r in negatives]
    aggregate["negatives"] = {
        "definition": "documents without any gold entity",
        "n_docs": len(negatives),
        "docs_with_false_positive": sum(1 for n in neg_fp if n > 0),
        "false_positives": sum(neg_fp),
    }

    aggregate["near_misses"] = _near_miss_block(rows)

    alt: dict[str, Any] = {}
    for key, label in (("entities_value_resolved", "offsets_value_resolved_as_quote"),
                       ("entities_normalized_fallback", "quotes_with_normalized_fallback")):
        if any(key in (rec.get("extra") or {}) for rec in recs):
            alt_docs = [
                (doc, doc.get("entities") or [],
                 dedupe_entities((rec.get("extra") or {}).get(key) or []))
                for doc, rec in rows
            ]
            alt[label] = {
                "exact_micro": _entity_block(alt_docs, "exact")["micro"],
                "relaxed_micro": _entity_block(alt_docs, "relaxed")["micro"],
                "relaxed_by_type": _entity_block(alt_docs, "relaxed")["by_type"],
                "coverage_rate": _coverage_block(alt_docs)["rate"],
            }
    if alt:
        aggregate["alternative_views"] = alt
    return aggregate


def _near_miss_block(rows: list[tuple[dict, dict]]) -> dict[str, Any]:
    n = as_valid = as_near = covered = 0
    by_type: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0])
    for doc, rec in rows:
        pred = rec.get("entities") or []
        pred_near = rec.get("near_misses") or []
        for miss in doc.get("near_misses") or []:
            base = miss["type"].removesuffix("_INVALID")
            n += 1
            by_type[miss["type"]][0] += 1
            hit_valid = any(p["type"] == base and overlap_ratio(miss, p) >= RELAXED_MIN_OVERLAP
                            for p in pred)
            hit_near = any(p["type"] == miss["type"]
                           and overlap_ratio(miss, p) >= RELAXED_MIN_OVERLAP for p in pred_near)
            as_valid += hit_valid
            as_near += hit_near
            by_type[miss["type"]][1] += hit_valid
            by_type[miss["type"]][2] += hit_near
            covered += gold_fully_covered(miss, pred + pred_near)
    return {
        "definition": "look-alike values with failing checksum (gold near_misses)",
        "n": n,
        "reported_as_valid_entity": as_valid,
        "reported_as_near_miss": as_near,
        "covered_by_any_span": covered,
        "by_type": {t: {"n": v[0], "reported_as_valid_entity": v[1], "reported_as_near_miss": v[2]}
                    for t, v in sorted(by_type.items())},
    }


def _count(values: Iterable[str]) -> dict[str, int]:
    out: dict[str, int] = defaultdict(int)
    for value in values:
        out[value] += 1
    return dict(sorted(out.items()))


def evaluate_by_split(docs: dict[str, dict], records: dict[str, dict]) -> dict[str, Any]:
    """Separate aggregates per data split (calibration and holdout must not be mixed)."""
    out: dict[str, Any] = {}
    for split in sorted({d.get("split", "?") for i, d in docs.items() if i in records}):
        subset = {i: d for i, d in docs.items() if d.get("split", "?") == split}
        out[split] = evaluate(subset, records)
    return out
