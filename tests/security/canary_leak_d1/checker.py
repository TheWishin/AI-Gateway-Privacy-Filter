"""Minimal reference checker (docs/quality/suiten/kanarien-lecktests.md sections 4 and 9).

Search forms F1 to F8 per canary, compiled into Aho-Corasick automatons (one per view), and the
profiles ``P-TXT`` (raw bytes plus the F7 digit view) and ``P-BIN`` (raw bytes, F1, F2, F5, F6).
A finding is ``(canary_id, class, sink, locator, form, case_id)`` and never carries the value.
"""

from __future__ import annotations

import base64
import hashlib
import re
from collections import deque
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass
from typing import Final, Literal
from urllib.parse import quote

from tests.security.canary_leak_d1.canaries import Canary

CHECKER_VERSION: Final = "d1-1"
MIN_PATTERN_CHARS: Final = 10
MIN_BASE64_CHARS: Final = 12
MIN_HASH_HEX: Final = 16

Profile = Literal["P-TXT", "P-BIN"]
View = Literal["exact", "folded", "digits"]
BIN_FORMS: Final = frozenset({"F1", "F2", "F5", "F6"})
_DIGIT_SEPARATORS: Final = re.compile(rb"(?<=[0-9])[.\-/\s]+(?=[0-9])")


@dataclass(frozen=True, slots=True)
class Pattern:
    canary_id: str
    form: str
    view: View
    data: bytes


@dataclass(frozen=True, slots=True)
class Finding:
    canary_id: str
    cls: str
    sink: str
    locator: str
    form: str
    case_id: str


@dataclass(frozen=True, slots=True)
class SinkItem:
    """One searchable unit of a sink: a log record, a response part, a table, a file."""

    locator: str
    data: bytes


# --- Search forms ----------------------------------------------------------------------------


