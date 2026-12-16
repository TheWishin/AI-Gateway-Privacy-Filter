"""Deterministic rule scanner (ticket D1-03, owner: team B).

Frozen signature (D1-02). D1-03 replaces the body and may add private modules in this package.
"""

from __future__ import annotations

import bisect
import unicodedata
from collections.abc import Iterable, Sequence
from typing import Final

from gw_privacy.normalize import CONTENT_REFUSALS, NormalizationError, NormalizedText, normalize
from gw_privacy.normalize._chars import is_removable
from gw_privacy.normalize._readings import Excerpt, Reading, ScanBudget, SpanIndex, readings
from gw_privacy.rules._chains import find_chain_candidates
from gw_privacy.rules._common import Candidate, match_view
from gw_privacy.rules._contact import find_ch_phones, find_emails, find_international_phones
from gw_privacy.rules._markers import (
    MAX_CUSTOM_TERM_LENGTH,
    MAX_CUSTOM_TERMS,
    find_custom_terms,
    find_markers,
    term_key,
)
from gw_privacy.rules._network import find_ip_addresses
from gw_privacy.rules._numbers import find_ahv, find_ibans, find_payment_cards
from gw_privacy.rules._secrets import find_secrets
from gw_privacy.types import (
    PLACEHOLDER_LABEL,
    PLACEHOLDER_PATTERN,
    REDACTED_TOKEN,
    Certainty,
    EntityType,
    Finding,
    Source,
)

__all__ = ["NotAnalyzableError", "ScanError", "scan"]

#: A phone match inside these is a digit group of the stronger number, not a phone number.
_PHONE_YIELDS_TO = frozenset({EntityType.IBAN, EntityType.CH_AHV})
#: No second match on digit runs that already are an IBAN, AHV number or phone number.
_CARD_YIELDS_TO = frozenset({EntityType.IBAN, EntityType.CH_AHV, EntityType.PHONE})
#: Type labels the gateway issues (``[EMAIL_1]``). A token of the placeholder grammar with any
#: other label was never issued, so it is scanned like ordinary text: ``[<IBAN>_1]`` must not
#: carry a value past the scan or the egress recheck.
_ISSUED_LABELS: Final = frozenset(PLACEHOLDER_LABEL.values())
#: Values with a fixed format. A line or record break ends them (ADR-015 N2): a match of a
#: further reading that spans a white space separator this reading joined is not a value.
_STRUCTURED: Final = frozenset(
    {
        EntityType.EMAIL,
        EntityType.PHONE,
        EntityType.IBAN,
        EntityType.CH_AHV,
        EntityType.PAYMENT_CARD,
        EntityType.IP_ADDRESS,
    }
)


class ScanError(Exception):
    """Scan could not complete. Carries a stable code only; callers block."""

    def __init__(self, code: str = "SCAN_FAILED") -> None:
        super().__init__(code)
        self.code = code


class NotAnalyzableError(ScanError):
    """The content itself cannot be analysed (``CONTENT_REFUSALS``: blocked characters such as
    tag characters outside flag emoji or variation selectors that can carry hidden bytes, too
    long, crafted sequences). A policy decision, not a fault: callers block with reason
    ``NOT_ANALYZABLE`` (ADR-015 E6) instead of reporting the check as unavailable."""


