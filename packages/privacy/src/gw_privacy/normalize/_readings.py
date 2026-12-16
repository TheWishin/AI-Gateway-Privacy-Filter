"""Readings of a text with separators (ADR-015 N2, threat LT-08).

A separator (``SEPARATOR_RANGES``: control characters other than tab, line feed and carriage
return, Hangul fillers) can stand for nothing (hidden inside a word or value), for a blank (a
keyword glued to its value) or, if it is white space (vertical tab, form feed, U+001C-001F,
NEL), for a line or record break. The text does not say which, and an attacker can give each
separator a different role. ``readings`` therefore returns several variants of a text. Every
variant has the length of the text, so its offsets are offsets of the original. Each maximal
run of invisible characters that holds a separator (a site) plays one role per variant. Next
to a blank, a line break or the end of the text, an invisible separator can neither glue nor
split anything; there it is always removed.

- ``TEXT``, the text itself: invisible separators are removed by the analysis view, white
  space separators stay line breaks (the reading before ADR-015 N2 was extended);
- ``JOINED``: every site joined (removed);
- ``BLANK``: every site read as a blank;
- ``CASE``: a site is joined where letters or digits meet across it without a step from a
  lower-case to an upper-case letter (``Pass|wort``, ``AKIA|Q3VX``), otherwise split (an
  invisible separator becomes a blank, a white space separator stays a break);
- ``PERIODIC``, only with two or more sites between letters or digits: eight patterns that
  join or split the k-th such site by bit ``k mod 3`` of the pattern, so that every combination
  for any three consecutive such sites is read once, whatever their case (``Pass|Wort`` joined,
  ``lautet|sommer`` split). The other sites keep their ``CASE`` role. Only if the lines around
  these sites hold at most ``PERIODIC_BUDGET`` characters and the excerpts of all further
  readings together fit into ``SCAN_BUDGET`` (bounded cost); otherwise only ``CASE`` handles
  mixed roles.

Variants with the same text are read once. A finding of a later variant that spans a white
space separator which the variant joined or read as a blank is filtered by the caller
(``Reading.joined_breaks``, ``Reading.separating_breaks``): the original shows a line break
there. Callers scan a later variant only around the sites it changed (``Reading.parts``):
elsewhere it equals the text itself. ``ScanBudget`` decides whether a ``PERIODIC`` reading is
scanned again in whole when a finding reaches the edge of such an excerpt.
"""

from __future__ import annotations

import bisect
import re
from collections.abc import Hashable, Iterable
from dataclasses import dataclass, field, replace
from enum import IntEnum
from typing import Final, NamedTuple

from gw_privacy.normalize._chars import (
    INVISIBLE_RUN_PATTERN,
    is_separator,
    is_space_separator,
)

__all__ = [
    "BLANK",
    "CASE",
    "JOINED",
    "PERIODIC",
    "PERIODIC_BUDGET",
    "SCAN_BUDGET",
    "TEXT",
    "Excerpt",
    "Reading",
    "ScanBudget",
    "SpanIndex",
    "readings",
]

TEXT: Final = "text"
JOINED: Final = "joined"
BLANK: Final = "blank"
CASE: Final = "case"
PERIODIC: Final = "periodic"

#: Replaces a joined white space separator: an invisible separator that the view removes.
_JOINED_SPACE: Final = "\x01"
#: Consecutive sites whose join and split combinations the periodic patterns cover completely.
_PERIOD: Final = 3
#: Most characters of excerpts (or of a text) that one periodic reading scans.
PERIODIC_BUDGET: Final = 16_384
#: Most characters that the further readings of a text scan together (their parts, or whole
#: readings): three scans of a text at the body limit of 64 KiB. ``JOINED``, ``BLANK`` and
#: ``CASE`` are always scanned, with a rescan if needed; ``PERIODIC`` readings exist only if
#: their parts fit into this budget beside the others, and are rescanned only within it, so
#: that the cost of a scan stays bounded whatever the separators.
SCAN_BUDGET: Final = 3 * 65_536
#: Lines around a changed site whose findings an excerpt reports (``Excerpt.core_*``) and lines
#: of context around them. Recognizers look at most one line back (closing, keyword) and three
#: lines ahead (value on the next line, disclaimer after a marker).
_CORE_LINES: Final = 2
_CONTEXT_LINES: Final = 4
_LINE_FEED: Final = re.compile("\n")
_ONLY_PERIODIC: Final = frozenset({PERIODIC})