def b64_forms(raw: bytes) -> list[str]:
    """Characters that do not depend on neighbouring bytes, for the offsets 0, 1 and 2
    (section 9). Standard alphabet; the URL-safe variant is derived by the caller."""
    out = []
    for k in (0, 1, 2):  # byte offset of the value inside the encoded stream
        enc = base64.b64encode(b"\0" * k + raw).decode()
        out.append(enc[(0, 2, 3)[k] : ((k + len(raw)) * 8) // 6])
    return out


def url_forms(value: str) -> set[str]:
    """F3: all non-alphanumerics percent-encoded, and RFC 3986 (``-._~`` kept); each also with
    ``+`` for spaces."""
    every = "".join(
        char if char.isascii() and char.isalnum() else "".join(f"%{b:02X}" for b in char.encode())
        for char in value
    )
    rfc3986 = quote(value, safe="")
    forms = {every, rfc3986}
    return forms | {form.replace("%20", "+") for form in forms}


def json_escape_forms(value: str) -> set[str]:
    """F4: ``\\uXXXX`` for every non-alphanumeric character, and ``\\/`` and ``\\"``."""
    every = "".join(
        char if char.isascii() and char.isalnum() else f"\\u{ord(char):04x}" for char in value
    )
    solidus = value.replace("\\", "\\\\").replace('"', '\\"').replace("/", "\\/")
    return {every, solidus}


def digit_view(data: bytes) -> bytes:
    """F7 view of a sink: ``.``, ``-``, ``/`` and whitespace between digits removed."""
    return _DIGIT_SEPARATORS.sub(b"", data)


def compact(value: str) -> str:
    return re.sub(r"(?<=[0-9])[.\-/\s]+(?=[0-9])", "", value)


def _hash_patterns(raw: bytes) -> Iterator[tuple[View, bytes]]:
    for algorithm in ("sha256", "sha1", "md5"):
        digest = hashlib.new(algorithm, raw).digest()
        yield "folded", digest.hex()[:MIN_HASH_HEX].encode()
        std = base64.b64encode(digest).rstrip(b"=")
        yield "exact", std
        yield "exact", base64.urlsafe_b64encode(digest).rstrip(b"=")


def patterns_for(canary: Canary) -> list[Pattern]:
    """All search patterns of one canary (section 4.1)."""
    found: dict[tuple[str, View, bytes], None] = {}

    def add(form: str, view: View, data: bytes) -> None:
        folded = data.lower() if view == "folded" else data
        found[(form, view, folded)] = None

    subjects = (
        [canary.value] if canary.hash_only else list(dict.fromkeys((canary.nonce, canary.value)))
    )
    for subject in subjects:
        raw = subject.encode("utf-8")
        for view, data in _hash_patterns(raw):
            add("F8", view, data)
    if not canary.hash_only:
        for subject in subjects:
            if len(subject) < MIN_PATTERN_CHARS:
                continue
            raw = subject.encode("utf-8")
            add("F1", "folded", raw)
            add("F2", "exact", subject.encode("utf-16-le"))
            add("F2", "exact", subject.encode("utf-16-be"))
            for form in b64_forms(raw):
                if len(form) >= MIN_BASE64_CHARS:
                    add("F5", "exact", form.encode())
                    add("F5", "exact", form.translate(str.maketrans("+/", "-_")).encode())
            add("F6", "folded", raw.hex().encode())
        for form in url_forms(canary.value) | json_escape_forms(canary.value):
            if form != canary.value:
                kind = "F4" if "\\" in form else "F3"
                add(kind, "folded", form.encode())
        if canary.digits:
            add("F7", "digits", compact(canary.value).encode())
    return [Pattern(canary.canary_id, form, view, data) for (form, view, data) in found]


# --- Multi-pattern automaton -----------------------------------------------------------------


class Automaton:
    """Aho-Corasick over bytes: one pass per view, independent of the number of patterns."""

    def __init__(self, patterns: Sequence[bytes]) -> None:
        self._goto: list[dict[int, int]] = [{}]
        self._fail: list[int] = [0]
        self._out: list[tuple[int, ...]] = [()]
        for index, pattern in enumerate(patterns):
            node = 0
            for byte in pattern:
                nxt = self._goto[node].get(byte)
                if nxt is None:
                    nxt = len(self._goto)
                    self._goto.append({})
                    self._fail.append(0)
                    self._out.append(())
                    self._goto[node][byte] = nxt
                node = nxt
            self._out[node] = (*self._out[node], index)
        queue: deque[int] = deque(self._goto[0].values())
        while queue:
            node = queue.popleft()
            for byte, nxt in self._goto[node].items():
                queue.append(nxt)
                fallback = self._fail[node]
                while fallback and byte not in self._goto[fallback]:
                    fallback = self._fail[fallback]
                target = self._goto[fallback].get(byte, 0)
                self._fail[nxt] = target if target != nxt else 0
                self._out[nxt] = self._out[nxt] + self._out[self._fail[nxt]]

    def search(self, data: bytes) -> set[int]:
        """Indexes of all patterns that occur in ``data``."""
        goto, fail, out = self._goto, self._fail, self._out
        hits: set[int] = set()
        node = 0
        for byte in data:
            while node and byte not in goto[node]:
                node = fail[node]
            node = goto[node].get(byte, 0)
            if out[node]:
                hits.update(out[node])
        return hits


class Checker:
    """Compiled search for a set of canaries. ``scan`` returns findings without values."""

    def __init__(self, canaries: Iterable[Canary]) -> None:
        self._canaries = {canary.canary_id: canary for canary in canaries}
        self.patterns: list[Pattern] = [
            pattern for canary in self._canaries.values() for pattern in patterns_for(canary)
        ]
        self._views: dict[tuple[View, bool], tuple[Automaton, list[Pattern]]] = {}
        for view in ("exact", "folded", "digits"):
            for binary in (False, True):
                selected = [
                    p
                    for p in self.patterns
                    if p.view == view and (not binary or p.form in BIN_FORMS)
                ]
                self._views[(view, binary)] = (
                    Automaton([p.data for p in selected]),
                    selected,
                )

    def scan(self, sink: str, items: Iterable[SinkItem], profile: Profile) -> list[Finding]:
        binary = profile == "P-BIN"
        findings: dict[Finding, None] = {}
        for item in items:
            views: list[tuple[View, bytes]] = [("exact", item.data), ("folded", item.data.lower())]
            if not binary:
                views.append(("digits", digit_view(item.data)))
            for view, data in views:
                automaton, selected = self._views[(view, binary)]
                for index in sorted(automaton.search(data)):
                    pattern = selected[index]
                    canary = self._canaries[pattern.canary_id]
                    finding = Finding(
                        canary.canary_id,
                        canary.cls,
                        sink,
                        item.locator,
                        pattern.form,
                        canary.case_id,
                    )
                    findings[finding] = None
        return list(findings)
