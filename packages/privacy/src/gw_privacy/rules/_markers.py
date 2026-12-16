"""Confidentiality markings and tenant terms, both reported as ``CONFIDENTIAL``.

Markings follow rules K1-K6, F1-F5 and D1-D3 of
``docs/design/recognizers/business/confidentiality-markings.md`` (port of the reference checker
in ``spikes/recognizers/business/confidentiality-markings``). The frozen ``Finding`` contract
has no channel for the disclaimer flag (OP-1, ÄV-2): a marking in a disclaimer context is
reported as a HEURISTIC finding, so the default action of the class still applies.

Tenant terms follow ``docs/design/recognizers/business/tenant-term-lists.md``: NFKC, case and
diacritics folded, umlauts equal to their transcription, separators optional, word bounded.

Every loop is bounded by the line or window length, so the scan stays linear.
"""

from __future__ import annotations

import itertools
import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from types import MappingProxyType
from typing import Final

from gw_privacy.normalize import normalize
from gw_privacy.rules._common import Candidate, match_view
from gw_privacy.types import Certainty, EntityType

RECOGNIZER_MARKER: Final = "rule.confidential_marker"
RECOGNIZER_CUSTOM_TERM: Final = "rule.custom_term"

_MAX_STANDALONE_LETTERS: Final = 80
_MAX_BRACKET_WINDOW: Final = 60
_MAX_TOKEN_GAP: Final = 5
_MAX_REPLY_PREFIXES: Final = 5
_MAX_SHOUT_WORDS: Final = 8
_NEXT_LINE_LOOKAHEAD: Final = 400
_NEXT_LINE_DISTANCE: Final = 3
_MIN_CAPS_WORD: Final = 4


@dataclass(frozen=True, slots=True)
class _Term:
    tokens: tuple[str, ...]
    compact: str
    weak: bool
    strict: bool


#: Catalog (section 3.1) in view form: case folded, no diacritics. (term, weak, strict level)
_CATALOG_RAW: Final[tuple[tuple[str, bool, bool], ...]] = (
    ("intern", True, False),
    ("nur intern", False, False),
    ("nur fur den internen gebrauch", False, False),
    ("nur fuer den internen gebrauch", False, False),
    ("nur zum internen gebrauch", False, False),
    ("zum internen gebrauch", False, False),
    ("interne verwendung", False, False),
    ("interne", True, False),
    ("usage interne", False, False),
    ("a usage interne", False, False),
    ("a usage interne uniquement", False, False),
    ("diffusion interne", False, False),
    ("uso interno", False, False),
    ("ad uso interno", False, False),
    ("solo per uso interno", False, False),
    ("internal", True, False),
    ("internal use only", False, False),
    ("for internal use only", False, False),
    ("internal only", False, False),
    ("vertraulich", False, False),
    ("personlich und vertraulich", False, False),
    ("persoenlich und vertraulich", False, False),
    ("confidentiel", False, False),
    ("confidentielle", False, False),
    ("personnel et confidentiel", False, False),
    ("riservato", False, False),
    ("riservata", False, False),
    ("confidenziale", False, False),
    ("personale e riservato", False, False),
    ("riservato e confidenziale", False, False),
    ("confidential", False, False),
    ("private and confidential", False, False),
    ("privileged confidential", False, False),  # "&" is a gap character
    ("privileged and confidential", False, False),
    ("streng vertraulich", False, True),
    ("hochvertraulich", False, True),
    ("geheim", False, True),
    ("streng geheim", False, True),
    ("strictement confidentiel", False, True),
    ("tres confidentiel", False, True),
    ("secret", True, True),
    ("strettamente riservato", False, True),
    ("strettamente confidenziale", False, True),
    ("riservatissimo", False, True),
    ("segreto", True, True),
    ("strictly confidential", False, True),
    ("highly confidential", False, True),
    ("top secret", False, True),
)


