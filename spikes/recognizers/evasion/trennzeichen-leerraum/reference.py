#!/usr/bin/env python3
"""Reference checker for the separator/whitespace collapsing rule (spike, not product code).

Design document: docs/design/recognizers/evasion/trennzeichen-leerraum.md (rules R1-R12)
Vectors:         tests/fixtures/recognizers/evasion/trennzeichen-leerraum.jsonl

Standard library only. Builds "chains" of ASCII alphanumeric tokens joined by short
separator runs, evaluates token-aligned windows for CH_AHV, IBAN, CARD and PHONE and
maps every hit back to half-open code point offsets in the original text.
Exit code 0 when every expectation and every self-check passes, 1 otherwise.

Usage:
    python3 reference.py [path/to/trennzeichen-leerraum.jsonl]
"""

from __future__ import annotations

import json
import sys
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

# --- Rule parameters (R2, R5) ----------------------------------------------------------

MAX_SEP_RUN = 3        # max separator code points between two significant characters
MAX_SPAN = 72          # max original span of a candidate (first to last code point)
MAX_SIG = 34           # max significant characters of a candidate (longest IBAN)

SEPARATORS: dict[int, str] = {
    # whitespace
    0x0009: "CHARACTER TABULATION",
    0x0020: "SPACE",
    0x00A0: "NO-BREAK SPACE",
    0x1680: "OGHAM SPACE MARK",
    **{cp: unicodedata.name(chr(cp)) for cp in range(0x2000, 0x200B)},  # EN QUAD .. HAIR SPACE
    0x202F: "NARROW NO-BREAK SPACE",
    0x205F: "MEDIUM MATHEMATICAL SPACE",
    0x3000: "IDEOGRAPHIC SPACE",
    # dots
    0x002E: "FULL STOP",
    0x00B7: "MIDDLE DOT",
    0x2024: "ONE DOT LEADER",
    0xFF0E: "FULLWIDTH FULL STOP",
    0x0387: "GREEK ANO TELEIA",            # NFKC -> U+00B7
    0xFE52: "SMALL FULL STOP",             # NFKC -> U+002E
    # hyphens and dashes
    0x002D: "HYPHEN-MINUS",
    0x2010: "HYPHEN",
    0x2011: "NON-BREAKING HYPHEN",
    0x2012: "FIGURE DASH",
    0x2013: "EN DASH",
    0x2014: "EM DASH",
    0x2015: "HORIZONTAL BAR",
    0x2212: "MINUS SIGN",
    0xFE63: "SMALL HYPHEN-MINUS",
    0xFF0D: "FULLWIDTH HYPHEN-MINUS",
    0x207B: "SUPERSCRIPT MINUS",           # NFKC -> U+2212
    0x208B: "SUBSCRIPT MINUS",             # NFKC -> U+2212
    0xFE31: "PRESENTATION FORM FOR VERTICAL EM DASH",  # NFKC -> U+2014
    0xFE32: "PRESENTATION FORM FOR VERTICAL EN DASH",  # NFKC -> U+2013
    0xFE58: "SMALL EM DASH",               # NFKC -> U+2014
    # slashes
    0x002F: "SOLIDUS",
    0x2044: "FRACTION SLASH",
    0x2215: "DIVISION SLASH",
    0xFF0F: "FULLWIDTH SOLIDUS",
    # underscores
    0x005F: "LOW LINE",
    0xFF3F: "FULLWIDTH LOW LINE",
    0xFE33: "PRESENTATION FORM FOR VERTICAL LOW LINE",       # NFKC -> U+005F
    0xFE34: "PRESENTATION FORM FOR VERTICAL WAVY LOW LINE",  # NFKC -> U+005F
    0xFE4D: "DASHED LOW LINE",             # NFKC -> U+005F
    0xFE4E: "CENTRELINE LOW LINE",         # NFKC -> U+005F
    0xFE4F: "WAVY LOW LINE",               # NFKC -> U+005F
    # digit grouping (Swiss style 1'234)
    0x0027: "APOSTROPHE",
    0x2019: "RIGHT SINGLE QUOTATION MARK",
    0xFF07: "FULLWIDTH APOSTROPHE",        # NFKC -> U+0027
}
SEP_CHARS = frozenset(chr(cp) for cp in SEPARATORS)

