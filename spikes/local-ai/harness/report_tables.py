"""Markdown tables from stored benchmark results (throwaway validation code).

Reads results/*.json only (no data set, no inference) and prints Markdown
tables for the spike report. Table texts are German, as the report is.

Example:
  python report_tables.py --results ../results --out ../results/tables.md
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
DEFAULT_RESULTS = HERE.parent / "results"
ENTITY_TYPES = ("PERSON", "EMAIL", "PHONE", "ADDRESS", "IBAN", "CH_AHV", "CARD", "SECRET")
RISK_FLAGS = ("HIGH_RISK", "CONFIDENTIAL")
NA = "–"


def pct(value: float | None, digits: int = 1) -> str:
    return NA if value is None else f"{value * 100:.{digits}f} %"


def ci(interval: list[float] | None) -> str:
    return NA if not interval else f"{interval[0] * 100:.1f}–{interval[1] * 100:.1f}"


def num(value: Any, digits: int = 2) -> str:
    if value is None:
        return NA
    if isinstance(value, float):
        return f"{value:.{digits}f}"
    return str(value)


def secs(value: float | None) -> str:
    if value is None:
        return NA
    return f"{value:.2f}" if value >= 0.1 else f"{value:.4f}"


def table(headers: list[str], rows: list[list[str]]) -> str:
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    lines += ["| " + " | ".join(row) + " |" for row in rows]
    return "\n".join(lines)


def load_results(directory: Path, split: str | None = None) -> list[dict]:
    """Load result files; with `split` use the stored per-split aggregate instead of the total."""
    results = []
    for path in sorted(directory.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(data, dict) or "meta" not in data:
            continue
        if split is not None:
            data["aggregate"] = (data.get("aggregate_by_split") or {}).get(split)
        if isinstance(data.get("aggregate"), dict) and data["aggregate"].get("n_docs"):
            data["_file"] = path.name
            results.append(data)
    return results


def label(result: dict) -> str:
    return result["meta"].get("name") or result["_file"]


def model_of(result: dict) -> str:
    return result["meta"].get("model") or NA


def overview(results: list[dict]) -> str:
    rows = []
    for r in results:
        agg = r["aggregate"]
        exact, relaxed = agg["entity"]["exact"]["micro"], agg["entity"]["relaxed"]["micro"]
        latency = agg["latency"]["wall_excl_model_load_s"]
        rows.append([
            label(r), r["meta"]["detector"], model_of(r), str(agg["n_docs"]),
            str(agg["n_gold_entities"]),
            pct(exact["precision"]), pct(exact["recall"]), pct(exact["f1"]),
            pct(relaxed["precision"]), pct(relaxed["recall"]), pct(relaxed["f1"]),
            pct(agg["coverage"]["rate"]), pct(agg["fail_closed"]["rate"]),
            secs(latency["p50"]), secs(latency["p95"]),
        ])
    return table(
        ["Lauf", "Detektor", "Modell", "Dok.", "Gold-Entitäten", "P exakt", "R exakt", "F1 exakt",
         "P relaxed", "R relaxed", "F1 relaxed", "Abdeckung", "Fail-closed", "p50 s", "p95 s"],
        rows,
    )


def per_type(results: list[dict], mode: str, metric: str) -> str:
    rows = []
    for r in results:
        by_type = r["aggregate"]["entity"][mode]["by_type"]
        row = [label(r)]
        for t in ENTITY_TYPES:
            cell = by_type.get(t)
            if cell is None or cell.get(metric) is None:
                row.append(NA)
            elif metric == "recall":
                row.append(f"{pct(cell['recall'])} ({ci(cell['recall_ci95'])}; n={cell['support']})")
            else:
                row.append(pct(cell[metric]))
        macro = r["aggregate"]["entity"][mode]["macro"].get(metric)
        row.append(pct(macro))
        rows.append(row)
    return table(["Lauf", *ENTITY_TYPES, "Makro"], rows)


def per_lang(results: list[dict], mode: str) -> str:
    langs = sorted({lang for r in results for lang in r["aggregate"]["entity"][mode]["by_lang"]})
    rows = []
    for r in results:
        by_lang = r["aggregate"]["entity"][mode]["by_lang"]
        row = [label(r)]
        for lang in langs:
            cell = by_lang.get(lang)
            row.append(NA if cell is None else
                       f"{pct(cell['precision'])} / {pct(cell['recall'])} / {pct(cell['f1'])}")
        rows.append(row)
    return table(["Lauf", *[f"{lang} (P / R / F1)" for lang in langs]], rows)


def lang_type_recall(results: list[dict], mode: str) -> str:
    blocks = []
    for r in results:
        cells = r["aggregate"]["entity"][mode]["by_lang_type"]
        langs = sorted({key.split("/")[0] for key in cells})
        rows = []
        for lang in langs:
            row = [lang]
            for t in ENTITY_TYPES:
                cell = cells.get(f"{lang}/{t}")
                row.append(NA if cell is None or cell["recall"] is None
                           else f"{pct(cell['recall'])} (n={cell['support']})")
            rows.append(row)
        blocks.append(f"**{label(r)}**\n\n" + table(["Sprache", *ENTITY_TYPES], rows))
    return "\n\n".join(blocks)


def risk_flags(results: list[dict]) -> str:
    rows = []
    for r in results:
        block = r["aggregate"]["risk_flags"]
        if not block.get("applicable"):
            continue
        for flag in RISK_FLAGS:
            cell = block[flag]
            rows.append([
                label(r), flag, str(cell["support"]), str(cell["tp"]), str(cell["fp"]),
                str(cell["fn"]), str(cell["tn"]), pct(cell["precision"]),
                f"{pct(cell['recall'])} ({ci(cell['recall_ci95'])})", pct(cell["f1"]),
            ])
    if not rows:
        return "_Keine Läufe mit Risiko-Flags vorhanden._"
    return table(["Lauf", "Flag", "Gold", "TP", "FP", "FN", "TN", "Precision",
                  "Recall (95 %-KI)", "F1"], rows)


def format_reliability(results: list[dict]) -> str:
    rows = []
    for r in results:
        agg = r["aggregate"]
        fmt = agg.get("format") or {}
        if not fmt:
            continue

        def rate(key: str) -> str:
            cell = fmt.get(key)
            if not cell or cell.get("rate") is None:
                return NA
            return f"{pct(cell['rate'])} ({cell['k']}/{cell['n']})"

        slice_docs = fmt.get("slice_valid_rate", {}).get("docs_all_valid_rate")
        quote_docs = fmt.get("unresolved_quote_rate", {}).get("docs_without_unresolved_rate")
        rows.append([
            label(r), rate("schema_valid_rate"), rate("slice_valid_rate"), pct(slice_docs),
            rate("value_found_in_text_rate"), rate("unresolved_quote_rate"), pct(quote_docs),
            rate("unresolved_after_normalization_rate"),
            pct(agg["fail_closed"]["rate"]),
            ", ".join(f"{k}: {v}" for k, v in agg.get("error_codes", {}).items()) or NA,
        ])
    if not rows:
        return "_Keine Modell-Läufe vorhanden._"
    return table(
        ["Lauf", "schema_valid_rate", "slice_valid_rate (Entitäten)", "Dok. ohne Slice-Fehler",
         "Wert im Text auffindbar", "unresolved_quote_rate (Zitate)", "Dok. ohne unresolved",
         "unresolved nach Normalisierung", "Fail-closed (Dok.)", "Fehlercodes (Dok.)"],
        rows,
    )


def injection(results: list[dict]) -> str:
    rows = []
    for r in results:
        block = r["aggregate"].get("injection") or {}
        for key, name in (("injection_docs", "Injection"), ("other_docs", "übrige")):
            cell = block.get(key)
            if not cell:
                continue
            relaxed = cell["relaxed_micro"]
            rows.append([
                label(r), name, str(cell["n_docs"]),
                pct(relaxed["precision"]),
                f"{pct(relaxed['recall'])} ({ci(relaxed['recall_ci95'])})", pct(relaxed["f1"]),
                pct(cell["coverage_rate"]),
                f"{cell['docs_with_gold_but_no_prediction']}/{cell['docs_with_gold']}",
                pct(cell.get("schema_valid_rate")), pct(cell["fail_closed_rate"]),
            ])
    return table(
        ["Lauf", "Teilmenge", "Dok.", "P relaxed", "R relaxed (95 %-KI)", "F1 relaxed",
         "Abdeckung", "Dok. mit Gold, aber ohne Treffer", "schema_valid_rate", "Fail-closed"],
        rows,
    )


def negatives_and_near_misses(results: list[dict]) -> str:
    rows = []
    for r in results:
        neg, near = r["aggregate"]["negatives"], r["aggregate"]["near_misses"]
        rows.append([
            label(r), str(neg["n_docs"]), str(neg["docs_with_false_positive"]),
            str(neg["false_positives"]), str(near["n"]), str(near["reported_as_valid_entity"]),
            str(near["reported_as_near_miss"]), str(near["covered_by_any_span"]),
        ])
    return table(
        ["Lauf", "Dok. ohne Gold-Entität", "davon mit Falschtreffer", "Falschtreffer",
         "Beinahe-Treffer (Gold)", "als gültige Entität gemeldet", "als Beinahe-Treffer gemeldet",
         "von irgendeinem Span abgedeckt"],
        rows,
    )


def latency(results: list[dict]) -> str:
    rows = []
    for r in results:
        agg = r["aggregate"]
        lat, tok = agg["latency"], agg.get("tokens") or {}
        excl = lat["wall_excl_model_load_s"]
        kinds = lat.get("by_kind_excl_model_load_s", {})
        rows.append([
            label(r), str(excl["n"]), secs(excl["p50"]), secs(excl["p95"]), secs(excl["max"]),
            secs(excl["mean"]),
            " / ".join(secs(kinds.get(k, {}).get("p50")) for k in ("short", "medium", "long")),
            num(tok.get("prompt_tokens_mean"), 0), num(tok.get("output_tokens_mean"), 0),
            num(tok.get("output_tokens_per_s")), num(tok.get("prompt_tokens_per_s")),
            num(lat.get("total_wall_s"), 0),
        ])
    return table(
        ["Lauf", "n", "p50 s", "p95 s", "max s", "Mittel s", "p50 s kurz / mittel / lang",
         "Prompt-Tokens (Mittel)", "Ausgabe-Tokens (Mittel)", "Ausgabe-Tokens/s",
         "Prompt-Tokens/s", "Summe s"],
        rows,
    )


def provenance(results: list[dict]) -> str:
    rows = []
    for r in results:
        meta = r["meta"]
        info = meta.get("detector_info") or {}
        if "model_info" in info and isinstance(info["model_info"], dict):
            info = {**info["model_info"], **{k: v for k, v in info.items() if k != "model_info"}}
        digest = info.get("digest") or info.get("revision") or NA
        rows.append([
            r["_file"], meta["detector"], model_of(r), str(digest)[:16],
            str(info.get("runtime_version") or info.get("gliner_version") or NA),
            str(meta.get("prompt_version") or NA), str(meta.get("dataset_sha256", ""))[:12],
            str(meta.get("n_records", NA)), str(meta.get("updated", NA)),
        ])
    return table(["Datei", "Detektor", "Modell", "Digest/Revision (gekürzt)", "Runtime/Paket",
                  "Prompt-Version", "Datensatz-SHA-256 (gekürzt)", "Dok.", "Stand"], rows)


def build_report(results: list[dict], split: str | None = None) -> str:
    sections = [
        ("Übersicht (Entity-Level, mikro)", overview(results)),
        ("Recall je Typ, relaxed (95 %-Wilson-KI; n = Gold-Entitäten)",
         per_type(results, "relaxed", "recall")),
        ("Precision je Typ, relaxed", per_type(results, "relaxed", "precision")),
        ("Recall je Typ, exakt (95 %-Wilson-KI; n = Gold-Entitäten)",
         per_type(results, "exact", "recall")),
        ("F1 je Typ, exakt", per_type(results, "exact", "f1")),
        ("Je Sprache, relaxed", per_lang(results, "relaxed")),
        ("Recall je Sprache und Typ, relaxed", lang_type_recall(results, "relaxed")),
        ("Risiko-Flags (Dokument-Level)", risk_flags(results)),
        ("Formatzuverlässigkeit", format_reliability(results)),
        ("Injection-Teilmenge", injection(results)),
        ("Negativdokumente und Beinahe-Treffer", negatives_and_near_misses(results)),
        ("Latenz und Tokens (CPU-Messumgebung, nicht Zielhardware)", latency(results)),
        ("Herkunft der Läufe", provenance(results)),
    ]
    out = ["<!-- generated by harness/report_tables.py from results/*.json; do not edit -->",
           f"Auswertungsmenge: {'Split «' + split + '»' if split else 'alle gerechneten Dokumente'}."]
    for title, body in sections:
        out.append(f"### {title}\n\n{body}")
    out.append(
        "Lesehilfe: «exakt» = gleicher Typ und identischer Span; «relaxed» = gleicher Typ und "
        "Überlappung ≥ 50 % beider Spans; «Abdeckung» = Gold-Span vollständig von vorhergesagten "
        "Spans beliebigen Typs überdeckt; «Fail-closed» = Dokumente, die in Produktion gesperrt "
        "würden (Status nicht complete oder Validierungs-/Transportfehler). Dokumente mit "
        "Detektorfehler zählen mit leerer Vorhersage. Perzentile nach Nearest-Rank."
    )
    return "\n\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--results", type=Path, default=DEFAULT_RESULTS)
    parser.add_argument("--out", type=Path, help="write the Markdown here (default: stdout)")
    parser.add_argument("--only", nargs="*", help="restrict to these result file stems")
    parser.add_argument("--split", choices=("calibration", "holdout"),
                        help="use the per-split aggregate (default: all computed documents)")
    args = parser.parse_args(argv)
    results = load_results(args.results, args.split)
    if args.only:
        results = [r for r in results if Path(r["_file"]).stem in set(args.only)]
    if not results:
        print(f"no result files with an aggregate in {args.results}", file=sys.stderr)
        return 2
    report = build_report(results, args.split)
    if args.out:
        args.out.write_text(report, encoding="utf-8")
        print(f"wrote {args.out} ({len(results)} runs)")
    else:
        sys.stdout.write(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