def _build_catalog() -> tuple[dict[str, _Term], dict[str, tuple[_Term, ...]]]:
    terms = [
        _Term(tuple(raw.split()), raw.replace(" ", ""), weak, strict)
        for raw, weak, strict in _CATALOG_RAW
    ]
    by_compact: dict[str, _Term] = {}
    for term in terms:
        by_compact.setdefault(term.compact, term)
    by_first: dict[str, list[_Term]] = {}
    for term in sorted(terms, key=lambda item: -len(item.tokens)):
        by_first.setdefault(term.tokens[0], []).append(term)
    return by_compact, {key: tuple(value) for key, value in by_first.items()}


_BY_COMPACT, _BY_FIRST = _build_catalog()
#: Any catalog term in a letters-only string: cheap pre-filter for lines without a term.
_ANY_TERM: Final = re.compile(
    "|".join(sorted(_BY_COMPACT, key=lambda compact: (-len(compact), compact)))
)

#: K1 labels in compact view form; label, ":" and term must fill the whole line.
_LABELS: Final = (
    "klassifizierung",
    "klassifikation",
    "vertraulichkeitsstufe",
    "schutzstufe",
    "einstufung",
    "classification",
    "niveaudeconfidentialite",
    "classificazione",
    "livellodiriservatezza",
    "securityclassification",
    "sensitivity",
    "confidentialitylevel",
)
_SUBJECT_LABELS: Final = frozenset({"betreff", "betr", "subject", "objet", "oggetto"})
_REPLY_PREFIXES: Final = frozenset({"re", "aw", "wg", "fw", "fwd", "tr", "r", "rif", "i"})
#: D1-D3 disclaimer cues in view form.
_DISCLAIMER_CUES: Final = (
    "intended solely",
    "intended only",
    "intended recipient",
    "if you have received",
    "if you received",
    "received this e-mail in error",
    "received this message in error",
    "ausschliesslich fur den adressaten",
    "ausschliesslich fur den empfanger",
    "nur fur den adressaten bestimmt",
    "irrtumlich erhalten",
    "nicht der richtige adressat",
    "exclusivement au destinataire",
    "destinataire",
    "par erreur",
    "destinatario",
    "per errore",
)
#: F3: "treat as confidential" is prose, not a marking.
_TREAT_WORDS: Final = frozenset(
    {"behandeln", "behandelt", "treat", "treated", "traiter", "trattare", "trattato"}
)

_DECOR: Final = frozenset(
    " \t&*_-=#|:./\\[](){}<>\"'!+~"
    "\N{EN DASH}\N{EM DASH}\N{MIDDLE DOT}\N{BULLET}"
    "\xab\xbb\N{SINGLE LEFT-POINTING ANGLE QUOTATION MARK}"
    "\N{SINGLE RIGHT-POINTING ANGLE QUOTATION MARK}"
    "\N{DOUBLE LOW-9 QUOTATION MARK}\N{LEFT DOUBLE QUOTATION MARK}"
    "\N{RIGHT DOUBLE QUOTATION MARK}\N{LEFT SINGLE QUOTATION MARK}"
    "\N{RIGHT SINGLE QUOTATION MARK}"
)
_SEPARATORS: Final = frozenset(":-|/\N{EN DASH}\N{EM DASH}")
_GAP_CHARS: Final = frozenset(" \t-&/.+\N{MIDDLE DOT}")
_ANY_CASE_BRACKETS: Final = {"[": "]", "{": "}", "<": ">"}
_CAPS_BRACKETS: Final = {
    "(": ")",
    '"': '"',
    "\xab": "\xbb",  # guillemets
    "\N{SINGLE LEFT-POINTING ANGLE QUOTATION MARK}": (
        "\N{SINGLE RIGHT-POINTING ANGLE QUOTATION MARK}"
    ),
    "\N{DOUBLE LOW-9 QUOTATION MARK}": "\N{LEFT DOUBLE QUOTATION MARK}",
}
_OPENERS: Final = re.compile(
    "[" + re.escape("".join(_ANY_CASE_BRACKETS) + "".join(_CAPS_BRACKETS)) + "]"
)
_LINE_BREAK: Final = re.compile("[\n\r\x0b\x0c\x85\N{LINE SEPARATOR}\N{PARAGRAPH SEPARATOR}]")
_LETTERS: Final = re.compile(r"[^\W\d_]+")
_NON_LETTERS: Final = re.compile(r"[\W\d_]+")

