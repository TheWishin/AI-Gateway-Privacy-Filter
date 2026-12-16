"""Hybrid evaluation without new inference (throwaway validation code).

Combines two stored raw result files - the rule baseline and a model run
(ollama-quotes, ollama-offsets or gliner) - into their union and evaluates it.

Union semantics (Master v0.2 chapter 03 "Verarbeitungsstrategie"):
  * every rule hit is kept; the model can never remove or change a rule hit;
  * a model entity that overlaps a rule hit is dropped (the rule owns the
    contested characters), all other model entities are added;
  * risk flags come from the model run (rules have none);
  * if the model run failed for a document (status != complete or error), the
    rule hits are still kept and the document is marked fail-closed.

Example:
  python combine_hybrid.py --rules results/rules-norm.json \
      --model results/quotes-4b-instruct.json --out results/hybrid-4b-instruct.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import metrics
from run_benchmark import DEFAULT_DATA, load_dataset, now_zurich, write_json_atomic


def overlaps(a: dict, b: dict) -> bool:
    return a["start"] < b["end"] and b["start"] < a["end"]


def combine_record(rule_rec: dict, model_rec: dict) -> dict[str, Any]:
    rule_entities = [dict(e, source="rules") for e in rule_rec.get("entities") or []]
    added: list[dict] = []
    dropped = 0
    for ent in model_rec.get("entities") or []:
        if any(overlaps(ent, rule) for rule in rule_entities):
            dropped += 1
            continue
        added.append(dict(ent, source="model"))
    entities = sorted(rule_entities + added, key=lambda e: (e["start"], e["end"], e["type"]))

    rule_failed = rule_rec.get("status") != "complete" or rule_rec.get("error") is not None
    # A failure on either side keeps the document fail-closed (metrics check status and error).
    failed = rule_rec if rule_failed else model_rec
    status, error = failed.get("status", "error"), failed.get("error")

    timing: dict[str, Any] = dict(model_rec.get("timing") or {})
    rule_wall = (rule_rec.get("timing") or {}).get("wall_s") or 0.0
    if timing.get("wall_s") is not None:
        timing["wall_s"] = round(timing["wall_s"] + rule_wall, 4)
    else:
        timing["wall_s"] = rule_wall

    return {
        "id": rule_rec["id"], "lang": rule_rec.get("lang"), "kind": rule_rec.get("kind"),
        "split": rule_rec.get("split"), "injection": rule_rec.get("injection"),
        "text_chars": rule_rec.get("text_chars"),
        "status": status, "error": error,
        "schema_valid": model_rec.get("schema_valid"),
        "risk_flags": model_rec.get("risk_flags"),
        "entities": entities,
        "near_misses": rule_rec.get("near_misses") or [],
        "timing": timing,
        "extra": {
            "n_rule_entities": len(rule_entities),
            "n_model_entities": len(model_rec.get("entities") or []),
            "n_model_entities_added": len(added),
            "n_model_entities_dropped_overlap": dropped,
            # carry the format counters so the hybrid report keeps the reliability rates
            **{k: v for k, v in (model_rec.get("extra") or {}).items() if k.startswith("n_")},
        },
    }


def combine(rules_result: dict, model_result: dict) -> tuple[dict[str, dict], dict[str, int]]:
    rule_records, model_records = rules_result["records"], model_result["records"]
    common = sorted(set(rule_records) & set(model_records))
    records = {i: combine_record(rule_records[i], model_records[i]) for i in common}
    stats = {
        "docs_combined": len(common),
        "docs_only_in_rules": len(set(rule_records) - set(model_records)),
        "docs_only_in_model": len(set(model_records) - set(rule_records)),
        "model_entities_added": sum(r["extra"]["n_model_entities_added"] for r in records.values()),
        "model_entities_dropped_overlap": sum(
            r["extra"]["n_model_entities_dropped_overlap"] for r in records.values()),
        "rule_entities": sum(r["extra"]["n_rule_entities"] for r in records.values()),
    }
    return records, stats


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--rules", type=Path, required=True, help="result file of rules/rules-norm")
    parser.add_argument("--model", type=Path, required=True,
                        help="result file of ollama-quotes, ollama-offsets or gliner")
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)

    rules_result = json.loads(args.rules.read_text(encoding="utf-8"))
    model_result = json.loads(args.model.read_text(encoding="utf-8"))
    if not rules_result["meta"]["detector"].startswith("rules"):
        print("--rules must point to a rules or rules-norm result", file=sys.stderr)
        return 2
    if rules_result["meta"]["dataset_sha256"] != model_result["meta"]["dataset_sha256"]:
        print("the two result files were computed on different data sets", file=sys.stderr)
        return 2
    docs, sha = load_dataset(args.data)
    if sha != rules_result["meta"]["dataset_sha256"]:
        print("the data set differs from the one used for the result files", file=sys.stderr)
        return 2

    records, stats = combine(rules_result, model_result)
    result = {
        "meta": {
            "result_format": 1,
            "name": args.out.stem,
            "detector": "hybrid",
            "model": model_result["meta"].get("model"),
            "detector_info": {
                "rules": rules_result["meta"]["detector"],
                "model_detector": model_result["meta"]["detector"],
                "model_info": model_result["meta"].get("detector_info"),
                "rules_file": args.rules.name,
                "model_file": args.model.name,
                "union": "rule hits always kept; overlapping model entities dropped",
            },
            "prompt_version": model_result["meta"].get("prompt_version"),
            "dataset": str(args.data),
            "dataset_sha256": sha,
            "combine_stats": stats,
            "environment": model_result["meta"].get("environment"),
            "updated": now_zurich(),
            "n_records": len(records),
            "new_inference": False,
        },
        "records": records,
        "aggregate": metrics.evaluate(docs, records),
        "aggregate_by_split": metrics.evaluate_by_split(docs, records),
    }
    write_json_atomic(args.out, result)
    micro = result["aggregate"]["entity"]["relaxed"]["micro"]
    print(f"saved {args.out} ({len(records)} docs; relaxed micro P={micro['precision']} "
          f"R={micro['recall']} F1={micro['f1']}; added={stats['model_entities_added']} "
          f"dropped={stats['model_entities_dropped_overlap']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
