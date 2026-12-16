#!/usr/bin/env python3
"""Reference checker for the EMAIL recognizer draft (concept-phase spike).

Throwaway validation code, not product code. Standard library only.

Usage:
    python3 reference.py [path/to/email.jsonl]

Reads the test vectors (JSON Lines), runs the reference detector on every
vector and compares the detected spans (half-open Unicode code point offsets
into the ORIGINAL text) with the expectations. Exit code 0 on success, 1 on
any mismatch or malformed vector.

Pipeline (see docs/design/recognizers/contact/email.md):
    original text
      -> view A: per-code-point NFKC, format characters (category Cf) removed
      -> view B: obfuscation tokens folded to '@' / '.', each with a kind
      -> anchor scan on every '@' in view B with bounded look-around
      -> spans mapped back to original offsets, overlap resolution
"""

from __future__ import annotations

import json
import sys
import unicodedata
from pathlib import Path
from typing import NamedTuple

ENTITY = "EMAIL"
THRESHOLD = 0.40  # Master v0.2 section 03, illustrative policy start value

MAX_LOCAL = 64
MAX_LABEL = 63
MAX_DOMAIN = 253
MAX_GAP = 2  # blanks tolerated on each side of an obfuscation token
CONTEXT_WINDOW = 48
LOOKBACK = 96

BLANKS = " \t"
LOCAL_SPECIALS = "_%+-"
BRACKETS = {"(": ")", "[": "]", "{": "}", "<": ">"}
AT_WORDS = ("arobase", "arobas", "chiocciola", "at", "ät")
DOT_WORDS = ("punkt", "point", "punto", "dot")
# Only used for the weakest dot variant ("example. com"); deliberately short.
COMMON_TLDS = frozenset(
    "com org net ch li de at fr it eu info biz io example test invalid".split()
)
CONTEXT_WORDS = (
    "mail", "courriel", "mél", "posta", "kontakt", "contact", "contatt",
    "erreich", "schreib", "écri", "scriv", "write", "reach", "joign",
)
SHELL_COMMANDS = frozenset(
    "ssh scp sftp rsync mosh ssh-copy-id telnet".split()
)
RESERVED_SUFFIXES = (
    "example.com", "example.org", "example.net", ".example", ".test", ".invalid",
)

CONF_PLAIN = 0.95
CONF_NORMALIZED = 0.90
CONF_BRACKET = 0.80
CONF_SPACED = 0.70
CONF_DOT_WORD = 0.60
CONF_AT_WORD = 0.55
CONF_AT_WORD_ONLY = 0.35
CONF_CONTEXT_BOOST = 0.20
CONF_WEAK = 0.30

STEPS = 0  # deterministic work counter for the linearity check


class Cell(NamedTuple):
    """One character of view B with its source range in view A."""

    ch: str
    a_start: int
    a_end: int
    kind: str


class Candidate(NamedTuple):
    start: int
    end: int
    confidence: float
    canonical: str
    reasons: tuple[str, ...]


def is_label_char(ch: str) -> bool:
    return ch.isalnum() or unicodedata.category(ch).startswith("M")


def fold(ch: str) -> str:
    low = ch.lower()
    return low if len(low) == 1 else ch


def build_view_a(text: str) -> tuple[list[str], list[int], list[int]]:
    """Return (chars, origin index per char, dirty prefix sums over the original)."""
    chars: list[str] = []
    origin: list[int] = []
    dirty = [0] * (len(text) + 1)
    for i, ch in enumerate(text):
        changed = False
        if unicodedata.category(ch) == "Cf":
            changed = True
        else:
            norm = unicodedata.normalize("NFKC", ch)
            changed = norm != ch
            for c in norm:
                chars.append(c)
                origin.append(i)
        dirty[i + 1] = dirty[i] + (1 if changed else 0)
    return chars, origin, dirty


def skip_blanks(low: list[str], i: int) -> int:
    j = i
    while j < len(low) and j - i < MAX_GAP and low[j] in BLANKS:
        j += 1
    return j


def starts_with(low: list[str], i: int, word: str) -> bool:
    return low[i:i + len(word)] == list(word)


def match_bracket(low: list[str], i: int) -> tuple[str, int, str, bool] | None:
    """Match '(at)', '[ dot ]' etc. at i. Returns (symbol, end, word, inner_blank)."""
    close = BRACKETS.get(low[i])
    if close is None:
        return None
    j = skip_blanks(low, i + 1)
    for symbol, words in (("@", AT_WORDS + ("@", "a")), (".", DOT_WORDS + (".",))):
        for word in words:
            if starts_with(low, j, word):
                k = skip_blanks(low, j + len(word))
                if k < len(low) and low[k] == close:
                    inner = j != i + 1 or k != j + len(word)
                    return symbol, k + 1, word, inner
    return None