def scan(text: str, *, custom_terms: Sequence[str] = ()) -> list[Finding]:
    """Scan ``text`` with all D1 recognizers.

    Recognizers: e-mail, phone (CH and international), IBAN (MOD-97), AHV13 (756, EAN-13),
    payment card (Luhn), secret and token formats by known prefixes, IPv4/IPv6,
    confidentiality markers and ``custom_terms`` (case-insensitive, word bounded).

    Returns findings with ``source=RULE`` and offsets into ``text`` (original, code points,
    half-open), sorted by ``(start, end)``. Overlapping findings are allowed; overlap
    resolution is done by ``gw_privacy.resolve``. A look-alike with an invalid check digit is a
    finding with ``certainty=HEURISTIC`` (ST-RULE-11). Placeholders matching
    ``PLACEHOLDER_PATTERN`` are never findings, not even in part, if they are ``[REDACTED]`` or
    carry a type label of ``PLACEHOLDER_LABEL`` (``[EMAIL_1]``). Other tokens of the grammar
    were never issued and are scanned like ordinary text (``[<IBAN>_1]`` is an IBAN finding).

    A text with separators (control characters other than tab, line feed and carriage return,
    Hangul fillers) is scanned in several readings (``gw_privacy.normalize._readings``,
    ADR-015 N2): the text itself, which keeps the findings of the analysis view before N2 was
    extended, and variants in which the separators are joined, read as blanks or both, so that
    a separator can neither split nor glue a keyword or a value. All findings of the text
    itself are kept. The original shows a line or record break at a white space separator
    (vertical tab, form feed, U+001C-001F, NEL), which ends a value. A finding of a variant is
    therefore dropped if it is a value with a fixed format and spans such a separator that the
    variant joined or read as a blank, or if it spans such a separator across which no word
    continues and the text itself already has a finding of the same type there. A variant is
    scanned only in the lines around the separators it changed, unless they make up most of
    the text or a finding reaches the edge of such an excerpt. The periodic variants, which
    read mixed roles beyond the case of the letters, exist only if their excerpts fit into a
    fixed budget (``SCAN_BUDGET``) and are scanned again in whole only within it; beyond it,
    the findings of their excerpts count, the cut ones included. So the cost of a scan stays
    bounded.

    Raises ``NotAnalyzableError`` if the content cannot be analysed (``CONTENT_REFUSALS``) and
    ``ScanError`` if the analysis view cannot be mapped back (ST-RULE-03) or the scan fails.
    """
    code: str
    try:
        return _scan(text, custom_terms)
    except ScanError as error:
        code = error.code
    except NormalizationError as error:
        code = error.code
    except Exception:  # noqa: BLE001 - fail closed: any defect blocks, never with content
        code = "SCAN_FAILED"
    # Raised outside the handlers: no chained exception that could carry text.
    if code in CONTENT_REFUSALS:
        raise NotAnalyzableError(code)
    raise ScanError(code)


def _scan(text: str, custom_terms: Sequence[str]) -> list[Finding]:
    keys = _custom_term_keys(custom_terms)
    normalized = normalize(text)  # first: refuses invalid input and blocked characters
    placeholders = _placeholder_spans(text)
    first, *variants = readings(text)
    findings = _reading_findings(normalized, first.text, text, keys, placeholders)
    if variants:
        first_findings = SpanIndex((item.entity, item.start, item.end) for item in findings)
        budget = ScanBudget(variants)
        for reading in variants:
            found = _variant_findings(reading, text, keys, placeholders, budget)
            findings |= {
                finding for finding in found if not _ends_at_break(finding, reading, first_findings)
            }
    return sorted(
        findings,
        key=lambda item: (item.start, item.end, item.entity.value, item.recognizer, item.certainty),
    )


def _variant_findings(
    reading: Reading,
    text: str,
    keys: Sequence[str],
    placeholders: list[tuple[int, int]],
    budget: ScanBudget,
) -> set[Finding]:
    """Findings of a further reading; it has the length of ``text``, so its offsets are
    original offsets. If a finding reaches the edge of an excerpt and the scan budget does not
    cover a rescan of the whole reading, the findings of the excerpts count as they are."""
    rescan = budget.start(reading)
    parts = reading.parts
    if parts is not None:
        found = _excerpt_findings(reading, parts, text, keys, placeholders, cut=not rescan)
        if found is not None:
            return found
        budget.rescan(reading)
    return _reading_findings(
        normalize(reading.text),
        reading.text,
        text,
        keys,
        placeholders,
        values=reading.shows_values,
    )