_UPPER: Final = "U"
_LOWER: Final = "L"
_NO_CASE: Final = "-"
_ASCII_CASE: Final = {
    code: _UPPER if chr(code).isupper() else _LOWER if chr(code).islower() else _NO_CASE
    for code in range(128)
}


@dataclass(frozen=True, slots=True)
class _View:
    """Marker view: folded characters, case of the source letter, analysis index."""

    chars: str
    case: str
    index: Sequence[int]


@dataclass(frozen=True, slots=True)
class _Token:
    text: str
    first: int
    last: int


#: Code points of the static folding tables: Latin, Greek, Cyrillic and the other scripts
#: below U+0800, and general punctuation. Other characters are folded on every call: the
#: privacy core keeps no cache keyed by request text (INV-13, threat model LP-20).
_TABLE_CODE_POINTS: Final = (range(0x800), range(0x2000, 0x2070))


def _fold_marker_char(char: str) -> tuple[str, str]:
    base = "".join(
        part for part in unicodedata.normalize("NFKD", char) if not unicodedata.combining(part)
    )
    case = _UPPER if base.isupper() else _LOWER if base.islower() else _NO_CASE
    return base.casefold(), case


#: Static table built from the Unicode data at import, never from a text. Read-only, so a
#: fill-on-miss change cannot turn it into a cache keyed by request text (INV-13).
_MARKER_FOLDS: Final = MappingProxyType(
    {chr(code): _fold_marker_char(chr(code)) for code in itertools.chain(*_TABLE_CODE_POINTS)}
)


def _marker_view(view: str) -> _View:
    if view.isascii():
        return _View(view.lower(), view.translate(_ASCII_CASE), range(len(view)))
    chars: list[str] = []
    cases: list[str] = []
    index: list[int] = []
    for position, char in enumerate(view):
        entry = _MARKER_FOLDS.get(char)
        folded, case = entry if entry is not None else _fold_marker_char(char)
        for part in folded:
            chars.append(part)
            cases.append(case)
            index.append(position)
    return _View("".join(chars), "".join(cases), index)


def find_markers(view: str) -> list[Candidate]:
    """Confidentiality markings in the match view (analysis offsets)."""
    marker_view = _marker_view(view)
    chars = marker_view.chars
    if _ANY_TERM.search(_NON_LETTERS.sub("", chars)) is None:
        return []
    return _MarkerScan(marker_view).run()


