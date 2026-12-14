#!/usr/bin/env python3
"""Per-request placeholder allocation (spike, throwaway code, not product code).

Spec: docs/design/pipeline/core/platzhalter-vergabe.md
Master spec v0.2 section 03 Transformation; ADR-017 R-17-01 to R-17-04.

Rules implemented here:
- Key of an entity is (type, canonical value). Same key -> same placeholder in all
  messages of one request (history included); different key -> different placeholder.
- Numbers per type start at 1 in order of first occurrence and skip numbers that are
  reserved because the placeholder string already occurs in the request (R-17-02).
- The mapping lives only in this object, is never serialised, logged, hashed into a
  placeholder or exposed in exceptions, repr or audit output, and is cleared on close().
- REDACT yields "[REDACTED]" without a counter. Any error poisons the allocator
  (fail closed): every later call raises.

Self-test: python3 placeholder_allocator.py  (exit code 0 on success).
All data in this file is synthetic.
"""
from __future__ import annotations

import gc
import ipaddress
import json
import random
import re
import sys
import time
import traceback
import unicodedata

# ---------------------------------------------------------------------------
# Grammar and limits
# ---------------------------------------------------------------------------
PLACEHOLDER_TYPES = (
    "PERSON", "EMAIL", "PHONE", "ADDRESS", "IBAN", "PAYMENT_CARD",
    "CH_AHV", "IP_ADDRESS", "SECRET", "HIGH_RISK", "CONFIDENTIAL",
)
REDACTED = "[REDACTED]"
COUNTER_MAX = 9999                 # grammar: [1-9][0-9]{0,3}
DEFAULT_MAX_DISTINCT = 1024        # assumption A-PV-3: per request, all types together
ACTIONS = ("BLOCK", "REDACT", "PSEUDONYMIZE", "ALLOW")

_TYPE_ALT = "|".join(sorted(PLACEHOLDER_TYPES, key=len, reverse=True))
PLACEHOLDER_RE = re.compile(r"\[(?:REDACTED|(" + _TYPE_ALT + r")_([1-9][0-9]{0,3}))\]")
# Generic grammar from ADR-017 A-17-1, used to find inbound (reserved) placeholders.
GENERIC_RE = re.compile(r"\[(REDACTED|[A-Z][A-Z0-9]*(?:_[A-Z][A-Z0-9]*)*_[1-9][0-9]{0,3})\]")

ERROR_CODES = frozenset({
    "UNKNOWN_TYPE", "UNKNOWN_ACTION", "BLOCK_SEGMENT", "INVALID_VALUE",
    "CANONICAL_EMPTY", "PLACEHOLDER_LIMIT", "INVALID_SEGMENT", "CLOSED",
})


class AllocationError(Exception):
    """Carries only a fixed code. Never a value, never a placeholder."""

    def __init__(self, code: str) -> None:
        if code not in ERROR_CODES:
            code = "INVALID_SEGMENT"
        super().__init__(code)
        self.code = code

    def __repr__(self) -> str:
        return f"AllocationError({self.code!r})"


# ---------------------------------------------------------------------------
# Canonicalisation (table in the spec, section 4)
# ---------------------------------------------------------------------------
_INVISIBLE = dict.fromkeys(map(ord, "­᠎​‌‍⁠﻿"))
_WS = re.compile(r"\s+")
_PHONE_SEP = re.compile(r"[\s\-./()‐-―]")


def _base(value: str) -> str:
    """NFKC, drop invisible characters, collapse whitespace runs, trim."""
    v = unicodedata.normalize("NFKC", value).translate(_INVISIBLE)
    return _WS.sub(" ", v).strip()


def _phone(value: str) -> str:
    v = _base(value).replace("(0)", "")
    v = _PHONE_SEP.sub("", v)
    if v.startswith("00"):
        v = "+" + v[2:]
    elif v.startswith("0"):
        v = "+41" + v[1:]           # assumption A-PV-2: country context CH
    return v


def _ip(value: str) -> str:
    v = _base(value)
    try:
        parsed = ipaddress.ip_address(v)
    except ValueError:
        parsed = None               # exception discarded here; no value leaves
    return v.lower() if parsed is None else parsed.compressed


def _address(value: str) -> str:
    v = _base(value).casefold()
    return re.sub(r"\s*,\s*", ", ", v)