class _Role(IntEnum):
    JOIN = 0  # every separator removed
    SPLIT = 1  # invisible separators read as blanks, white space ones kept
    BLANK = 2  # every separator read as a blank


@dataclass(frozen=True, slots=True)
class Excerpt:
    """Part ``[start, end)`` of a reading to scan; only findings that overlap
    ``[core_start, core_end)`` count. Both are whole lines of the text."""

    start: int
    end: int
    core_start: int
    core_end: int

    def reports(self, start: int, end: int) -> bool:
        """True if a finding at ``[start, end)`` (original offsets) belongs to this excerpt."""
        return start < self.core_end and self.core_start < end

    def touches_edge(self, start: int, end: int, size: int) -> bool:
        """True if a finding reaches a cut of the excerpt: it may continue outside."""
        return (start <= self.start and self.start > 0) or (end >= self.end and self.end < size)


@dataclass(frozen=True, slots=True)
class Reading:
    """One reading of a text, as long as the text: its offsets are original offsets."""

    text: str
    #: How the sites are read (``TEXT``, ``JOINED``, ``BLANK``, ``CASE``, ``PERIODIC``); several
    #: kinds if they give the same text.
    kinds: frozenset[str] = frozenset({TEXT})
    #: Sorted original indices of white space separators that this reading joins or reads as a
    #: blank: line or record breaks of the original that a value found here may span.
    joined_breaks: tuple[int, ...] = ()
    #: The ``joined_breaks`` across which no word continues: not between two letters or digits,
    #: or at a step from a lower-case to an upper-case letter (``Meier|Seite``). A break inside
    #: a word (``Mu|ster``) hides a part of it rather than ending it.
    separating_breaks: tuple[int, ...] = ()
    #: Sorted spans of the sites at which this reading differs from the text (for ``PERIODIC``:
    #: from the ``CASE`` reading, which covers the rest); elsewhere it reads the same.
    changed: tuple[tuple[int, int], ...] = ()
    #: False if this reading changes nothing but removing white space separators: it can then
    #: show no value with a fixed format that the text itself does not show, because a value
    #: that spans a joined break is dropped and joining elsewhere only removes boundaries.
    shows_values: bool = True
    #: The parts of this reading that can hold findings the text itself (or, for ``PERIODIC``,
    #: the ``CASE`` reading) does not have: the lines around the ``changed`` sites, with
    #: context. ``None`` if the whole reading is scanned: always for the text itself, and when
    #: the parts would make up more than half of the text (long lines).
    parts: tuple[Excerpt, ...] | None = field(default=None, compare=False, repr=False)

    def spans_joined_break(self, start: int, end: int) -> bool:
        """True if ``[start, end)`` holds one of the ``joined_breaks``."""
        return _holds(self.joined_breaks, start, end)

    def spans_separating_break(self, start: int, end: int) -> bool:
        """True if ``[start, end)`` holds one of the ``separating_breaks``."""
        return _holds(self.separating_breaks, start, end)

    def scan_size(self) -> int:
        """Characters that a scan of this reading reads: its ``parts`` or the whole text."""
        if self.parts is None:
            return len(self.text)
        return sum(part.end - part.start for part in self.parts)