class _MarkerScan:
    """Line based scan of one marker view (rules K1-K6, F3-F5, D1-D3)."""

    def __init__(self, view: _View) -> None:
        self.view = view
        self.chars = view.chars
        self.lines = self._lines()
        self.hits: dict[tuple[int, int], Certainty] = {}
        self._disclaimer: dict[int, bool] = {}

    def _lines(self) -> list[tuple[int, int]]:
        lines: list[tuple[int, int]] = []
        start = 0
        for match in _LINE_BREAK.finditer(self.chars):
            lines.append((start, match.start()))
            start = match.end()
        lines.append((start, len(self.chars)))
        return lines

    def run(self) -> list[Candidate]:
        for line, (start, end) in enumerate(self.lines):
            if start >= end:
                continue
            if _ANY_TERM.search(_NON_LETTERS.sub("", self.chars[start:end])) is None:
                continue
            self._scan_line(line, start, end)
        return self._resolved()

    # -- helpers ---------------------------------------------------------------------------

    def _is_disclaimer(self, line: int) -> bool:
        cached = self._disclaimer.get(line)
        if cached is None:
            start, end = self.lines[line]
            text = self.chars[start:end]
            cached = any(cue in text for cue in _DISCLAIMER_CUES)
            self._disclaimer[line] = cached
        return cached

    def _next_nonempty(self, line: int) -> int | None:
        for other in range(line + 1, len(self.lines)):
            start, end = self.lines[other]
            if _LETTERS.search(self.chars, start, min(end, start + _NEXT_LINE_LOOKAHEAD)):
                return other
            if other - line > _NEXT_LINE_DISTANCE:
                return None
        return None

    def _add(self, line: int, first: int, last: int, *, standalone: bool) -> None:
        following = self._next_nonempty(line) if standalone else None
        disclaimer = self._is_disclaimer(line) or (
            following is not None and self._is_disclaimer(following)
        )
        certainty = Certainty.HEURISTIC if disclaimer else Certainty.CONFIRMED
        key = (first, last)
        if self.hits.get(key) is not Certainty.CONFIRMED:
            self.hits[key] = certainty

    def _tokens(self, start: int, end: int) -> list[_Token]:
        chars = self.chars
        raw = [
            _Token(match.group(), match.start(), match.end() - 1)
            for match in _LETTERS.finditer(chars, start, end)
        ]
        tokens: list[_Token] = []
        index = 0
        while index < len(raw):
            if len(raw[index].text) == 1:
                stop = index
                while (
                    stop + 1 < len(raw)
                    and len(raw[stop + 1].text) == 1
                    and raw[stop + 1].first - raw[stop].last == 2
                    and chars[raw[stop].last + 1] in _GAP_CHARS
                ):
                    stop += 1
                if stop - index >= 2:  # N6: at least three spaced letters form one word
                    merged = "".join(token.text for token in raw[index : stop + 1])
                    tokens.append(_Token(merged, raw[index].first, raw[stop].last))
                    index = stop + 1
                    continue
            tokens.append(raw[index])
            index += 1
        return tokens

    def _gap_ok(self, left: _Token, right: _Token) -> bool:
        gap = right.first - left.last - 1
        if not 1 <= gap <= _MAX_TOKEN_GAP:
            return False
        return all(char in _GAP_CHARS for char in self.chars[left.last + 1 : right.first])

    def _match_at(self, tokens: list[_Token], index: int) -> tuple[_Term, int] | None:
        """Longest catalog term starting at token ``index``: (term, index of its last token)."""
        for term in _BY_FIRST.get(tokens[index].text, ()):
            size = len(term.tokens)
            if index + size > len(tokens):
                continue
            if all(tokens[index + q].text == term.tokens[q] for q in range(size)) and all(
                self._gap_ok(tokens[index + q], tokens[index + q + 1]) for q in range(size - 1)
            ):
                return term, index + size - 1
        return None

    def _letters_case(self, tokens: list[_Token], first: int, last: int) -> str:
        chars, case = self.chars, self.view.case
        flags = [
            case[position]
            for token in tokens[first : last + 1]
            for position in range(token.first, token.last + 1)
            if chars[position].isalpha()
        ]
        if all(flag == _UPPER for flag in flags):
            return "upper"
        if flags and flags[0] == _UPPER:
            return "title"
        return "other"

    def _only_decor(self, start: int, end: int) -> bool:
        return all(char in _DECOR for char in self.chars[start:end])

    def _followed_by_separator(self, position: int, end: int, *, allow_bracket: bool) -> bool:
        chars = self.chars
        while position < end and chars[position] in " \t":
            position += 1
        if position >= end:
            return True
        char = chars[position]
        return char in _SEPARATORS or (allow_bracket and char in "])")

    # -- rules -----------------------------------------------------------------------------

    def _scan_line(self, line: int, start: int, end: int) -> None:
        standalone = self._standalone(start, end)
        if standalone is not None:
            self._add(line, standalone[0], standalone[1], standalone=True)
            return
        tokens = self._tokens(start, end)
        if not tokens:
            return
        self._brackets(line, start, end)
        self._subject(line, end, tokens)
        self._line_start(line, start, end, tokens)
        self._caps(line, tokens)
        if self._is_disclaimer(line):
            # D3: an inline term on a disclaimer line (flag in the design, see module doc).
            for index in range(len(tokens)):
                found = self._match_at(tokens, index)
                if found is not None and not found[0].weak:
                    self._add(line, tokens[index].first, tokens[found[1]].last, standalone=False)

    def _standalone(self, start: int, end: int) -> tuple[int, int] | None:
        """K1: the line holds only one term (or label + ``:`` + term) and decoration."""
        chars = self.chars
        letters: list[int] = []
        for position in range(start, end):
            char = chars[position]
            if char.isalpha():
                letters.append(position)
                if len(letters) > _MAX_STANDALONE_LETTERS:
                    return None
            elif char not in _DECOR:
                return None
        if not letters:
            return None
        compact = "".join(chars[position] for position in letters)
        term = _BY_COMPACT.get(compact)
        offset = 0
        if term is None:
            for label in _LABELS:
                rest = compact[len(label) :]
                if compact.startswith(label) and rest in _BY_COMPACT:
                    label_end = letters[len(label) - 1]
                    term_start = letters[len(label)]
                    if ":" in chars[label_end + 1 : term_start]:
                        term, offset = _BY_COMPACT[rest], len(label)
                    break
        if term is None:
            return None
        if (
            term.weak
            and offset == 0
            and not all(self.view.case[position] == _UPPER for position in letters)
        ):
            return None  # K1b: a weak word alone on a line counts in capitals only
        return letters[offset], letters[-1]

    def _brackets(self, line: int, start: int, end: int) -> None:
        """K2 (square, curly, angle: any case) and K3 (round, quotes: capitals only)."""
        chars = self.chars
        position = start
        while position < end:
            opener = _OPENERS.search(chars, position, end)
            if opener is None:
                return
            position = opener.start()
            char = chars[position]
            close = _ANY_CASE_BRACKETS.get(char) or _CAPS_BRACKETS[char]
            inner = position + 1
            limit = min(end, position + 1 + _MAX_BRACKET_WINDOW)
            while inner < limit and chars[inner] != close and chars[inner] != char:
                inner += 1
            if inner < limit and chars[inner] == close:
                self._bracket_content(line, position, inner)
                position = inner + 1
            elif position + 1 < inner < end and chars[inner] == char:
                position = inner
            else:
                position += 1

    def _bracket_content(self, line: int, opening: int, closing: int) -> None:
        chars = self.chars
        content = range(opening + 1, closing)
        letters = [position for position in content if chars[position].isalpha()]
        if not letters:
            return
        if not all(
            chars[position].isalpha() or chars[position] in _GAP_CHARS or chars[position] == ":"
            for position in content
        ):
            return
        if _BY_COMPACT.get("".join(chars[position] for position in letters)) is None:
            return
        caps = all(self.view.case[position] == _UPPER for position in letters)
        if chars[opening] in _ANY_CASE_BRACKETS or caps:
            self._add(line, letters[0], letters[-1], standalone=False)

    def _subject(self, line: int, end: int, tokens: list[_Token]) -> None:
        """K4: subject line, up to five reply prefixes, then a term and a separator."""
        chars = self.chars
        first = tokens[0]
        if first.text not in _SUBJECT_LABELS or ":" not in chars[first.last + 1 : first.last + 3]:
            return
        index = 1
        replies = 0
        while (
            index < len(tokens)
            and replies < _MAX_REPLY_PREFIXES
            and tokens[index].text in _REPLY_PREFIXES
            and ":" in chars[tokens[index].last + 1 : tokens[index].last + 3]
        ):
            index += 1
            replies += 1
        if index >= len(tokens):
            return
        found = self._match_at(tokens, index)
        if found is not None and self._followed_by_separator(
            tokens[found[1]].last + 1, end, allow_bracket=True
        ):
            self._add(line, tokens[index].first, tokens[found[1]].last, standalone=False)

    def _line_start(self, line: int, start: int, end: int, tokens: list[_Token]) -> None:
        """K5: after decoration the line starts with a capitalised term and a separator."""
        if not self._only_decor(start, tokens[0].first):
            return
        found = self._match_at(tokens, 0)
        if found is None:
            return
        term, last = found
        case = self._letters_case(tokens, 0, last)
        if case not in ("upper", "title"):
            return
        if not self._followed_by_separator(tokens[last].last + 1, end, allow_bracket=False):
            return
        if not term.weak or case == "upper" or term.strict:
            self._add(line, tokens[0].first, tokens[last].last, standalone=False)

    def _caps(self, line: int, tokens: list[_Token]) -> None:
        """K6: a non-weak term in capitals inside a sentence, except F3 and F5."""
        case = self.view.case
        shouting = len(tokens) > _MAX_SHOUT_WORDS and all(
            case[position] != _LOWER
            for token in tokens
            for position in range(token.first, token.last + 1)
        )
        if shouting:
            return
        for index in range(len(tokens)):
            found = self._match_at(tokens, index)
            if found is None:
                continue
            term, last = found
            if term.weak or self._letters_case(tokens, index, last) != "upper":
                continue
            if len(tokens[index].text) < _MIN_CAPS_WORD and len(term.tokens) == 1:
                continue
            around = [token.text for token in tokens[max(0, index - 2) : index]]
            around += [token.text for token in tokens[last + 1 : last + 3]]
            if any(word in _TREAT_WORDS for word in around):
                continue
            self._add(line, tokens[index].first, tokens[last].last, standalone=False)

    def _resolved(self) -> list[Candidate]:
        """Longest span wins, then the earlier start (design section 5.4)."""
        kept: list[tuple[int, int, Certainty]] = []
        ordered = sorted(self.hits.items(), key=lambda item: (item[0][0], item[0][0] - item[0][1]))
        for (first, last), certainty in ordered:
            while kept and first <= kept[-1][1]:
                if last - first > kept[-1][1] - kept[-1][0]:
                    kept.pop()
                    continue
                break
            else:
                kept.append((first, last, certainty))
        index = self.view.index
        return [
            Candidate(
                index[first],
                index[last] + 1,
                EntityType.CONFIDENTIAL,
                certainty,
                RECOGNIZER_MARKER,
            )
            for first, last, certainty in kept
        ]