CANONICALIZERS = {
    "PERSON": lambda v: _base(v).casefold(),
    "EMAIL": lambda v: _WS.sub("", _base(v)).casefold(),
    "PHONE": _phone,
    "ADDRESS": _address,
    "IBAN": lambda v: _WS.sub("", _base(v)).upper(),
    "PAYMENT_CARD": lambda v: re.sub(r"\D", "", _base(v)),
    "CH_AHV": lambda v: re.sub(r"\D", "", _base(v)),
    "IP_ADDRESS": _ip,
    "SECRET": lambda v: v,          # exact: secrets are case sensitive
    "HIGH_RISK": lambda v: _base(v).casefold(),
    "CONFIDENTIAL": lambda v: _base(v).casefold(),
}
assert set(CANONICALIZERS) == set(PLACEHOLDER_TYPES)


def canonical(entity_type: str, value: str) -> str:
    return CANONICALIZERS[entity_type](value)


# ---------------------------------------------------------------------------
# Allocator
# ---------------------------------------------------------------------------
class RequestPlaceholderAllocator:
    """One instance per request. Not thread safe, not picklable, not copyable."""

    __slots__ = ("_map", "_originals", "_next", "_reserved", "_counts",
                 "_distinct", "_max_distinct", "_state")

    def __init__(self, reserved=(), max_distinct: int = DEFAULT_MAX_DISTINCT) -> None:
        self._map: dict = {}                     # (type, canonical) -> placeholder
        self._originals: set = set()             # raw spellings, for residual check
        self._next: dict = {t: 1 for t in PLACEHOLDER_TYPES}
        self._reserved: dict = {t: set() for t in PLACEHOLDER_TYPES}
        self._counts: dict = {}                  # type -> occurrences (audit)
        self._distinct = 0
        self._max_distinct = max_distinct
        self._state = "open"
        for ph in reserved:
            m = PLACEHOLDER_RE.fullmatch(ph) if isinstance(ph, str) else None
            if m and m.group(1):
                self._reserved[m.group(1)].add(int(m.group(2)))

    # -- core -------------------------------------------------------------
    def _fail(self, code: str):
        self._clear()
        self._state = "failed"
        raise AllocationError(code)

    def replacement(self, entity_type, action, original):
        """Return the replacement string for one segment, or None for ALLOW."""
        if self._state != "open":
            raise AllocationError("CLOSED")
        if action not in ACTIONS:
            self._fail("UNKNOWN_ACTION")
        if action == "BLOCK":
            self._fail("BLOCK_SEGMENT")
        if entity_type not in CANONICALIZERS:
            self._fail("UNKNOWN_TYPE")
        if not isinstance(original, str) or not original:
            self._fail("INVALID_VALUE")
        if action == "ALLOW":
            return None
        self._counts[entity_type] = self._counts.get(entity_type, 0) + 1
        if action == "REDACT":
            return REDACTED
        key = (entity_type, canonical(entity_type, original))
        if not key[1]:
            self._fail("CANONICAL_EMPTY")
        ph = self._map.get(key)
        if ph is None:
            n = self._next[entity_type]
            while n in self._reserved[entity_type]:
                n += 1
            if n > COUNTER_MAX or self._distinct >= self._max_distinct:
                self._fail("PLACEHOLDER_LIMIT")
            self._next[entity_type] = n + 1
            self._distinct += 1
            ph = f"[{entity_type}_{n}]"
            self._map[key] = ph
        self._originals.add(original)
        return ph

    def allocate_request(self, messages):
        """messages: [{"text": str, "segments": [{start, end, action, type}]}].

        Processes messages in list order and segments by start offset, so numbering
        follows first occurrence over the whole request (history included). Returns
        new segment lists with "placeholder" set for PSEUDONYMIZE segments.
        """
        out = []
        try:
            for msg in messages:
                text, segs = msg["text"], msg["segments"]
                res = []
                for s in sorted(segs, key=lambda s: (s["start"], s["end"])):
                    a, b = s["start"], s["end"]
                    if not (isinstance(a, int) and isinstance(b, int) and 0 <= a < b <= len(text)):
                        self._fail("INVALID_SEGMENT")
                    r = self.replacement(s["type"], s["action"], text[a:b])
                    seg = {k: s[k] for k in ("start", "end", "action", "type")}
                    if s["action"] == "PSEUDONYMIZE":
                        seg["placeholder"] = r
                    res.append(seg)
                out.append(res)
        except AllocationError:
            raise
        except Exception:
            failed = True                        # leave except block: no __context__
        else:
            failed = False
        if failed:
            self._fail("INVALID_SEGMENT")
        return out

    # -- read-only outputs ------------------------------------------------
    def audit_summary(self) -> dict:
        """Only category counts (section 04 audit allowlist). No values, no placeholders."""
        return {"category_counts": dict(sorted(self._counts.items()))}

    def residual_originals(self, transformed_text: str) -> int:
        """Proposal AeV-PV-02: count raw spellings still present verbatim. Count only."""
        if self._state != "open":
            raise AllocationError("CLOSED")
        return sum(1 for o in self._originals if o in transformed_text)

    # -- lifecycle --------------------------------------------------------
    def _clear(self) -> None:
        self._map.clear()
        self._originals.clear()
        for s in self._reserved.values():
            s.clear()

    def close(self) -> None:
        self._clear()
        if self._state == "open":
            self._state = "closed"

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        return False

    def __repr__(self) -> str:
        return f"<RequestPlaceholderAllocator state={self._state} distinct={self._distinct}>"

    __str__ = __repr__

    def __reduce__(self):
        raise TypeError("not serialisable")

    def __copy__(self):
        raise TypeError("not copyable")

    def __deepcopy__(self, memo):
        raise TypeError("not copyable")