class ScanBudget:
    """What the further readings of one text may still scan (``SCAN_BUDGET``). Each of them is
    scanned once in its ``parts`` (or whole): ``readings`` adds ``PERIODIC`` readings only if
    their parts fit into the budget beside those of the others. A rescan of a whole reading, after
    a finding at the edge of a part, is always covered for ``JOINED``, ``BLANK`` and ``CASE``, and
    for a reading that is only ``PERIODIC`` only if the budget still holds it beside the parts
    of the periodic readings that are not scanned yet."""

    __slots__ = ("_left", "_reserved")

    def __init__(self, variants: Iterable[Reading]) -> None:
        self._left = SCAN_BUDGET
        self._reserved = sum(
            reading.scan_size() for reading in variants if reading.kinds == _ONLY_PERIODIC
        )

    def start(self, reading: Reading) -> bool:
        """Spend the first scan of ``reading``; True if a rescan of it would be covered."""
        size = reading.scan_size()
        self._left -= size
        if reading.kinds == _ONLY_PERIODIC:
            self._reserved -= size
            return len(reading.text) <= self._left - self._reserved
        return True

    def rescan(self, reading: Reading) -> None:
        """Spend a rescan of the whole ``reading`` (after ``start`` returned True)."""
        self._left -= len(reading.text)


def _holds(positions: tuple[int, ...], start: int, end: int) -> bool:
    index = bisect.bisect_left(positions, start)
    return index < len(positions) and positions[index] < end


class SpanIndex:
    """Half-open spans by key (entity type), for overlap queries in O(log n)."""

    def __init__(self, spans: Iterable[tuple[Hashable, int, int]]) -> None:
        grouped: dict[Hashable, list[tuple[int, int]]] = {}
        for key, start, end in spans:
            grouped.setdefault(key, []).append((start, end))
        self._starts: dict[Hashable, list[int]] = {}
        self._reach: dict[Hashable, list[int]] = {}  # largest end among the first i + 1 spans
        for key, items in grouped.items():
            items.sort()
            reach: list[int] = []
            for _, end in items:
                reach.append(max(end, reach[-1]) if reach else end)
            self._starts[key] = [start for start, _ in items]
            self._reach[key] = reach

    def overlaps(self, key: Hashable, start: int, end: int) -> bool:
        """True if a span with ``key`` overlaps ``[start, end)``."""
        starts = self._starts.get(key)
        if not starts:
            return False
        count = bisect.bisect_left(starts, end)  # spans that start before ``end``
        return count > 0 and self._reach[key][count - 1] > start


class _Site(NamedTuple):
    start: int
    end: int
    run: str  # the invisible characters of the site
    joins: bool  # letters or digits meet across the site without a lower-to-upper case step
    ambiguous: bool  # lies between two letters or digits
    loose: bool  # next to white space or the end of the text


class _Form(NamedTuple):
    """How a run of invisible characters reads in one role."""

    text: str
    breaks: tuple[int, ...]  # offsets in the run of the white space separators it changes
    splits_invisible: bool  # an invisible separator reads as a blank


@dataclass(frozen=True, slots=True)
class _Layout:
    """The sites of a text and what stays the same in all of its readings."""

    text: str
    sites: list[_Site]
    forms: list[tuple[_Form, ...]]  # per site, how it reads in each role (indexed by role)
    gaps: list[str]  # the text before, between and after the sites
    line_starts: tuple[int, ...]