# ------------------------------------------------------------------------------------------
# Tenant terms
# ------------------------------------------------------------------------------------------

#: Folding after case folding: umlauts equal their German transcription (tenant-term-lists).
_KEY_FOLD: Final = {
    "ä": "ae",
    "ö": "oe",
    "ü": "ue",
    "æ": "ae",
    "œ": "oe",
    "ø": "o",
    "đ": "d",
    "ł": "l",
    "ħ": "h",
    "ı": "i",
    "\N{RIGHT SINGLE QUOTATION MARK}": "'",
    "\N{LEFT SINGLE QUOTATION MARK}": "'",
}
#: One separator run (white space, dash, underscore) in the key view.
_KEY_SEPARATOR: Final = "\x1f"
_KEY_RUN: Final = re.compile(r"[^\s\-_]+")
#: Upper bounds that keep the per-call pattern small (the policy schema allows 50 x 64).
MAX_CUSTOM_TERMS: Final = 200
MAX_CUSTOM_TERM_LENGTH: Final = 128
_WORD_BEFORE: Final = r"(?<![^\W_])"
_WORD_AFTER: Final = r"(?![^\W_])"


def _fold_key_char(char: str) -> str:
    parts: list[str] = []
    for folded in char.casefold():
        mapped = _KEY_FOLD.get(folded)
        if mapped is not None:
            parts.append(mapped)
            continue
        for part in unicodedata.normalize("NFD", folded):
            if not unicodedata.category(part).startswith("M"):
                parts.append(_KEY_FOLD.get(part, part))
    return "".join(parts)