def inbound_placeholders(texts) -> set:
    """Placeholders already present in client texts (user input or history)."""
    found = set()
    for t in texts:
        found.update(m.group(0) for m in GENERIC_RE.finditer(t))
    return found


# ---------------------------------------------------------------------------
# Self-test
# ---------------------------------------------------------------------------
class Report:
    def __init__(self) -> None:
        self.ok = 0
        self.failed = []

    def check(self, name: str, cond: bool) -> None:
        if cond:
            self.ok += 1
        else:
            self.failed.append(name)


AHV = "756.1234.5678.97"           # synthetic, EAN-13 check digit valid
IBAN = "CH52 0000 0000 0123 4567 8"  # synthetic, MOD-97 valid
CARD = "4111 1111 1111 1111"        # public test number

CANON_VECTORS = [
    # (type, variant a, variant b, expect_same)
    ("PERSON", "Anna Muster", "anna  MUSTER", True),
    ("PERSON", "Anna​Muster", "AnnaMuster", True),
    ("PERSON", "Anna Muster", "Muster, Anna", False),
    ("PERSON", "Jürg Beispiel", "Juerg Beispiel", False),
    ("PERSON", "Jürg Beispiel", "Jurg Beispiel", False),
    ("PERSON", "Anna Muster", "Muster", False),
    ("EMAIL", "Demo.Person@Example.TEST", "demo.person@example.test", True),
    ("EMAIL", "demo+x@example.test", "demo@example.test", False),
    ("PHONE", "+41 44 123 45 67", "044 123 45 67", True),
    ("PHONE", "0041 (0)44 123-45-67", "+41441234567", True),
    ("PHONE", "+41 44 123 45 67", "+41 44 123 45 68", False),
    ("ADDRESS", "Musterweg 1 , 8000 Zürich", "musterweg 1, 8000 zürich", True),
    ("ADDRESS", "Musterweg 1", "Musterweg 1, 8000 Zürich", False),
    ("ADDRESS", "Musterstrasse 5", "Musterstr. 5", False),
    ("IBAN", IBAN, IBAN.replace(" ", "").lower(), True),
    ("PAYMENT_CARD", CARD, CARD.replace(" ", "-"), True),
    ("CH_AHV", AHV, AHV.replace(".", ""), True),
    ("IP_ADDRESS", "2001:DB8:0:0::1", "2001:db8::1", True),
    ("IP_ADDRESS", "192.0.2.10", "192.0.2.010", False),
    ("SECRET", "fake-token-ABC", "fake-token-abc", False),
    ("CONFIDENTIAL", "Projekt Kiesel", "PROJEKT  kiesel", True),
]

POOL = {
    "PERSON": ["Anna Muster", "Beat Beispiel", "Carla Test", "Dario Probe", "Eva Fiktiv"],
    "EMAIL": ["anna@example.test", "beat@example.test", "info@example.org"],
    "PHONE": ["+41 44 123 45 67", "+41 31 000 00 00", "+41 79 123 45 67"],
    "ADDRESS": ["Musterweg 1, 8000 Zürich", "Testgasse 7, 3000 Bern"],
}