def readings(text: str, *, periodic: bool = True) -> tuple[Reading, ...]:
    """The readings of ``text``; the first one is ``text`` itself (see module docstring).
    Without ``periodic``, the ``PERIODIC`` readings are left out."""
    sites = _sites(text)
    if not sites:
        return (Reading(text),)
    layout = _Layout(
        text=text,
        sites=sites,
        forms=_site_forms(sites),
        gaps=_gaps(text, sites),
        line_starts=_line_starts(text),
    )
    case_aware = [_Role.JOIN if site.joins else _Role.SPLIT for site in sites]
    result = [Reading(text)]
    position = {text: 0}
    for kind, roles in (
        (JOINED, [_Role.JOIN] * len(sites)),
        (BLANK, [_Role.BLANK] * len(sites)),
        (CASE, case_aware),
    ):
        _add(result, position, _apply(layout, roles, kind=kind, base=None))
    ambiguous = [index for index, site in enumerate(sites) if site.ambiguous]
    if periodic and _periodic_fits(layout, ambiguous, result):
        for pattern in range(2**_PERIOD):
            roles = list(case_aware)
            for rank, index in enumerate(ambiguous):
                split = pattern >> (rank % _PERIOD) & 1
                roles[index] = _Role.SPLIT if split else _Role.JOIN
            _add(result, position, _apply(layout, roles, kind=PERIODIC, base=case_aware))
    return tuple(result)


def _add(result: list[Reading], position: dict[str, int], reading: Reading) -> None:
    """Append ``reading``, or merge its kinds into the earlier reading with the same text."""
    known = position.get(reading.text)
    if known is None:
        position[reading.text] = len(result)
        result.append(reading)
        return
    merged = result[known]
    result[known] = replace(
        merged,
        kinds=merged.kinds | reading.kinds,
        shows_values=merged.shows_values or reading.shows_values,
    )


def _periodic_fits(layout: _Layout, ambiguous: list[int], result: list[Reading]) -> bool:
    """True if each periodic reading stays within ``PERIODIC_BUDGET`` and all of them, with
    the readings in ``result``, within ``SCAN_BUDGET``."""
    if len(ambiguous) < 2:
        return False
    size = _periodic_size(layout, [layout.sites[index] for index in ambiguous])
    spent = sum(reading.scan_size() for reading in result[1:])
    return size <= PERIODIC_BUDGET and spent + 2**_PERIOD * size <= SCAN_BUDGET


def _line_starts(text: str) -> tuple[int, ...]:
    return (0, *(match.end() for match in _LINE_FEED.finditer(text)))


def _periodic_size(layout: _Layout, sites: list[_Site]) -> int:
    """Characters that a periodic reading scans at most: the lines around ``sites``."""
    size = len(layout.text)
    if size <= PERIODIC_BUDGET:
        return size
    parts = _excerpts(layout, tuple((site.start, site.end) for site in sites))
    return size if parts is None else sum(part.end - part.start for part in parts)


def _excerpts(layout: _Layout, changed: tuple[tuple[int, int], ...]) -> tuple[Excerpt, ...] | None:
    """Excerpts around ``changed``; ``None`` as soon as they hold more than half of the text."""
    text, line_starts = layout.text, layout.line_starts
    limit = len(text) // 2
    last_line = len(line_starts) - 1

    def offset(line: int) -> int:
        return len(text) if line > last_line else line_starts[max(line, 0)]

    parts: list[Excerpt] = []
    done = 0  # characters of the finished parts
    current: list[int] = []  # start, end, core start and core end of the open part
    covered = 0  # end of the last line with a site so far: a site before it changes nothing
    for start, end in changed:
        if end <= covered:
            continue
        first = bisect.bisect_right(line_starts, start) - 1
        last = bisect.bisect_right(line_starts, end - 1) - 1
        covered = offset(last + 1)
        part_end = offset(last + _CORE_LINES + _CONTEXT_LINES + 1)
        core_end = offset(last + _CORE_LINES + 1)
        part_start = offset(first - _CORE_LINES - _CONTEXT_LINES)
        if current and part_start <= current[1]:
            current[1] = max(current[1], part_end)
            current[3] = max(current[3], core_end)
        else:
            if current:
                parts.append(Excerpt(*current))
                done += current[1] - current[0]
            current = [part_start, part_end, offset(first - _CORE_LINES), core_end]
        if done + current[1] - current[0] > limit:
            return None
    if current:
        parts.append(Excerpt(*current))
    return tuple(parts)