def build_view_b(a: list[str]) -> list[Cell]:
    """Fold obfuscation tokens between two label characters into '@' or '.'."""
    global STEPS
    low = [fold(c) for c in a]
    n = len(a)
    out: list[Cell] = []
    i = 0
    while i < n:
        STEPS += 1
        token: tuple[str, str, int] | None = None
        if i > 0 and is_label_char(a[i - 1]):
            j = skip_blanks(low, i)
            lead = j > i
            if j < n:
                br = match_bracket(low, j)
                if br is not None:
                    symbol, end, word, inner = br
                    k = skip_blanks(low, end)
                    loose = lead or inner or k > end
                    if k < n and is_label_char(a[k]) and not (word == "a" and loose):
                        token = (symbol, "at_br" if symbol == "@" else "dot_br", k)
                if token is None and low[j] == "@":
                    k = skip_blanks(low, j + 1)
                    if k > j + 1 and k < n and is_label_char(a[k]):
                        token = ("@", "at_sp", k)
                if token is None and low[j] == ".":
                    k = skip_blanks(low, j + 1)
                    if (lead or k > j + 1) and k < n and is_label_char(a[k]):
                        token = (".", "dot_sp" if lead else "dot_sp_after", k)
                if token is None and lead:
                    for symbol, words, kind in (
                        ("@", AT_WORDS, "at_word"),
                        (".", DOT_WORDS, "dot_word"),
                    ):
                        for word in words:
                            if starts_with(low, j, word):
                                end = j + len(word)
                                k = skip_blanks(low, end)
                                if k > end and k < n and is_label_char(a[k]):
                                    token = (symbol, kind, k)
                                    break
                        if token is not None:
                            break
        if token is not None:
            out.append(Cell(token[0], i, token[2], token[1]))
            i = token[2]
        else:
            out.append(Cell(a[i], i, i + 1, "lit"))
            i += 1
    return out


def valid_tld(label: str) -> bool:
    if label.startswith("xn--"):
        rest = label[4:]
        return (
            len(rest) >= 1
            and not rest.endswith("-")
            and all(c.isascii() and (c.isalnum() or c == "-") for c in rest)
        )
    return len(label) >= 2 and all(c.isalpha() for c in label)


def scan_local(b: list[Cell], at: int, at_obfuscated: bool) -> tuple[int, int]:
    """Return (run_start, local_start); local_start == at means no local part."""
    global STEPS
    p = at
    while p > 0 and at - p < MAX_LOCAL:
        STEPS += 1
        cell = b[p - 1]
        if cell.ch == "@" :
            break
        if cell.ch == "." and cell.kind != "lit":
            ok = cell.kind in ("dot_br", "dot_sp") or (
                cell.kind == "dot_word" and at_obfuscated
            )
        else:
            ok = cell.kind == "lit" and (
                is_label_char(cell.ch) or cell.ch == "." or cell.ch in LOCAL_SPECIALS
            )
        if not ok:
            break
        p -= 1
    run_start = p
    while p < at and not (b[p].ch.isalnum() or b[p].ch == "_"):
        p += 1
    return run_start, p


def scan_domain(b: list[Cell], at: int, at_obfuscated: bool) -> int | None:
    """Return the exclusive end index of the domain in view B, or None."""
    global STEPS
    n = len(b)
    q = at + 1
    labels: list[tuple[int, int]] = []
    while True:
        s = q
        while (
            q < n
            and q - s < MAX_LABEL
            and b[q].kind == "lit"
            and (is_label_char(b[q].ch) or b[q].ch == "-")
        ):
            STEPS += 1
            q += 1
        if q == s or b[s].ch == "-":
            break
        if q < n and b[q].kind == "lit" and (is_label_char(b[q].ch) or b[q].ch == "-"):
            break  # label longer than 63: drop it, domain ends before
        if q - (at + 1) > MAX_DOMAIN:
            break
        labels.append((s, q))
        if not (
            q + 1 < n
            and b[q].ch == "."
            and b[q + 1].kind == "lit"
            and is_label_char(b[q + 1].ch)
        ):
            break
        kind = b[q].kind
        if kind in ("lit", "dot_br", "dot_sp"):
            ok = True
        elif kind == "dot_word":
            ok = at_obfuscated or len(labels) == 1
        else:  # dot_sp_after: "example. com" only with a short lower-case TLD
            r = q + 1
            while r < n and r - q <= 8 and b[r].kind == "lit" and b[r].ch.isalpha():
                STEPS += 1
                r += 1
            word = "".join(c.ch for c in b[q + 1:r])
            closed = r == n or not (
                b[r].kind == "lit" and (is_label_char(b[r].ch) or b[r].ch == "-")
            )
            ok = len(labels) == 1 and closed and word in COMMON_TLDS
        if not ok:
            break
        q += 1
    # Back off to the last label that is a structurally valid TLD.
    while len(labels) >= 2:
        s, e = labels[-1]
        label = "".join(fold(c.ch) for c in b[s:e])
        if not label.startswith("xn--"):
            cut = label.find("-")
            if cut >= 0:
                label, e = label[:cut], s + cut
        if valid_tld(label):
            labels[-1] = (s, e)
            return e
        labels.pop()
    return None