def _excerpt_findings(
    reading: Reading,
    parts: tuple[Excerpt, ...],
    text: str,
    keys: Sequence[str],
    placeholders: list[tuple[int, int]],
    *,
    cut: bool = False,
) -> set[Finding] | None:
    """Findings of ``reading`` in its excerpts; ``None`` if one may continue outside them,
    unless ``cut``: then such a finding counts as the excerpt shows it (fail closed)."""
    found: set[Finding] = set()
    for part in parts:
        excerpt = reading.text[part.start : part.end]
        for finding in _reading_findings(
            normalize(excerpt),
            excerpt,
            text,
            keys,
            placeholders,
            offset=part.start,
            values=reading.shows_values,
        ):
            if not part.reports(finding.start, finding.end):
                continue
            if not cut and part.touches_edge(finding.start, finding.end, len(text)):
                return None
            found.add(finding)
    return found


def _ends_at_break(finding: Finding, reading: Reading, first: SpanIndex) -> bool:
    """True if a finding of a further reading runs over a line break of the original that the
    reading joined (see ``scan``)."""
    if finding.entity in _STRUCTURED:
        return reading.spans_joined_break(finding.start, finding.end)
    return reading.spans_separating_break(finding.start, finding.end) and first.overlaps(
        finding.entity, finding.start, finding.end
    )


def _reading_findings(
    normalized: NormalizedText,
    reading: str,
    text: str,
    keys: Sequence[str],
    placeholders: list[tuple[int, int]],
    *,
    offset: int = 0,
    values: bool = True,
) -> set[Finding]:
    """Findings of one reading of ``text`` or of an excerpt of it that starts at ``offset``;
    ``normalized`` is the analysis view of ``reading`` (the reading or the excerpt). Without
    ``values`` only the recognizers of secrets, markers and terms run (``Reading.shows_values``).
    """
    view = match_view(normalized.analysis)
    if len(view) != len(normalized.analysis):
        raise ScanError("MAPPING_INCONSISTENT")
    candidates = [
        *find_secrets(view),
        *find_markers(view),
        *find_custom_terms(view, keys),
    ]
    if values:
        candidates += [
            *find_emails(view),
            *find_ch_phones(view),
            *find_international_phones(view),
            *find_ibans(view),
            *find_ahv(view),
            *find_payment_cards(view),
            *find_chain_candidates(view),
            *find_ip_addresses(view),
        ]
    candidates = _without_double_matches(candidates, len(view))
    findings: set[Finding] = set()
    for candidate in candidates:
        start, end = _to_original(normalized, reading, candidate)
        for piece_start, piece_end in _outside(start + offset, end + offset, placeholders, text):
            findings.add(
                Finding(
                    entity=candidate.entity,
                    start=piece_start,
                    end=piece_end,
                    source=Source.RULE,
                    certainty=candidate.certainty,
                    recognizer=candidate.recognizer,
                )
            )
    return findings


def _placeholder_spans(text: str) -> list[tuple[int, int]]:
    """Spans of ``[REDACTED]`` and of placeholders with an issued type label, in text order."""
    spans: list[tuple[int, int]] = []
    for match in PLACEHOLDER_PATTERN.finditer(text):
        label = match.group(1).rpartition("_")[0]
        if match.group() == REDACTED_TOKEN or label in _ISSUED_LABELS:
            spans.append(match.span())
    return spans


def _custom_term_keys(custom_terms: Sequence[str]) -> list[str]:
    terms: object = custom_terms
    if isinstance(terms, str) or not isinstance(terms, Sequence):
        raise ScanError("INVALID_CUSTOM_TERMS")
    if len(terms) > MAX_CUSTOM_TERMS:
        raise ScanError("CUSTOM_TERMS_LIMIT")
    keys: list[str] = []
    for term in terms:
        if not isinstance(term, str):
            raise ScanError("INVALID_CUSTOM_TERMS")
        if len(term) > MAX_CUSTOM_TERM_LENGTH:
            raise ScanError("CUSTOM_TERMS_LIMIT")
        key: str | None
        try:
            key = term_key(term)
        except NormalizationError:
            key = None
        if key is None:
            raise ScanError("INVALID_CUSTOM_TERMS")
        if key:
            keys.append(key)
    return keys


