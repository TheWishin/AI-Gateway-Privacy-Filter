"""Benchmark runner for the local-AI spike (throwaway validation code).

Runs one detector over the spike data set, stores raw per-document results
(predictions, errors, timings) plus the aggregate in results/<name>.json and
can be resumed: documents already present in the result file are skipped.

Examples:
  python run_benchmark.py --detector rules --out results/rules.json
  python run_benchmark.py --detector ollama-quotes --model qwen3:4b-instruct \
      --split holdout --limit 50 --timeout 300 --out results/quotes-4b-instruct.json

The result files contain values from the SYNTHETIC data set only. Nothing of
this may be reused for real text: production keeps no raw text and no hits.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import signal
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Callable
from zoneinfo import ZoneInfo

import detector_port as dp
import metrics
import rules

HERE = Path(__file__).resolve().parent
DEFAULT_DATA = HERE.parent / "data" / "spike-v1.jsonl"
DEFAULT_RESULTS = HERE.parent / "results"
RESULT_FORMAT = 1
DETECTORS = ("rules", "rules-norm", "ollama-offsets", "ollama-quotes", "gliner")
ZURICH = ZoneInfo("Europe/Zurich")


# --------------------------------------------------------------------------
# Data set
# --------------------------------------------------------------------------


class DatasetError(Exception):
    pass


def load_dataset(path: Path) -> tuple[dict[str, dict], str]:
    """Load and validate the JSONL data set. Returns (docs by id, sha256)."""
    raw = Path(path).read_bytes()
    docs: dict[str, dict] = {}
    for line_no, line in enumerate(raw.decode("utf-8").splitlines(), 1):
        if not line.strip():
            continue
        doc = json.loads(line)
        check_document(doc, line_no)
        if doc["id"] in docs:
            raise DatasetError(f"line {line_no}: duplicate id")
        docs[doc["id"]] = doc
    return docs, hashlib.sha256(raw).hexdigest()


def check_document(doc: dict, line_no: int = 0) -> None:
    """Minimal structural check of the binding data format (offset/slice equality)."""
    for key in ("id", "lang", "kind", "split", "text", "entities"):
        if key not in doc:
            raise DatasetError(f"line {line_no}: missing field {key}")
    text = doc["text"]
    for field_name in ("entities", "near_misses"):
        for ent in doc.get(field_name) or []:
            start, end = ent["start"], ent["end"]
            if not (0 <= start < end <= len(text)) or text[start:end] != ent["value"]:
                raise DatasetError(f"line {line_no}: {field_name} offset/value mismatch")


def select_documents(
    docs: dict[str, dict], split: str, ids: list[str] | None, limit: int | None
) -> list[dict]:
    if ids is not None:
        missing = [i for i in ids if i not in docs]
        if missing:
            raise DatasetError(f"{len(missing)} ids from the ids file are not in the data set")
        selected = [docs[i] for i in ids]
    else:
        selected = list(docs.values())
    if split != "all":
        selected = [d for d in selected if d.get("split") == split]
    if limit is not None:
        selected = selected[:limit]
    return selected


# --------------------------------------------------------------------------
# Detectors -> record fragments
# --------------------------------------------------------------------------


def _hit_dict(hit: rules.RuleHit) -> dict[str, Any]:
    return hit.to_dict()


def make_rules_detector(normalized: bool) -> tuple[Callable[[str], dict], dict]:
    def detect(text: str) -> dict[str, Any]:
        started = time.perf_counter()
        try:
            scan = rules.scan_normalized(text) if normalized else rules.scan(text)
        except rules.OffsetMappingError:
            return {
                "status": "error", "error": {"code": "OFFSET_MAPPING", "detail": "mapping failed"},
                "schema_valid": None, "risk_flags": None, "entities": [], "near_misses": [],
                "timing": {"wall_s": round(time.perf_counter() - started, 6)}, "extra": {},
            }
        return {
            "status": "complete", "error": None, "schema_valid": None, "risk_flags": None,
            "entities": [_hit_dict(h) for h in scan.entities],
            "near_misses": [_hit_dict(h) for h in scan.near_misses],
            "timing": {"wall_s": round(time.perf_counter() - started, 6)}, "extra": {},
        }

    return detect, {"normalized_view": normalized}


def make_ollama_detector(args: argparse.Namespace, variant: str) -> tuple[Callable, dict]:
    import ollama_classifier as oc

    if not args.model:
        raise SystemExit("--model is required for the ollama detectors")
    classifier = oc.OllamaClassifier(
        args.model, variant, base_url=args.base_url, timeout_s=args.timeout,
        seed=args.seed, num_ctx=args.num_ctx,
    )
    info = oc.get_model_info(args.base_url, args.model)
    info.update({
        "variant": variant, "prompt_version": oc.PROMPT_VERSION, "seed": args.seed,
        "num_ctx": args.num_ctx or "auto-bucket", "temperature": 0, "think": False,
        "truncate": False, "shift": False,
        "system_prompt_sha256": hashlib.sha256(oc.system_prompt(variant).encode()).hexdigest(),
    })

    def detect(text: str) -> dict[str, Any]:
        raw = classifier.classify_raw(text, dp.ClassificationContext())
        return {
            "status": raw.status, "error": raw.error, "schema_valid": raw.schema_valid,
            "risk_flags": raw.risk_flags if raw.schema_valid else [],
            "entities": [e.to_dict() for e in raw.entities],
            "raw_items": raw.raw_items,
            "timing": raw.stats.to_dict(), "extra": raw.extra,
        }

    return detect, info


def make_gliner_detector(args: argparse.Namespace) -> tuple[Callable, dict]:
    import gliner_baseline

    if not gliner_baseline.is_available():
        raise SystemExit("SKIPPED: gliner is not importable in this interpreter "
                         "(use /opt/spike-venv/bin/python)")
    labels = None
    if args.labels_file:
        labels = json.loads(args.labels_file.read_text(encoding="utf-8"))
        unknown = set(labels) - set(dp.ENTITY_TYPES)
        if unknown:
            raise SystemExit(f"labels file contains unknown entity types: {sorted(unknown)}")
    detector = gliner_baseline.GlinerDetector(threshold=args.threshold, labels_by_type=labels)
    return detector.detect, detector.info()


def make_detector(args: argparse.Namespace) -> tuple[Callable[[str], dict], dict]:
    if args.detector == "rules":
        return make_rules_detector(False)
    if args.detector == "rules-norm":
        return make_rules_detector(True)
    if args.detector == "ollama-offsets":
        return make_ollama_detector(args, "offsets")
    if args.detector == "ollama-quotes":
        return make_ollama_detector(args, "quotes")
    if args.detector == "gliner":
        return make_gliner_detector(args)
    raise SystemExit(f"unknown detector {args.detector}")


# --------------------------------------------------------------------------
# Result file handling
# --------------------------------------------------------------------------


def now_zurich() -> str:
    return datetime.now(ZURICH).isoformat(timespec="seconds")


def write_json_atomic(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=1)
        handle.write("\n")
    os.replace(tmp, path)


def identity(meta: dict) -> dict:
    """The fields that must match when a run is resumed."""
    out = {k: meta.get(k) for k in ("detector", "model", "dataset_sha256", "prompt_version",
                                   "seed", "threshold", "num_ctx")}
    info = meta.get("detector_info") or {}
    out["labels_by_type"] = info.get("labels_by_type")
    out["system_prompt_sha256"] = info.get("system_prompt_sha256")
    out["model_digest"] = info.get("digest")
    return out


def finalize(result: dict, docs: dict[str, dict]) -> None:
    result["meta"]["updated"] = now_zurich()
    result["meta"]["n_records"] = len(result["records"])
    result["aggregate"] = metrics.evaluate(docs, result["records"])
    result["aggregate_by_split"] = metrics.evaluate_by_split(docs, result["records"])


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--detector", required=True, choices=DETECTORS)
    parser.add_argument("--model", help="Ollama model tag (ollama-* detectors)")
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--split", default="all", choices=("all", "calibration", "holdout"))
    parser.add_argument("--limit", type=int, help="process at most N selected documents")
    parser.add_argument("--ids-file", type=Path, help="text file with one document id per line")
    parser.add_argument("--out", type=Path, help="result file (default results/<name>.json)")
    parser.add_argument("--timeout", type=float, default=300.0, help="seconds per document")
    parser.add_argument("--base-url", default="http://127.0.0.1:11434",
                        help="loopback address of the inference service")
    parser.add_argument("--seed", type=int, default=20261214)
    parser.add_argument("--num-ctx", type=int, help="fixed context size (default: bucket by length)")
    parser.add_argument("--threshold", type=float, default=0.5, help="GLiNER score threshold")
    parser.add_argument("--labels-file", type=Path,
                        help="GLiNER: JSON object {entity type: [label, ...]} (default: built-in)")
    parser.add_argument("--retry-errors", action="store_true",
                        help="recompute documents whose stored status is error/incomplete")
    parser.add_argument("--overwrite", action="store_true", help="discard an existing result file")
    parser.add_argument("--aggregate-only", action="store_true",
                        help="recompute the aggregate of an existing result file, no inference")
    parser.add_argument("--quiet", action="store_true")
    return parser.parse_args(argv)


def default_name(args: argparse.Namespace) -> str:
    name = args.detector
    if args.model:
        name += "-" + args.model.replace(":", "-").replace("/", "-")
    if args.detector == "gliner":
        name += f"-t{args.threshold:g}"
    return name


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    out_path = args.out or (DEFAULT_RESULTS / f"{default_name(args)}.json")
    try:
        docs, sha = load_dataset(args.data)
    except FileNotFoundError:
        print(f"data set not found: {args.data}", file=sys.stderr)
        return 2
    except (DatasetError, ValueError) as exc:
        print(f"data set invalid: {exc}", file=sys.stderr)
        return 2

    existing = None
    if out_path.exists() and not args.overwrite:
        existing = json.loads(out_path.read_text(encoding="utf-8"))

    if args.aggregate_only:
        if existing is None:
            print("no result file to aggregate", file=sys.stderr)
            return 2
        finalize(existing, docs)
        write_json_atomic(out_path, existing)
        print(f"aggregate recomputed: {out_path}")
        return 0

    ids = None
    if args.ids_file:
        ids = [line.strip() for line in args.ids_file.read_text(encoding="utf-8").splitlines()
               if line.strip() and not line.startswith("#")]
    selected = select_documents(docs, args.split, ids, args.limit)

    detect, detector_info = make_detector(args)
    is_ollama = args.detector.startswith("ollama")
    meta = {
        "result_format": RESULT_FORMAT,
        "name": out_path.stem,
        "detector": args.detector,
        "model": args.model if is_ollama else detector_info.get("model"),
        "detector_info": detector_info,
        "prompt_version": detector_info.get("prompt_version"),
        "seed": args.seed if is_ollama else None,
        "threshold": args.threshold if args.detector == "gliner" else None,
        "num_ctx": args.num_ctx if is_ollama else None,
        "timeout_s": args.timeout,
        "dataset": str(args.data),
        "dataset_sha256": sha,
        "dataset_docs": len(docs),
        "schema_version": dp.SCHEMA_VERSION,
        "environment": {
            "python": platform.python_version(), "cpu_count": os.cpu_count(),
            "machine": platform.machine(),
            "note": "CPU-only measurement container, not the target hardware",
        },
        "started": now_zurich(),
    }
    if existing is not None:
        if identity(existing.get("meta", {})) != identity(meta):
            print("existing result file belongs to a different configuration "
                  "(detector/model/data set/prompt/seed); use --overwrite or another --out",
                  file=sys.stderr)
            return 2
        result = existing
        result["meta"]["resumed"] = result["meta"].get("resumed", 0) + 1
        result["meta"]["timeout_s"] = args.timeout
    else:
        result = {"meta": meta, "records": {}, "aggregate": None}

    records: dict[str, dict] = result["records"]
    todo = []
    for doc in selected:
        stored = records.get(doc["id"])
        if stored is None:
            todo.append(doc)
        elif args.retry_errors and stored.get("status") in ("error", "incomplete"):
            todo.append(doc)
    if not args.quiet:
        print(f"{out_path.name}: {len(selected)} selected, {len(selected) - len(todo)} already "
              f"done, {len(todo)} to compute", flush=True)

    interrupted = False

    def on_signal(_signum: int, _frame: Any) -> None:
        nonlocal interrupted
        interrupted = True

    previous = {sig: signal.signal(sig, on_signal) for sig in (signal.SIGINT, signal.SIGTERM)}
    last_save = time.monotonic()
    started = time.monotonic()
    try:
        for n, doc in enumerate(todo, 1):
            if interrupted:
                break
            try:
                fragment = detect(doc["text"])
            except Exception as exc:  # noqa: BLE001 - a crash of the detector is a fail-closed result
                fragment = {
                    "status": "error",
                    "error": {"code": "DETECTOR_CRASH", "detail": type(exc).__name__},
                    "schema_valid": None, "risk_flags": None, "entities": [],
                    "timing": {}, "extra": {},
                }
            record = {
                "id": doc["id"], "lang": doc.get("lang"), "kind": doc.get("kind"),
                "split": doc.get("split"), "injection": bool(doc.get("injection")),
                "text_chars": len(doc["text"]),
            }
            record.update(fragment)
            records[doc["id"]] = record
            if not args.quiet and (is_ollama or n % 100 == 0 or n == len(todo)):
                wall = (record.get("timing") or {}).get("wall_s")
                code = (record.get("error") or {}).get("code", "")
                elapsed = time.monotonic() - started
                print(f"  [{n}/{len(todo)}] {doc['id']} {record['status']} {code} "
                      f"wall={wall}s entities={len(record.get('entities') or [])} "
                      f"elapsed={elapsed:.0f}s", flush=True)
            if time.monotonic() - last_save >= 5.0:
                result["meta"]["updated"] = now_zurich()
                write_json_atomic(out_path, result)
                last_save = time.monotonic()
    finally:
        for sig, handler in previous.items():
            signal.signal(sig, handler)
        finalize(result, docs)
        write_json_atomic(out_path, result)

    micro = result["aggregate"]["entity"]["relaxed"]["micro"]
    latency = result["aggregate"]["latency"]["wall_excl_model_load_s"]
    print(f"{'INTERRUPTED - ' if interrupted else ''}saved {out_path} "
          f"({len(records)} records; relaxed micro P={micro['precision']} R={micro['recall']} "
          f"F1={micro['f1']}; p50={latency['p50']}s p95={latency['p95']}s)")
    return 130 if interrupted else 0


if __name__ == "__main__":
    raise SystemExit(main())