def _sites(text: str) -> list[_Site]:
    sites: list[_Site] = []
    size = len(text)
    for match in INVISIBLE_RUN_PATTERN.finditer(text):
        run = match.group()
        if not (is_separator(run) if len(run) == 1 else any(map(is_separator, run))):
            continue
        start, end = match.span()
        # The run is maximal: its neighbours are visible characters (or the text ends).
        before = text[start - 1] if start > 0 else " "
        after = text[end] if end < size else " "
        between_words = before.isalnum() and after.isalnum()
        joins = between_words and not (before.islower() and after.isupper())
        loose = before.isspace() or after.isspace()
        sites.append(_Site(start, end, run, joins, between_words, loose))
    return sites


def _gaps(text: str, sites: list[_Site]) -> list[str]:
    """The text before the first site, between consecutive sites and after the last one."""
    ends = [0, *(site.end for site in sites)]
    starts = [*(site.start for site in sites), len(text)]
    return [text[end:start] for end, start in zip(ends, starts, strict=True)]


def _site_forms(sites: list[_Site]) -> list[tuple[_Form, ...]]:
    """For each site, how it reads in each role (indexed by ``_Role``)."""
    known: dict[tuple[str, bool], tuple[_Form, ...]] = {}
    forms: list[tuple[_Form, ...]] = []
    for site in sites:
        key = (site.run, site.loose)
        found = known.get(key)
        if found is None:
            found = known[key] = tuple(_form(site.run, role, site.loose) for role in _Role)
        forms.append(found)
    return forms


def _form(run: str, role: _Role, loose: bool) -> _Form:
    """How ``run`` (the invisible characters of a site) reads in ``role``."""
    read = "".join(_replacement(char, role, loose) for char in run)
    breaks: list[int] = []
    splits_invisible = False
    for offset, (char, replaced) in enumerate(zip(run, read, strict=True)):
        if replaced == char:
            continue
        if is_space_separator(char):
            breaks.append(offset)
        else:
            splits_invisible = True
    return _Form(read, tuple(breaks), splits_invisible)


def _apply(layout: _Layout, roles: list[_Role], *, kind: str, base: list[_Role] | None) -> Reading:
    """The reading with ``roles``; ``changed`` relative to the reading with ``base`` roles (the
    text itself if ``None``)."""
    sites, forms = layout.sites, layout.forms
    chosen = [site_forms[role] for site_forms, role in zip(forms, roles, strict=True)]
    pieces = [""] * (2 * len(sites) + 1)
    pieces[0::2] = layout.gaps
    pieces[1::2] = [form.text for form in chosen]
    reading = "".join(pieces)
    if len(reading) != len(layout.text):
        raise ValueError("READING_LENGTH")
    if base is None:
        references = [site.run for site in sites]
    else:
        references = [site_forms[role].text for site_forms, role in zip(forms, base, strict=True)]
    changed = tuple(
        (site.start, site.end)
        for site, form, reference in zip(sites, chosen, references, strict=True)
        if form.text != reference
    )
    breaking = [(site, form) for site, form in zip(sites, chosen, strict=True) if form.breaks]
    return Reading(
        text=reading,
        kinds=frozenset({kind}),
        joined_breaks=tuple(
            site.start + offset for site, form in breaking for offset in form.breaks
        ),
        separating_breaks=tuple(
            site.start + offset
            for site, form in breaking
            if not site.joins
            for offset in form.breaks
        ),
        changed=changed,
        shows_values=kind == BLANK or any(form.splits_invisible for form in chosen),
        parts=_excerpts(layout, changed),
    )


def _replacement(char: str, role: _Role, loose: bool) -> str:
    if not is_separator(char):
        return char  # removable characters other than separators stay (the view removes them)
    if not is_space_separator(char):
        # Invisible: removed when joined, and always next to white space (nothing to glue).
        return char if role is _Role.JOIN or loose else " "
    if role is _Role.JOIN:
        return _JOINED_SPACE
    return " " if role is _Role.BLANK else char  # SPLIT keeps the break