#: Static table built from the Unicode data at import, never from a text. Read-only, so a
#: fill-on-miss change cannot turn it into a cache keyed by request text (INV-13).
_KEY_FOLDS: Final = MappingProxyType(
    {chr(code): _fold_key_char(chr(code)) for code in itertools.chain(*_TABLE_CODE_POINTS)}
)


def _key_view(view: str) -> tuple[str, list[int]]:
    """Folded key characters with one separator mark per separator run, plus their indices."""
    parts: list[str] = []
    index: list[int] = []
    for run in _KEY_RUN.finditer(view):
        if parts:
            parts.append(_KEY_SEPARATOR)
            index.append(run.start() - 1)
        text = run.group()
        if text.isascii():
            parts.append(text.lower())
            index.extend(range(run.start(), run.end()))
            continue
        for offset, char in enumerate(text):
            folded = _KEY_FOLDS.get(char)
            if folded is None:
                folded = _fold_key_char(char)
            parts.append(folded)
            index.extend([run.start() + offset] * len(folded))
    return "".join(parts), index


def term_key(term: str) -> str:
    """Comparison key of one tenant term (separators removed). May be empty."""
    key, _ = _key_view(match_view(normalize(term).analysis))
    return key.replace(_KEY_SEPARATOR, "")


class _TrieNode:
    __slots__ = ("children", "terminal")

    def __init__(self) -> None:
        self.children: dict[str, _TrieNode] = {}
        self.terminal = False