def _without_double_matches(candidates: list[Candidate], size: int) -> list[Candidate]:
    """Drop phone matches on IBAN/AHV digits, nested phone matches and card matches on
    digit runs that already are an IBAN, AHV or phone number. Linear in ``size``."""
    strong = _coverage(size, (item for item in candidates if item.entity in _PHONE_YIELDS_TO))
    phones = sorted(
        (item for item in candidates if item.entity is EntityType.PHONE),
        key=lambda item: (item.start, -item.end),
    )
    kept_phones: list[Candidate] = []
    reach = -1
    for phone in phones:
        if phone.end <= reach:
            continue  # inside (or equal to) an earlier phone match
        reach = phone.end
        if strong.find(1, phone.start, phone.end) == -1:
            kept_phones.append(phone)
    blocked = _coverage(size, kept_phones, base=strong)
    valid_ibans = [
        item
        for item in candidates
        if item.entity is EntityType.IBAN and item.certainty is Certainty.CONFIRMED
    ]
    result = [
        item
        for item in candidates
        if item.entity is not EntityType.PHONE
        and not (
            item.entity is EntityType.PAYMENT_CARD and blocked.find(1, item.start, item.end) != -1
        )
        and not (
            # An AHV-like digit group inside a valid IBAN is part of the account number.
            item.entity is EntityType.CH_AHV and any(_contains(iban, item) for iban in valid_ibans)
        )
    ]
    return result + kept_phones


def _contains(outer: Candidate, inner: Candidate) -> bool:
    return outer.start <= inner.start and inner.end <= outer.end and outer != inner


def _coverage(size: int, items: Iterable[Candidate], base: bytearray | None = None) -> bytearray:
    covered = bytearray(size) if base is None else bytearray(base)
    for item in items:
        covered[item.start : item.end] = b"\x01" * (item.end - item.start)
    return covered


def _to_original(normalized: NormalizedText, reading: str, candidate: Candidate) -> tuple[int, int]:
    start, end = normalized.to_original(candidate.start, candidate.end)
    # The mapped end may include characters after the match that the view of this reading
    # removed: trim them.
    while end - 1 > start and is_removable(reading[end - 1]):
        end -= 1
    if not 0 <= start < end <= len(reading):
        raise ScanError("MAPPING_INCONSISTENT")
    return start, end


def _outside(
    start: int, end: int, placeholders: list[tuple[int, int]], text: str
) -> list[tuple[int, int]]:
    """Parts of ``[start, end)`` outside placeholders. A finding without a placeholder inside
    stays whole; of a cut finding only the parts that still hold a letter or digit remain.

    Letters and digits are judged on the NFKC form: circled and squared letters (``So``) are
    letters in the analysis view, where the recognizers found them. ``placeholders`` are sorted
    and disjoint (``finditer`` order).
    """
    first = bisect.bisect_right(placeholders, (start, len(text) + 1)) - 1
    pieces: list[tuple[int, int]] = []
    cursor = start
    for placeholder_start, placeholder_end in placeholders[max(first, 0) :]:
        if placeholder_start >= end:
            break
        if placeholder_end <= cursor:
            continue
        if cursor < placeholder_start:
            pieces.append((cursor, placeholder_start))
        cursor = max(cursor, placeholder_end)
    if cursor < end:
        pieces.append((cursor, end))
    if pieces == [(start, end)]:
        return pieces
    return [
        (piece_start, piece_end)
        for piece_start, piece_end in pieces
        if any(
            char.isalnum() for char in unicodedata.normalize("NFKC", text[piece_start:piece_end])
        )
    ]