def _variant(rng: random.Random, t: str, v: str) -> str:
    """Spelling variant with the same canonical value."""
    if t in ("PERSON", "ADDRESS", "EMAIL"):
        v = "".join(c.upper() if rng.random() < 0.3 else c for c in v)
    if t in ("PERSON", "ADDRESS") and rng.random() < 0.3:
        v = v.replace(" ", "  ", 1)
    if t == "PHONE" and rng.random() < 0.5:
        v = "0" + v[4:]                          # +41 44 ... -> 044 ...
    return v


def _random_request(rng: random.Random):
    """Messages of 'Name ; Name ; ...' with segments; returns (messages, truth keys)."""
    messages, truth = [], []
    for _ in range(rng.randint(1, 6)):
        parts, segs, keys, pos = [], [], [], 0
        for _ in range(rng.randint(0, 8)):
            t = rng.choice(list(POOL))
            base = rng.choice(POOL[t])
            v = _variant(rng, t, base)
            parts.append(v)
            segs.append({"start": pos, "end": pos + len(v), "action": "PSEUDONYMIZE", "type": t})
            keys.append((t, canonical(t, base)))
            pos += len(v) + 3
        messages.append({"text": " ; ".join(parts), "segments": segs})
        truth.append(keys)
    return messages, truth


def _flat(result):
    return [s["placeholder"] for msg in result for s in msg]


def _leaks(obj_text: str, secrets) -> bool:
    return any(s and s in obj_text for s in secrets)