# Code points outside S whose NFKC form consists of several separators (dot leaders,
# ellipses). They stay boundaries in the original view; documented limit (V22).
NFKC_MULTI_OUTSIDE = frozenset({0x2025, 0x2026, 0xFE19, 0xFE30})

# Action strength used for overlap resolution (BLOCK > REDACT > PSEUDONYMIZE), R10.
STRENGTH = {"CH_AHV": 3, "IBAN": 2, "CARD": 2, "PHONE": 1}
INVALID_TYPES = {"CH_AHV_INVALID", "IBAN_INVALID"}
IBAN_LENGTHS = {"CH": 21, "LI": 21, "DE": 22, "AT": 20, "FR": 27, "IT": 27, "GB": 22}
CARD_PREFIXES = ("4", "51", "52", "53", "54", "55", "22", "23", "24", "25", "26", "27",
                 "34", "37", "6011", "65", "35", "30", "36", "38")


def is_sig(ch: str) -> bool:
    return ch.isascii() and ch.isalnum()


# --- Check digit algorithms ------------------------------------------------------------

def ean13_ok(d: str) -> bool:
    s = sum(int(c) * (1 if i % 2 == 0 else 3) for i, c in enumerate(d[:12]))
    return (10 - s % 10) % 10 == int(d[12])


def mod97_ok(iban: str) -> bool:
    r = iban[4:] + iban[:4]
    return int("".join(str(int(c, 36)) for c in r)) % 97 == 1


def luhn_ok(d: str) -> bool:
    total = 0
    for i, c in enumerate(reversed(d)):
        x = int(c)
        if i % 2:
            x = x * 2 - 9 if x > 4 else x * 2
        total += x
    return total % 10 == 0


# --- Chain building (R1-R3) ------------------------------------------------------------

@dataclass
class Token:
    text: str
    cls: str          # "D" digits, "L" letters
    start: int        # original code point offset, inclusive
    end: int          # exclusive


@dataclass
class Chain:
    tokens: list[Token] = field(default_factory=list)
    plus_at: int | None = None   # offset of a leading "+" attached to the first token (R3)


def build_chains(text: str, counter: list[int] | None = None) -> list[Chain]:
    chains: list[Chain] = []
    cur = Chain()
    pending_plus: int | None = None
    n = len(text)
    i = 0

    def close() -> None:
        nonlocal cur
        if cur.tokens:
            chains.append(cur)
        cur = Chain()

    while i < n:
        if counter is not None:
            counter[0] += 1
        ch = text[i]
        if is_sig(ch):
            digit = ch.isdigit()
            j = i + 1
            while j < n and is_sig(text[j]) and text[j].isdigit() == digit:
                j += 1
            if not cur.tokens and pending_plus is not None and digit:
                cur.plus_at = pending_plus
            pending_plus = None
            cur.tokens.append(Token(text[i:j], "D" if digit else "L", i, j))
            i = j
        elif ch in SEP_CHARS:
            j = i
            while j < n and text[j] in SEP_CHARS:
                j += 1
            short = (j - i) <= MAX_SEP_RUN
            nxt = text[j] if j < n else ""
            if not (cur.tokens and short and nxt and is_sig(nxt)):
                close()
            if pending_plus is not None and not (short and nxt.isdigit() and nxt.isascii()):
                pending_plus = None
            i = j
        elif ch == "+":
            close()
            # R3: a plus directly after an ASCII digit is not bound (arithmetic, R12)
            prev = text[i - 1] if i > 0 else ""
            pending_plus = None if (prev.isascii() and prev.isdigit()) else i
            i += 1
        else:
            close()
            pending_plus = None
            i += 1
    close()
    return chains


# --- Window evaluation (R4-R10) --------------------------------------------------------

@dataclass(frozen=True)
class Hit:
    type: str
    start: int
    end: int