def weak_reasons(b: list[Cell], run_start: int, local_start: int, at: int, end: int) -> list[str]:
    """Reasons that demote a structurally valid candidate below the threshold."""
    global STEPS
    reasons: list[str] = []
    n = len(b)
    before = b[run_start - 1] if run_start > 0 else None
    if before is not None and before.ch == "@" and before.kind == "lit":
        reasons.append("handle")
    # Text run directly before the candidate (bounded look-back).
    lo = max(0, run_start - LOOKBACK)
    STEPS += run_start - lo
    head = "".join(c.ch for c in b[lo:run_start])
    if before is not None and before.ch in ":/":
        run = head.split()[-1] if head.split() else ""
        if not head[-1:].isspace() and "://" in run:
            reasons.append("url-userinfo")
    if head[-1:] in (" ", "\t"):
        words = head.split()
        if words and words[-1].lower() in SHELL_COMMANDS:
            reasons.append("shell-command")
    # Remote path or port directly after the domain.
    if end < n and b[end].ch == ":" and b[end].kind == "lit":
        r = end + 1
        tail = "".join(c.ch for c in b[r:r + 64])
        STEPS += len(tail)
        if tail[:1] in ("/", "~"):
            reasons.append("remote-path")
        else:
            k = 0
            while k < len(tail) and (tail[k].isalnum() or tail[k] in "._-"):
                k += 1
            if k > 0 and tail[k:k + 1] == "/":
                reasons.append("remote-path")
            elif 0 < k <= 5 and tail[:k].isdigit():
                reasons.append("port")
    # Version-like or asset-like host: all labels before the TLD are numeric.
    host = "".join(fold(c.ch) for c in b[at + 1:end]).split(".")[:-1]
    if host and all(part.rstrip("x").isdigit() and len(part) - len(part.rstrip("x")) <= 1 for part in host):
        reasons.append("numeric-host")
    return reasons


def detect(text: str) -> tuple[list[Candidate], list[Candidate]]:
    """Return (hits at or above THRESHOLD, weak candidates below it)."""
    a, origin, dirty = build_view_a(text)
    low_a = "".join(fold(c) for c in a)
    b = build_view_b(a)
    found: list[Candidate] = []
    for at, cell in enumerate(b):
        if cell.ch != "@":
            continue
        at_obf = cell.kind != "lit"
        run_start, local_start = scan_local(b, at, at_obf)
        if local_start == at:
            continue
        end = scan_domain(b, at, at_obf)
        if end is None:
            continue
        cells = b[local_start:end]
        kinds = {c.kind for c in cells}
        start_o = origin[cells[0].a_start]
        end_o = origin[cells[-1].a_end - 1] + 1
        conf = CONF_PLAIN
        if dirty[end_o] - dirty[start_o] > 0:
            conf = min(conf, CONF_NORMALIZED)
        if kinds & {"at_br", "dot_br"}:
            conf = min(conf, CONF_BRACKET)
        if kinds & {"at_sp", "dot_sp", "dot_sp_after"}:
            conf = min(conf, CONF_SPACED)
        if "dot_word" in kinds:
            conf = min(conf, CONF_DOT_WORD)
        reasons: list[str] = sorted(kinds - {"lit"})
        if "at_word" in kinds:
            domain_kinds = {c.kind for c in b[at + 1:end] if c.ch == "."}
            if domain_kinds - {"lit"}:
                conf = min(conf, CONF_AT_WORD)
            else:
                conf = CONF_AT_WORD_ONLY
                a_pos = cells[0].a_start
                window = low_a[max(0, a_pos - CONTEXT_WINDOW):a_pos]
                if any(word in window for word in CONTEXT_WORDS):
                    conf += CONF_CONTEXT_BOOST
                    reasons.append("context")
        weak = weak_reasons(b, run_start, local_start, at, end)
        if weak:
            conf = min(conf, CONF_WEAK)
            reasons.extend(weak)
        canonical = "".join(fold(c.ch) for c in cells)
        found.append(Candidate(start_o, end_o, round(conf, 2), canonical, tuple(reasons)))
    # Deterministic overlap resolution: confidence, then length, then position.
    found.sort(key=lambda c: (-c.confidence, -(c.end - c.start), c.start))
    kept: list[Candidate] = []
    for cand in found:
        if all(cand.end <= k.start or cand.start >= k.end for k in kept):
            kept.append(cand)
    kept.sort(key=lambda c: c.start)
    hits = [c for c in kept if c.confidence >= THRESHOLD]
    weak_list = [c for c in kept if c.confidence < THRESHOLD]
    return hits, weak_list