def selftest() -> int:
    t0 = time.perf_counter()
    rep = Report()
    rng = random.Random(20261215)

    # 1. canonicalisation vectors
    for t, a, b, same in CANON_VECTORS:
        rep.check(f"canon {t} {same}", (canonical(t, a) == canonical(t, b)) == same)
    print(f"canonicalisation vectors: {len(CANON_VECTORS)}")

    # 2. example from master v0.2 section 03 plus history
    msgs = [
        {"text": "Bitte schreibe an Demo Person (demo@example.test).",
         "segments": [{"start": 18, "end": 29, "action": "PSEUDONYMIZE", "type": "PERSON"},
                      {"start": 31, "end": 48, "action": "PSEUDONYMIZE", "type": "EMAIL"}]},
        {"text": "Kopie an DEMO PERSON und Carla Test.",
         "segments": [{"start": 9, "end": 20, "action": "PSEUDONYMIZE", "type": "PERSON"},
                      {"start": 25, "end": 35, "action": "PSEUDONYMIZE", "type": "PERSON"}]},
    ]
    with RequestPlaceholderAllocator() as al:
        flat = _flat(al.allocate_request(msgs))
    print("example:", flat)
    rep.check("example", flat == ["[PERSON_1]", "[EMAIL_1]", "[PERSON_1]", "[PERSON_2]"])

    # 3. reserved numbers (ADR-017 R-17-02, history placeholder [PERSON_1])
    hist = ["Guten Tag [PERSON_1], danke.", "Bitte an Beat Beispiel und [REDACTED]."]
    res = inbound_placeholders(hist)
    with RequestPlaceholderAllocator(reserved=res) as al:
        r = [al.replacement("PERSON", "PSEUDONYMIZE", v) for v in ("Beat Beispiel", "Carla Test")]
    print("reserved:", sorted(res), "->", r)
    rep.check("reserved", r == ["[PERSON_2]", "[PERSON_3]"])

    # 4. REDACT and type change of the same string
    with RequestPlaceholderAllocator() as al:
        a = al.replacement("PERSON", "PSEUDONYMIZE", "Kiesel")
        b = al.replacement("CONFIDENTIAL", "PSEUDONYMIZE", "Kiesel")
        c = al.replacement("IBAN", "REDACT", IBAN)
        d = al.replacement("PERSON", "REDACT", "Kiesel")
        e = al.replacement("PERSON", "PSEUDONYMIZE", "Eva Fiktiv")
        summary = al.audit_summary()
    print("type change / redact:", [a, b, c, d, e], summary)
    rep.check("type change", (a, b, c, d, e) ==
              ("[PERSON_1]", "[CONFIDENTIAL_1]", REDACTED, REDACTED, "[PERSON_2]"))
    rep.check("audit counts", summary == {"category_counts": {"CONFIDENTIAL": 1, "IBAN": 1, "PERSON": 3}})
    al2 = RequestPlaceholderAllocator()
    try:
        al2.replacement("CONFIDENTIAL", "BLOCK", "Kiesel")
        rep.check("block raises", False)
    except AllocationError as exc:
        rep.check("block raises", exc.code == "BLOCK_SEGMENT")
    rep.check("poisoned after error", _raises_closed(al2))

    # 5. property tests, fixed seed
    n_req = 400
    for i in range(n_req):
        messages, truth = _random_request(rng)
        al = RequestPlaceholderAllocator()
        result = al.allocate_request(messages)
        phs, keys = _flat(result), [k for m in truth for k in m]
        seen = {}
        for k, p in zip(keys, phs):
            seen.setdefault(k, set()).add(p)
        rep.check("P1 same key same placeholder", all(len(v) == 1 for v in seen.values()))
        by_ph = {}
        for k, p in zip(keys, phs):
            by_ph.setdefault(p, set()).add(k)
        rep.check("P2 different key different placeholder", all(len(v) == 1 for v in by_ph.values()))
        ok3 = True
        for t in POOL:
            firsts = []
            for k, p in zip(keys, phs):
                if k[0] == t and p not in firsts:
                    firsts.append(p)
            ok3 &= firsts == [f"[{t}_{j}]" for j in range(1, len(firsts) + 1)]
        rep.check("P3 gap-free from 1 in first-occurrence order", ok3)
        rep.check("P6 grammar", all(PLACEHOLDER_RE.fullmatch(p) for p in phs))
        # P5 placeholder depends only on the equality pattern, not on the value (no hash)
        relabel = {}
        for k in keys:
            relabel.setdefault(k, f"Synth{len(relabel):03d}Wert")
        msgs2 = []
        for msg, mkeys in zip(messages, truth):
            parts = [relabel[k] for k in mkeys]
            pos, segs = 0, []
            for s, p in zip(msg["segments"], parts):
                segs.append({"start": pos, "end": pos + len(p), "action": "PSEUDONYMIZE", "type": s["type"]})
                pos += len(p) + 3
            msgs2.append({"text": " ; ".join(parts), "segments": segs})
        al_b = RequestPlaceholderAllocator()
        rep.check("P5 pattern only", _flat(al_b.allocate_request(msgs2)) == phs)
        # P4 separate requests share no state: fresh allocator gives identical result
        al_c = RequestPlaceholderAllocator()
        rep.check("P4 no shared state", _flat(al_c.allocate_request(messages)) == phs)
        # P7 no leak in repr/str/audit
        originals = {m["text"][s["start"]:s["end"]] for m in messages for s in m["segments"]}
        canon = {k[1] for k in keys}
        exposed = repr(al) + str(al) + json.dumps(al.audit_summary())
        rep.check("P7 no value in repr/audit", not _leaks(exposed, originals | canon))
        rep.check("P7 no placeholder in audit", "[" not in json.dumps(al.audit_summary()))
        for x in (al, al_b, al_c):
            x.close()
        rep.check("P8 cleared after close", len(al._map) == 0 and len(al._originals) == 0)
        rep.check("P8 closed rejects use", _raises_closed(al))
    print(f"property tests: {n_req} random requests, seed 20261215")

    # 6. no value in exceptions (incl. context, args, traceback text)
    probes = [("PERSON", "PSEUDONYMIZE", 42), ("UNKNOWN", "PSEUDONYMIZE", "Anna Muster"),
              ("PERSON", "BLOCK", "Anna Muster"), ("PERSON", "PSEUDONYMIZE", "​ ​"),
              ("PERSON", "MAYBE", "Anna Muster")]
    for t, a, v in probes:
        al = RequestPlaceholderAllocator()
        al.replacement("PERSON", "PSEUDONYMIZE", "Beat Beispiel")
        try:
            al.replacement(t, a, v)
            r = None
        except AllocationError as exc:
            text = "".join(traceback.format_exception(exc)) + repr(exc.args)
            r = (exc.code, exc.__context__ is None and exc.__cause__ is None,
                 _leaks(text, {str(v).strip(), "Beat Beispiel", "beat beispiel", "[PERSON_1]"}))
        rep.check(f"exception {t}/{a}", r is not None and r[1] and not r[2])
    al = RequestPlaceholderAllocator()
    try:
        al.allocate_request([{"text": "Anna Muster", "segments": [{"start": 0, "end": 99,
                              "action": "PSEUDONYMIZE", "type": "PERSON"}]}])
    except AllocationError as exc:
        rep.check("invalid segment", exc.code == "INVALID_SEGMENT" and exc.__context__ is None)
    al = RequestPlaceholderAllocator()
    try:
        al.allocate_request([{"text": "Anna Muster", "segments": [{"start": 0}]}])
    except AllocationError as exc:
        rep.check("malformed segment no context", exc.code == "INVALID_SEGMENT" and exc.__context__ is None)
    # IP that is no valid address still gets a placeholder (canonical = trimmed lower string)
    with RequestPlaceholderAllocator() as al:
        rep.check("ip fallback", al.replacement("IP_ADDRESS", "PSEUDONYMIZE", "999.0.2.1") == "[IP_ADDRESS_1]")
    print(f"exception probes: {len(probes) + 2}")

    # 7. limits, fail closed
    al = RequestPlaceholderAllocator(max_distinct=3)
    got = [al.replacement("PERSON", "PSEUDONYMIZE", f"Synth Person {i}") for i in range(3)]
    try:
        al.replacement("EMAIL", "PSEUDONYMIZE", "x@example.test")
        rep.check("limit distinct", False)
    except AllocationError as exc:
        rep.check("limit distinct", exc.code == "PLACEHOLDER_LIMIT" and len(al._map) == 0)
    rep.check("limit poisons", _raises_closed(al))
    rep.check("limit same key ok", got == ["[PERSON_1]", "[PERSON_2]", "[PERSON_3]"])
    al = RequestPlaceholderAllocator(reserved={f"[PHONE_{n}]" for n in range(1, COUNTER_MAX + 1)})
    try:
        al.replacement("PHONE", "PSEUDONYMIZE", "+41 44 123 45 67")
        rep.check("limit counter", False)
    except AllocationError as exc:
        rep.check("limit counter", exc.code == "PLACEHOLDER_LIMIT")
    al = RequestPlaceholderAllocator()
    for i in range(DEFAULT_MAX_DISTINCT):
        al.replacement("PERSON", "PSEUDONYMIZE", f"Synth Person {i}")
    rep.check("default limit reached", al.replacement("PERSON", "PSEUDONYMIZE", "synth person 0") == "[PERSON_1]")
    try:
        al.replacement("PERSON", "PSEUDONYMIZE", "Synth Person X")
        rep.check("default limit exceeded", False)
    except AllocationError as exc:
        rep.check("default limit exceeded", exc.code == "PLACEHOLDER_LIMIT")
    print(f"limit probes: counter max {COUNTER_MAX}, distinct max {DEFAULT_MAX_DISTINCT}")

    # 8. discard after request, no serialisation, no class state
    al = RequestPlaceholderAllocator()
    al.replacement("PERSON", "PSEUDONYMIZE", "Dario Probe")
    rep.check("residual count", al.residual_originals("Gruss an Dario Probe") == 1
              and al.residual_originals("Gruss an [PERSON_1]") == 0)
    for fn in (lambda: __import__("pickle").dumps(al), lambda: __import__("copy").deepcopy(al),
               lambda: __import__("copy").copy(al)):
        try:
            fn()
            rep.check("no serialisation", False)
        except TypeError:
            rep.check("no serialisation", True)
    al.close()
    refs = gc.get_referents(al)
    rep.check("no value referenced after close",
              not any("Dario" in str(x) for x in refs) and not hasattr(al, "__dict__"))
    class_state = [k for k, v in vars(RequestPlaceholderAllocator).items()
                   if isinstance(v, (dict, list, set)) and not k.startswith("__")]
    rep.check("no mutable class state", class_state == [])

    elapsed = time.perf_counter() - t0
    rep.check("runtime < 30 s", elapsed < 30)
    print(f"checks passed: {rep.ok}, failed: {len(rep.failed)}")
    for name in sorted(set(rep.failed)):
        print("FAILED:", name)
    print(f"runtime: {elapsed:.2f} s")
    return 0 if not rep.failed else 1


def _raises_closed(al) -> bool:
    try:
        al.replacement("PERSON", "PSEUDONYMIZE", "Eva Fiktiv")
    except AllocationError as exc:
        return exc.code == "CLOSED"
    return False


if __name__ == "__main__":
    sys.exit(selftest())