def classify(concat: str, toks: list[Token], plus_at: int | None) -> str | None:
    if all(t.cls == "D" for t in toks):
        if len(concat) == 13 and concat.startswith("756"):
            return "CH_AHV" if ean13_ok(concat) else "CH_AHV_INVALID"
        first = toks[0].text
        if plus_at is not None:
            if len(concat) == 11 and first.startswith("41") and concat[2] != "0":
                return "PHONE"
        else:
            if len(concat) == 13 and first.startswith("00") and concat.startswith("0041") \
                    and concat[4] != "0":
                return "PHONE"
            if len(concat) == 10 and concat[0] == "0" and concat[1] != "0" and len(first) >= 3:
                return "PHONE"
        if 13 <= len(concat) <= 19 and concat.startswith(CARD_PREFIXES) and luhn_ok(concat):
            return "CARD"
        return None
    up = concat.upper()
    if len(up) >= 15 and up[:2].isalpha() and up[2:4].isdigit():
        if IBAN_LENGTHS.get(up[:2]) == len(up):
            return "IBAN" if mod97_ok(up) else "IBAN_INVALID"
    return None


def detect(text: str, counter: list[int] | None = None) -> list[Hit]:
    raw: list[Hit] = []
    for chain in build_chains(text, counter):
        toks = chain.tokens
        for i in range(len(toks)):
            concat = ""
            plus_at = chain.plus_at if i == 0 else None
            start = plus_at if plus_at is not None else toks[i].start
            for j in range(i, len(toks)):
                if counter is not None:
                    counter[0] += 1
                concat += toks[j].text
                if len(concat) > MAX_SIG or toks[j].end - start > MAX_SPAN:
                    break
                kind = classify(concat, toks[i:j + 1], plus_at)
                if kind:
                    raw.append(Hit(kind, start, toks[j].end))
    return resolve(raw)


def resolve(raw: list[Hit]) -> list[Hit]:
    """Valid hits first (strongest action, longest span, earliest start); then near misses."""
    def overlaps(a: Hit, b: Hit) -> bool:
        return a.start < b.end and b.start < a.end

    accepted: list[Hit] = []
    valid = sorted((h for h in raw if h.type not in INVALID_TYPES),
                   key=lambda h: (-STRENGTH[h.type], -(h.end - h.start), h.start))
    invalid = sorted((h for h in raw if h.type in INVALID_TYPES),
                     key=lambda h: (-(h.end - h.start), h.start))
    for h in valid + invalid:
        if not any(overlaps(h, a) for a in accepted):
            accepted.append(h)
    return sorted(accepted, key=lambda h: (h.start, h.end, h.type))


# --- Independent checks on the vector file ---------------------------------------------

def check_expected_entity(text: str, e: dict) -> str | None:
    s, t = e["start"], e["end"]
    if not (0 <= s < t <= len(text)):
        return "offsets out of range"
    span = text[s:t]
    if span[0] in SEP_CHARS or span[-1] in SEP_CHARS:
        return "span starts or ends with a separator (R11)"
    # R12: the neighbours must not continue the first/last token (same character class);
    # a leading plus must not follow an ASCII digit.
    def same_class(a: str, b: str) -> bool:
        return is_sig(a) and is_sig(b) and a.isdigit() == b.isdigit()
    left = text[s - 1] if s > 0 else ""
    right = text[t] if t < len(text) else ""
    if span[0] == "+":
        if left.isascii() and left.isdigit():
            return "plus directly after a digit (R3/R12)"
    elif same_class(left, span[0]):
        return "span cuts through a token"
    if same_class(right, span[-1]):
        return "span cuts through a token"
    if any(not (is_sig(c) or c in SEP_CHARS or (c == "+" and k == 0)) for k, c in enumerate(span)):
        return "span contains a character outside the separator set"
    core = "".join(c for c in span if is_sig(c))
    typ = e["type"]
    if typ in ("CH_AHV", "CH_AHV_INVALID"):
        ok = len(core) == 13 and core.isdigit() and core.startswith("756")
        if not ok or ean13_ok(core) != (typ == "CH_AHV"):
            return "EAN-13 recomputation disagrees"
    elif typ in ("IBAN", "IBAN_INVALID"):
        up = core.upper()
        if IBAN_LENGTHS.get(up[:2]) != len(up) or mod97_ok(up) != (typ == "IBAN"):
            return "MOD-97 recomputation disagrees"
    elif typ == "CARD":
        if not (core.isdigit() and 13 <= len(core) <= 19 and luhn_ok(core)):
            return "Luhn recomputation disagrees"
    elif typ == "PHONE":
        if not ((span.startswith("+") and core.startswith("41") and len(core) == 11)
                or (core.startswith("0041") and len(core) == 13)
                or (core.startswith("0") and len(core) == 10)):
            return "phone structure unexpected"
    else:
        return f"unknown type {typ}"
    return None