def load_vectors(path: Path) -> tuple[list[dict], list[str]]:
    errors: list[str] = []
    vectors: list[dict] = []
    seen: set[str] = set()
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            vec = json.loads(line)
        except json.JSONDecodeError as exc:
            errors.append(f"line {number}: invalid JSON ({exc.msg})")
            continue
        vid = vec.get("id")
        if not isinstance(vid, str) or not vid:
            errors.append(f"line {number}: missing id")
            continue
        if vid in seen:
            errors.append(f"{vid}: duplicate id")
        seen.add(vid)
        has_text = isinstance(vec.get("text"), str)
        parts = vec.get("text_parts")
        has_parts = isinstance(parts, list) and all(isinstance(p, str) for p in parts)
        if has_text == has_parts:
            errors.append(f"{vid}: exactly one of text / text_parts required")
            continue
        vec["_text"] = vec["text"] if has_text else "".join(parts)
        expect = vec.get("expect")
        if not isinstance(expect, list):
            errors.append(f"{vid}: expect must be a list")
            continue
        size = len(vec["_text"])
        for item in expect:
            ok = (
                isinstance(item, dict)
                and item.get("type") == ENTITY
                and isinstance(item.get("start"), int)
                and isinstance(item.get("end"), int)
                and 0 <= item["start"] < item["end"] <= size
            )
            if not ok:
                errors.append(f"{vid}: malformed expectation {item!r}")
        if not isinstance(vec.get("tags"), list) or not isinstance(vec.get("note"), str):
            errors.append(f"{vid}: tags (list) and note (string) required")
        vectors.append(vec)
    return vectors, errors


def check_vectors(vectors: list[dict]) -> list[str]:
    errors: list[str] = []
    for vec in vectors:
        text = vec["_text"]
        hits, _weak = detect(text)
        got = [(h.start, h.end) for h in hits]
        want = sorted((e["start"], e["end"]) for e in vec["expect"] if isinstance(e, dict))
        if got != want:
            errors.append(f"{vec['id']}: expected {want}, got {got}")
        for hit in hits:
            piece = text[hit.start:hit.end]
            if piece != piece.strip() or piece[-1] in ".,;:!?)>]}" or piece[0] in "(<[{:":
                errors.append(f"{vec['id']}: span boundary not clean at {hit.start}-{hit.end}")
            if not hit.canonical.endswith(RESERVED_SUFFIXES):
                errors.append(f"{vec['id']}: hit outside the reserved test domains")
    return errors


def check_linearity() -> tuple[list[str], list[str]]:
    """Deterministic step count on hostile inputs; must stay proportional to length."""
    global STEPS
    errors: list[str] = []
    report: list[str] = []
    units = {
        "at-chain": "a@",
        "dot-chain": "a.",
        "bracket-chain": "a(at)",
        "word-chain": "a at b dot ",
        "blank-chain": "a . ",
        "long-run": "a",
        "open-bracket": "a( ",
    }
    for name, unit in units.items():
        ratios = []
        for size in (20_000, 40_000):
            text = unit * (size // len(unit)) + "@example.com"
            STEPS = 0
            detect(text)
            ratios.append(STEPS / len(text))
        report.append(f"{name}: {ratios[0]:.1f} / {ratios[1]:.1f} steps per code point")
        if max(ratios) > 400 or ratios[1] > ratios[0] * 1.2 + 1:
            errors.append(f"linearity: {name} grows faster than linear ({ratios})")
    return errors, report


def main(argv: list[str]) -> int:
    default = Path(__file__).resolve().parents[4] / "tests/fixtures/recognizers/contact/email.jsonl"
    path = Path(argv[1]) if len(argv) > 1 else default
    vectors, errors = load_vectors(path)
    if len(vectors) < 25:
        errors.append(f"only {len(vectors)} vectors, at least 25 required")
    errors += check_vectors(vectors)
    lin_errors, report = check_linearity()
    errors += lin_errors
    positives = sum(1 for v in vectors if v["expect"])
    spans = sum(len(v["expect"]) for v in vectors)
    print(f"vectors: {len(vectors)} (with hits: {positives}, without: {len(vectors) - positives}), expected spans: {spans}")
    for line in report:
        print(f"linearity {line}")
    if errors:
        for err in errors:
            print(f"FAIL {err}")
        print(f"RESULT: FAIL ({len(errors)} problem(s))")
        return 1
    print("RESULT: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
