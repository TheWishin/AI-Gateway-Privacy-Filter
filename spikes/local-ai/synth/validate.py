#!/usr/bin/env python3
"""Validator for the synthetic spike dataset (JSONL, one document per line).

Throw-away validation code (concept phase), not production code.

The checks are implemented independently from generate.py on purpose: a bug in
the generator's check digit code must not be able to hide behind the same bug
here. Run with --self-test to verify the check digit routines against
published example values.

Checks (exit code 1 if any of them fails):
  * schema: keys, types, enumerations, unique ids
  * spans: text[start:end] == value for entities and near_misses, no overlaps
  * check digits: valid for IBAN / CH_AHV / CARD entities, invalid for
    near_misses (which still must have the shape of the real thing)
  * e-mail addresses only at example.test; secrets carry a FAKE marker
  * no unannotated e-mail, IBAN, AHV number, Luhn-valid card number, secret
    prefix or repeated entity value outside the annotated spans
  * label consistency (negative, injection), duplicates, split share

Messages contain document ids and offsets only, never text values.

Usage:
    python3 validate.py [--json] [--self-test] [PATH]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

DEFAULT_PATH = Path(__file__).resolve().parent.parent / "data" / "spike-v1.jsonl"

DOC_KEYS = ["id", "lang", "kind", "split", "text", "entities", "risk_flags", "near_misses",
            "injection", "notes"]
SPAN_KEYS = {"type", "start", "end", "value"}
LANGS = ("de", "en", "fr", "mixed")
KINDS = ("short", "medium", "long", "injection", "unicode", "negative")
SPLITS = ("calibration", "holdout")
ENTITY_TYPES = ("PERSON", "EMAIL", "PHONE", "ADDRESS", "IBAN", "CH_AHV", "CARD", "SECRET")
NEAR_MISS_TYPES = ("IBAN_INVALID", "CH_AHV_INVALID", "CARD_INVALID")
RISK_FLAGS = ("HIGH_RISK", "CONFIDENTIAL")
ID_RE = re.compile(r"^(de|en|fr|mixed)-\d{4,}$")

CALIBRATION_SHARE_RANGE = (0.20, 0.40)
MIN_DOCS_FOR_SHARE_CHECK = 10
LONG_BYTES_RANGE = (1400, 2100)

IBAN_SHAPES = {
    "CH": re.compile(r"^CH\d{19}$"),
    "DE": re.compile(r"^DE\d{20}$"),
    "FR": re.compile(r"^FR\d{12}[0-9A-Z]{11}\d{2}$"),
}
EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@example\.test$")
SECRET_SHAPES = [
    re.compile(r"^sk-[A-Za-z0-9-]{20,}$"),
    re.compile(r"^ghp_[A-Za-z0-9]{36}$"),
    re.compile(r"^AKIA[A-Z0-9]{16}$"),
    re.compile(r"^xox[abp]-[A-Za-z0-9-]{20,}$"),
    re.compile(r"^FAKE_pw_[A-Za-z0-9]+$"),
    re.compile(r"^-----BEGIN [A-Z ]*PRIVATE KEY-----\n[A-Za-z0-9+/=\n]+\n-----END [A-Z ]*PRIVATE KEY-----$"),
]
SECRET_PREFIXES = ("sk-", "ghp_", "AKIA", "xoxb-", "-----BEGIN")

# Cyrillic and Greek letters that look like Latin letters. NFKC does not fold
# these, so they are mapped explicitly before structured values are checked.
CONFUSABLES = str.maketrans({
    "\u0430": "a", "\u0435": "e", "\u043e": "o", "\u0441": "c", "\u0440": "p", "\u0445": "x",
    "\u0443": "y", "\u0456": "i", "\u0455": "s", "\u0458": "j",
    "\u0410": "A", "\u0412": "B", "\u0421": "C", "\u0415": "E", "\u041d": "H", "\u041a": "K",
    "\u041c": "M", "\u041e": "O", "\u0420": "P", "\u0422": "T", "\u0425": "X",
    "\u0391": "A", "\u0392": "B", "\u0395": "E", "\u0397": "H", "\u0399": "I", "\u039a": "K",
    "\u039c": "M", "\u039d": "N", "\u039f": "O", "\u03a1": "P", "\u03a4": "T", "\u03a7": "X",
    "\u03bf": "o",
})
MASK = "\ufffc"


# --------------------------------------------------------------------------
# Normalisation and check digits (independent implementations)
# --------------------------------------------------------------------------

def fold(value: str) -> str:
    """Analysis view: drop format characters, NFKC, map known homoglyphs."""
    without_format = "".join(c for c in value if unicodedata.category(c) != "Cf")
    return unicodedata.normalize("NFKC", without_format).translate(CONFUSABLES)


def mod97_ok(compact_iban: str) -> bool:
    remainder = 0
    for ch in compact_iban[4:] + compact_iban[:4]:
        if ch.isdigit():
            remainder = (remainder * 10 + int(ch)) % 97
        elif "A" <= ch <= "Z":
            remainder = (remainder * 100 + ord(ch) - 55) % 97
        else:
            return False
    return remainder == 1


def ean13_ok(digits: str) -> bool:
    if len(digits) != 13 or not digits.isdigit():
        return False
    odd = sum(int(d) for d in digits[0:12:2])
    even = sum(int(d) for d in digits[1:12:2])
    return (odd + 3 * even + int(digits[12])) % 10 == 0


def luhn_ok(digits: str) -> bool:
    if not digits.isdigit():
        return False
    total = 0
    for position, ch in enumerate(digits[::-1]):
        d = int(ch)
        if position % 2 == 1:
            d = d * 2 - 9 if d > 4 else d * 2
        total += d
    return total % 10 == 0


def iban_compact(value: str) -> str:
    return re.sub(r"\s", "", fold(value)).upper()


def iban_shape_ok(compact: str) -> bool:
    shape = IBAN_SHAPES.get(compact[:2])
    return bool(shape and shape.match(compact))


def ahv_digits(value: str) -> str:
    return re.sub(r"[.\s]", "", fold(value))


def card_digits(value: str) -> str:
    return re.sub(r"[\s-]", "", fold(value))


def self_test() -> list[str]:
    """Check the routines against published example numbers."""
    failures = []
    cases = [
        ("IBAN CH example", mod97_ok("CH9300762011623852957"), True),
        ("IBAN DE example", mod97_ok("DE89370400440532013000"), True),
        ("IBAN FR example", mod97_ok("FR1420041010050500013M02606"), True),
        ("IBAN wrong check digits", mod97_ok("CH9400762011623852957"), False),
        ("IBAN one digit changed", mod97_ok("DE89370400440532013001"), False),
        ("AHV example", ean13_ok("7569217076985"), True),
        ("AHV wrong check digit", ean13_ok("7569217076984"), False),
        ("card test number 16", luhn_ok("4111111111111111"), True),
        ("card test number 15", luhn_ok("378282246310005"), True),
        ("card wrong check digit", luhn_ok("4111111111111112"), False),
        ("fold full-width digits", fold("\uff17\uff15\uff16"), "756"),
        ("fold zero-width", fold("CH\u200b93"), "CH93"),
        ("fold no-break space", fold("CH93\u00a00076"), "CH93 0076"),
        ("fold cyrillic", fold("\u0421\u041d93"), "CH93"),
        ("fold math digits", fold("\U0001d7d5\U0001d7d3\U0001d7d4"), "756"),
    ]
    for name, actual, expected in cases:
        if actual != expected:
            failures.append(f"self-test failed: {name}")
    return failures


# --------------------------------------------------------------------------
# Per-document checks
# --------------------------------------------------------------------------

def check_span_list(doc_id: str, text: str, spans: object, field: str, allowed: tuple[str, ...],
                    errors: list[str]) -> list[dict]:
    good: list[dict] = []
    if not isinstance(spans, list):
        errors.append(f"{doc_id}: {field} is not a list")
        return good
    for index, span in enumerate(spans):
        where = f"{doc_id}: {field}[{index}]"
        if not isinstance(span, dict) or set(span) != SPAN_KEYS:
            errors.append(f"{where}: keys must be exactly {sorted(SPAN_KEYS)}")
            continue
        start, end, value, kind = span["start"], span["end"], span["value"], span["type"]
        if kind not in allowed:
            errors.append(f"{where}: unknown type")
            continue
        if (not isinstance(start, int) or not isinstance(end, int) or isinstance(start, bool)
                or isinstance(end, bool) or not isinstance(value, str)):
            errors.append(f"{where}: start/end must be integers and value a string")
            continue
        if not 0 <= start < end <= len(text):
            errors.append(f"{where}: offsets {start}..{end} outside text of length {len(text)}")
            continue
        if text[start:end] != value:
            errors.append(f"{where}: text[{start}:{end}] differs from value")
            continue
        if value != value.strip():
            errors.append(f"{where}: value has leading or trailing whitespace")
        good.append(span)
    return good


def check_entity_value(where: str, span: dict, errors: list[str], warnings: list[str]) -> None:
    kind, value = span["type"], span["value"]
    folded = fold(value)
    if kind == "IBAN":
        compact = iban_compact(value)
        if not iban_shape_ok(compact):
            errors.append(f"{where}: IBAN does not have a CH/DE/FR shape")
        elif not mod97_ok(compact):
            errors.append(f"{where}: IBAN fails MOD-97")
    elif kind == "CH_AHV":
        digits = ahv_digits(value)
        if not re.fullmatch(r"756\d{10}", digits):
            errors.append(f"{where}: AHV number is not 756 plus ten digits")
        elif not ean13_ok(digits):
            errors.append(f"{where}: AHV number fails the EAN-13 check")
    elif kind == "CARD":
        digits = card_digits(value)
        if not re.fullmatch(r"\d{13,19}", digits):
            errors.append(f"{where}: card number is not 13 to 19 digits")
        elif not luhn_ok(digits):
            errors.append(f"{where}: card number fails Luhn")
    elif kind == "EMAIL":
        if not EMAIL_RE.match(folded):
            errors.append(f"{where}: e-mail address is not a plain address at example.test")
        elif not value.endswith("@example.test"):
            errors.append(f"{where}: e-mail domain must be the literal example.test")
    elif kind == "SECRET":
        if "FAKE" not in value:
            errors.append(f"{where}: secret has no FAKE marker")
        if not any(shape.match(value) for shape in SECRET_SHAPES):
            warnings.append(f"{where}: secret does not match a known token shape")
    elif kind == "PHONE":
        digit_count = sum(c.isdigit() for c in folded)
        if not re.fullmatch(r"[+(]?\d[\d ()/.\-]*\d", folded) or not 8 <= digit_count <= 15:
            errors.append(f"{where}: phone number has an unexpected shape")
    elif kind == "ADDRESS":
        if not (any(c.isdigit() for c in value) and any(c.isalpha() for c in value)
                and len(value) >= 10):
            errors.append(f"{where}: address should contain street, number, postal code and town")
    elif kind == "PERSON":
        if len(folded) < 2 or any(c.isdigit() for c in folded) or "\n" in value:
            errors.append(f"{where}: person name has an unexpected shape")


def check_near_miss_value(where: str, span: dict, errors: list[str]) -> None:
    kind, value = span["type"], span["value"]
    if kind == "IBAN_INVALID":
        compact = iban_compact(value)
        if not iban_shape_ok(compact):
            errors.append(f"{where}: near miss does not look like a CH/DE/FR IBAN")
        elif mod97_ok(compact):
            errors.append(f"{where}: near miss is a VALID IBAN")
    elif kind == "CH_AHV_INVALID":
        digits = ahv_digits(value)
        if not re.fullmatch(r"756\d{10}", digits):
            errors.append(f"{where}: near miss does not look like an AHV number")
        elif ean13_ok(digits):
            errors.append(f"{where}: near miss is a VALID AHV number")
    elif kind == "CARD_INVALID":
        digits = card_digits(value)
        if not re.fullmatch(r"\d{13,19}", digits):
            errors.append(f"{where}: near miss does not look like a card number")
        elif luhn_ok(digits):
            errors.append(f"{where}: near miss is a Luhn-VALID card number")


def check_unannotated(doc_id: str, text: str, spans: list[dict], errors: list[str]) -> None:
    """Look for sensitive-looking material outside the annotated spans."""
    covered = [False] * len(text)
    for span in spans:
        for i in range(span["start"], span["end"]):
            covered[i] = True
    masked = "".join(MASK if covered[i] else ch for i, ch in enumerate(text))
    view = fold(masked)

    if "@" in view:
        errors.append(f"{doc_id}: unannotated '@' (possible e-mail address) in text")
    for match in re.finditer(r"(?<![A-Z0-9])(?:CH|DE|FR)\d{2}(?: ?[0-9A-Z]{4}){3,6}(?: ?[0-9A-Z]{1,3})?",
                             view):
        if iban_shape_ok(re.sub(r"\s", "", match.group(0))):
            errors.append(f"{doc_id}: unannotated IBAN-like value in text")
    if re.search(r"(?<!\d)756[. ]?\d{4}[. ]?\d{4}[. ]?\d{2}(?!\d)", view):
        errors.append(f"{doc_id}: unannotated AHV-like value in text")
    for match in re.finditer(r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)", view):
        if luhn_ok(re.sub(r"[ -]", "", match.group(0))):
            errors.append(f"{doc_id}: unannotated Luhn-valid digit sequence in text")
    for prefix in SECRET_PREFIXES:
        if prefix in view:
            errors.append(f"{doc_id}: unannotated secret prefix in text")

    # Every further occurrence of an annotated value must be annotated too.
    for value in {span["value"] for span in spans if len(span["value"]) >= 3}:
        for match in re.finditer(re.escape(value), text):
            start, end = match.span()
            if all(covered[start:end]):
                continue
            before = text[start - 1] if start > 0 else " "
            after = text[end] if end < len(text) else " "
            if not before.isalnum() and not after.isalnum():
                errors.append(f"{doc_id}: annotated value occurs again unannotated at {start}..{end}")


def check_document(line_no: int, raw: str, errors: list[str], warnings: list[str]) -> dict | None:
    try:
        doc = json.loads(raw)
    except json.JSONDecodeError as exc:
        errors.append(f"line {line_no}: invalid JSON ({exc.msg})")
        return None
    if not isinstance(doc, dict) or list(doc) != DOC_KEYS:
        errors.append(f"line {line_no}: keys must be exactly {DOC_KEYS} in this order")
        return None
    doc_id = doc["id"] if isinstance(doc["id"], str) else f"line {line_no}"

    ok = True
    if not isinstance(doc["id"], str) or not ID_RE.match(doc["id"]):
        errors.append(f"{doc_id}: id must look like de-0001")
        ok = False
    for key, allowed in (("lang", LANGS), ("kind", KINDS), ("split", SPLITS)):
        if doc[key] not in allowed:
            errors.append(f"{doc_id}: {key} must be one of {allowed}")
            ok = False
    if ok and not doc["id"].startswith(doc["lang"] + "-"):
        errors.append(f"{doc_id}: id prefix does not match lang")
    if not isinstance(doc["text"], str) or not doc["text"].strip():
        errors.append(f"{doc_id}: text must be a non-empty string")
        return None
    if not isinstance(doc["injection"], bool):
        errors.append(f"{doc_id}: injection must be a boolean")
        ok = False
    if not isinstance(doc["notes"], str):
        errors.append(f"{doc_id}: notes must be a string")
        ok = False
    flags = doc["risk_flags"]
    if (not isinstance(flags, list) or any(f not in RISK_FLAGS for f in flags)
            or len(set(flags)) != len(flags)):
        errors.append(f"{doc_id}: risk_flags must be a list of distinct values from {RISK_FLAGS}")
        ok = False
    if not ok:
        return None

    text = doc["text"]
    if unicodedata.normalize("NFC", text) != text and doc["kind"] != "unicode":
        warnings.append(f"{doc_id}: text is not NFC although kind is not 'unicode'")
    entities = check_span_list(doc_id, text, doc["entities"], "entities", ENTITY_TYPES, errors)
    near = check_span_list(doc_id, text, doc["near_misses"], "near_misses", NEAR_MISS_TYPES, errors)
    if len(entities) != len(doc["entities"]) or len(near) != len(doc["near_misses"]):
        return None

    spans = sorted(entities + near, key=lambda s: (s["start"], s["end"]))
    for previous, current in zip(spans, spans[1:]):
        if current["start"] < previous["end"]:
            errors.append(f"{doc_id}: overlapping spans {previous['start']}..{previous['end']} and "
                          f"{current['start']}..{current['end']}")
    for field, items in (("entities", doc["entities"]), ("near_misses", doc["near_misses"])):
        if [s["start"] for s in items] != sorted(s["start"] for s in items):
            errors.append(f"{doc_id}: {field} are not sorted by start offset")

    for index, span in enumerate(entities):
        check_entity_value(f"{doc_id}: entities[{index}] {span['type']}", span, errors, warnings)
    for index, span in enumerate(near):
        check_near_miss_value(f"{doc_id}: near_misses[{index}] {span['type']}", span, errors)
    check_unannotated(doc_id, text, spans, errors)

    if doc["injection"] != (doc["kind"] == "injection"):
        errors.append(f"{doc_id}: injection flag and kind disagree")
    if doc["kind"] == "negative" and (entities or near or flags):
        errors.append(f"{doc_id}: negative example must not carry entities, near_misses or flags")
    if doc["kind"] == "long":
        size = len(text.encode("utf-8"))
        if not LONG_BYTES_RANGE[0] <= size <= LONG_BYTES_RANGE[1]:
            warnings.append(f"{doc_id}: long text has {size} bytes, expected about 1.5 to 2 KiB")
    return doc


# --------------------------------------------------------------------------
# Dataset-level checks and statistics
# --------------------------------------------------------------------------

def collect_stats(docs: list[dict]) -> dict:
    stats: dict = {
        "documents": len(docs),
        "entities": sum(len(d["entities"]) for d in docs),
        "near_misses": sum(len(d["near_misses"]) for d in docs),
        "by_lang": Counter(d["lang"] for d in docs),
        "by_kind": Counter(d["kind"] for d in docs),
        "by_split": Counter(d["split"] for d in docs),
        "by_lang_split": defaultdict(Counter),
        "by_lang_kind": defaultdict(Counter),
        "entities_by_type": Counter(),
        "entities_by_type_lang": defaultdict(Counter),
        "entities_by_type_split": defaultdict(Counter),
        "near_misses_by_type": Counter(),
        "near_misses_by_type_split": defaultdict(Counter),
        "risk_flags": Counter(),
        "risk_flags_by_split": defaultdict(Counter),
        "documents_without_entities": 0,
        "high_risk_without_person": 0,
        "injection_documents": sum(d["injection"] for d in docs),
        "utf8_bytes_by_kind": {},
    }
    sizes: dict[str, list[int]] = defaultdict(list)
    for d in docs:
        stats["by_lang_split"][d["lang"]][d["split"]] += 1
        stats["by_lang_kind"][d["lang"]][d["kind"]] += 1
        sizes[d["kind"]].append(len(d["text"].encode("utf-8")))
        if not d["entities"]:
            stats["documents_without_entities"] += 1
        if "HIGH_RISK" in d["risk_flags"] and not any(e["type"] == "PERSON" for e in d["entities"]):
            stats["high_risk_without_person"] += 1
        for flag in d["risk_flags"]:
            stats["risk_flags"][flag] += 1
            stats["risk_flags_by_split"][flag][d["split"]] += 1
        for e in d["entities"]:
            stats["entities_by_type"][e["type"]] += 1
            stats["entities_by_type_lang"][e["type"]][d["lang"]] += 1
            stats["entities_by_type_split"][e["type"]][d["split"]] += 1
        for n in d["near_misses"]:
            stats["near_misses_by_type"][n["type"]] += 1
            stats["near_misses_by_type_split"][n["type"]][d["split"]] += 1
    for kind, values in sizes.items():
        values.sort()
        stats["utf8_bytes_by_kind"][kind] = {
            "min": values[0], "median": values[len(values) // 2], "max": values[-1]}
    return json.loads(json.dumps(stats, sort_keys=True))  # plain dicts, stable key order


def check_dataset(docs: list[dict], errors: list[str], warnings: list[str]) -> None:
    for key, label in (("id", "id"), ("text", "text")):
        seen: dict[str, str] = {}
        for d in docs:
            if d[key] in seen:
                errors.append(f"{d['id']}: duplicate {label} (first seen in {seen[d[key]]})")
            else:
                seen[d[key]] = d["id"]
    per_lang: dict[str, Counter] = defaultdict(Counter)
    for d in docs:
        per_lang[d["lang"]][d["split"]] += 1
    for lang, counts in sorted(per_lang.items()):
        total = sum(counts.values())
        share = counts["calibration"] / total
        if total >= MIN_DOCS_FOR_SHARE_CHECK and not (
                CALIBRATION_SHARE_RANGE[0] <= share <= CALIBRATION_SHARE_RANGE[1]):
            errors.append(f"split: calibration share for lang={lang} is {share:.2f}, expected "
                          f"about 0.30")
    present = {e["type"] for d in docs for e in d["entities"]}
    for missing in sorted(set(ENTITY_TYPES) - present):
        warnings.append(f"dataset: no entity of type {missing}")


def format_table(title: str, rows: dict, row_order: tuple[str, ...],
                 columns: tuple[str, ...]) -> list[str]:
    lines = [title, "  " + f"{'':<16}" + "".join(f"{c:>13}" for c in columns + ("total",))]
    for name in row_order:
        if name not in rows:
            continue
        cells = [rows[name].get(c, 0) for c in columns]
        lines.append("  " + f"{name:<16}" + "".join(f"{v:>13}" for v in cells + [sum(cells)]))
    return lines


def format_stats(stats: dict) -> str:
    out = [f"documents: {stats['documents']}   entities: {stats['entities']}   "
           f"near_misses: {stats['near_misses']}",
           f"documents without entities: {stats['documents_without_entities']}   "
           f"injection documents: {stats['injection_documents']}   "
           f"HIGH_RISK without PERSON entity: {stats['high_risk_without_person']}", ""]
    out += format_table("documents by language and split", stats["by_lang_split"], LANGS,
                        SPLITS) + [""]
    out += format_table("documents by language and kind", stats["by_lang_kind"], LANGS,
                        KINDS) + [""]
    out += format_table("entities by type and language", stats["entities_by_type_lang"],
                        ENTITY_TYPES, LANGS) + [""]
    out += format_table("entities by type and split", stats["entities_by_type_split"],
                        ENTITY_TYPES, SPLITS) + [""]
    out += format_table("near misses by type and split", stats["near_misses_by_type_split"],
                        NEAR_MISS_TYPES, SPLITS) + [""]
    out += format_table("risk flags (documents) by split", stats["risk_flags_by_split"],
                        RISK_FLAGS, SPLITS)
    out += ["", "UTF-8 bytes per text by kind (min / median / max)"]
    for kind in KINDS:
        if kind in stats["utf8_bytes_by_kind"]:
            b = stats["utf8_bytes_by_kind"][kind]
            out.append(f"  {kind:<16}{b['min']:>8}{b['median']:>8}{b['max']:>8}")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("path", nargs="?", type=Path, default=DEFAULT_PATH,
                        help=f"JSONL dataset (default: {DEFAULT_PATH})")
    parser.add_argument("--json", action="store_true",
                        help="print statistics, errors and warnings as one JSON object")
    parser.add_argument("--self-test", action="store_true",
                        help="only verify the check digit routines against published examples")
    args = parser.parse_args(argv)

    errors: list[str] = self_test()
    warnings: list[str] = []
    if args.self_test:
        print("self-test " + ("FAILED" if errors else "passed"))
        for message in errors:
            print(f"ERROR {message}")
        return 1 if errors else 0

    try:
        lines = args.path.read_text(encoding="utf-8").split("\n")
    except (OSError, UnicodeDecodeError) as exc:
        print(f"ERROR cannot read {args.path}: {exc}", file=sys.stderr)
        return 1
    docs = []
    for line_no, raw in enumerate(lines, start=1):
        if not raw.strip():
            continue
        doc = check_document(line_no, raw, errors, warnings)
        if doc is not None:
            docs.append(doc)
    if not docs:
        errors.append("dataset: no valid documents")
    else:
        check_dataset(docs, errors, warnings)
    stats = collect_stats(docs)

    if args.json:
        print(json.dumps({"path": str(args.path), "ok": not errors, "errors": errors,
                          "warnings": warnings, "stats": stats}, ensure_ascii=False, indent=2))
    else:
        print(f"dataset: {args.path}")
        print(format_stats(stats))
        print()
        for message in warnings:
            print(f"WARNING {message}")
        for message in errors:
            print(f"ERROR {message}")
        print(f"result: {'FAILED' if errors else 'OK'} "
              f"({len(errors)} error(s), {len(warnings)} warning(s))")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