def self_checks() -> list[str]:
    errors: list[str] = []
    # NFKC closure: every separator normalises to exactly one separator
    for cp in SEPARATORS:
        norm = unicodedata.normalize("NFKC", chr(cp))
        if len(norm) != 1 or norm not in SEP_CHARS:
            errors.append(f"NFKC of U+{cp:04X} leaves the separator set or changes length")
    # NFKC preimage: no code point outside S maps onto a single separator; the only
    # code points mapping onto several separators are the documented ones (V22)
    for cp in range(0x110000):
        c = chr(cp)
        if c in SEP_CHARS:
            continue
        norm = unicodedata.normalize("NFKC", c)
        if norm and all(x in SEP_CHARS for x in norm) and cp not in NFKC_MULTI_OUTSIDE:
            errors.append(f"U+{cp:04X} outside S normalises into S")
    print(f"nfkc: separator set closed, preimage checked (Unicode {unicodedata.unidata_version})")
    # Linear behaviour: work per input code point stays bounded on adversarial input
    ratios = []
    for size in (2_000, 20_000):
        adversarial = ("1 " * size)[:size]
        counter = [0]
        detect(adversarial, counter)
        ratios.append(counter[0] / size)
    if max(ratios) > 2 * MAX_SIG or ratios[1] > ratios[0] * 1.2:
        errors.append(f"work per code point not bounded: {ratios}")
    else:
        print(f"linearity: work per code point {ratios[0]:.1f} (2k) / {ratios[1]:.1f} (20k)")
    return errors


def main(argv: list[str]) -> int:
    repo = Path(__file__).resolve().parents[4]
    path = Path(argv[1]) if len(argv) > 1 else \
        repo / "tests/fixtures/recognizers/evasion/trennzeichen-leerraum.jsonl"
    failures: list[str] = []
    kinds: dict[str, int] = {}
    types: set[str] = set()
    techniques: set[str] = set()
    lines = [ln for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    seen: set[str] = set()
    for ln in lines:
        v = json.loads(ln)
        vid = v.get("id", "?")
        missing = [k for k in ("id", "expect", "tags", "note", "technique") if k not in v]
        if missing:
            failures.append(f"{vid}: missing fields {missing}")
            continue
        if ("text" in v) == ("text_parts" in v):
            failures.append(f"{vid}: exactly one of text/text_parts required")
            continue
        if vid in seen:
            failures.append(f"{vid}: duplicate id")
        seen.add(vid)
        techniques.add(v["technique"])
        text = v["text"] if "text" in v else "".join(v["text_parts"])
        for tag in v["tags"]:
            if tag.startswith("kind:"):
                kinds[tag[5:]] = kinds.get(tag[5:], 0) + 1
            if tag.startswith("entity:"):
                types.add(tag[7:])
        for e in v["expect"]:
            err = check_expected_entity(text, e)
            if err:
                failures.append(f"{vid}: expected {e} invalid: {err}")
        got = [{"type": h.type, "start": h.start, "end": h.end} for h in detect(text)]
        want = sorted(({"type": e["type"], "start": e["start"], "end": e["end"]}
                       for e in v["expect"]), key=lambda e: (e["start"], e["end"], e["type"]))
        if got != want:
            failures.append(f"{vid}: expected {want}, got {got}")
    failures += self_checks()
    print(f"vectors: {len(lines)}  " + "  ".join(f"{k}={kinds[k]}" for k in sorted(kinds)))
    print(f"entity tags: {', '.join(sorted(types))}")
    print(f"techniques: {len(techniques)}")
    print(f"separators: {len(SEPARATORS)}  MAX_SEP_RUN={MAX_SEP_RUN}  "
          f"MAX_SPAN={MAX_SPAN}  MAX_SIG={MAX_SIG}")
    for f in failures:
        print("FAIL", f)
    print("RESULT:", "PASS" if not failures else f"FAIL ({len(failures)})")
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