def _continuation(node: _TrieNode, char: str) -> str:
    """Regex for what may follow ``char``: longer terms first, the term end last."""
    options = [
        _KEY_SEPARATOR + "?" + re.escape(child) + _continuation(node.children[child], child)
        for child in sorted(node.children)
    ]
    if node.terminal:
        options.append(_WORD_AFTER if char.isalnum() else "")
    if len(options) == 1:
        return options[0]
    return "(?:" + "|".join(options) + ")"


def _term_pattern(keys: Sequence[str]) -> re.Pattern[str]:
    """Trie-shaped pattern: the work per start position is bounded by the term length."""
    root = _TrieNode()
    for key in keys:
        node = root
        for char in key:
            node = node.children.setdefault(char, _TrieNode())
        node.terminal = True
    branches = [
        (_WORD_BEFORE if char.isalnum() else "")
        + re.escape(char)
        + _continuation(root.children[char], char)
        for char in sorted(root.children)
    ]
    # The lookahead reports the longest valid term at every start position (M5).
    return re.compile("(?=(" + "|".join(branches) + "))")


def find_custom_terms(view: str, keys: Sequence[str]) -> list[Candidate]:
    """Tenant terms (keys from ``term_key``); longest span wins, then the earlier start."""
    usable = [key for key in keys if key]
    if not usable or not view:
        return []
    key_text, index = _key_view(view)
    pattern = _term_pattern(usable)
    spans = [(match.start(1), match.end(1)) for match in pattern.finditer(key_text)]
    spans.sort(key=lambda span: (span[0] - span[1], span[0]))
    occupied = bytearray(len(key_text))
    accepted: list[tuple[int, int]] = []
    for start, end in spans:
        if start < end and occupied.find(1, start, end) == -1:
            occupied[start:end] = b"\x01" * (end - start)
            accepted.append((start, end))
    accepted.sort()
    return [
        Candidate(
            index[start],
            index[end - 1] + 1,
            EntityType.CONFIDENTIAL,
            Certainty.CONFIRMED,
            RECOGNIZER_CUSTOM_TERM,
        )
        for start, end in accepted
    ]
