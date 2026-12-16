"""Character tables of the normalizer (Unicode data of the running Python, 15.0 for 3.12)."""

from __future__ import annotations

import re
import unicodedata
from typing import Final

#: Format characters (general category Cf), as of Unicode 15.0. A unit test compares this
#: table with ``unicodedata`` so that a Unicode upgrade cannot silently shrink it.
FORMAT_RANGES: Final[tuple[tuple[int, int], ...]] = (
    (0x00AD, 0x00AD),  # soft hyphen
    (0x0600, 0x0605),
    (0x061C, 0x061C),  # Arabic letter mark
    (0x06DD, 0x06DD),
    (0x070F, 0x070F),
    (0x0890, 0x0891),
    (0x08E2, 0x08E2),
    (0x180E, 0x180E),  # Mongolian vowel separator
    (0x200B, 0x200F),  # zero-width space, non-joiner, joiner, LRM, RLM
    (0x202A, 0x202E),  # bidi embeddings and overrides
    (0x2060, 0x2064),  # word joiner, invisible operators
    (0x2066, 0x206F),  # bidi isolates, deprecated format characters
    (0xFEFF, 0xFEFF),  # byte order mark, zero-width no-break space
    (0xFFF9, 0xFFFB),  # interlinear annotation
    (0x110BD, 0x110BD),
    (0x110CD, 0x110CD),
    (0x13430, 0x1343F),
    (0x1BCA0, 0x1BCA3),
    (0x1D173, 0x1D17A),
    (0xE0001, 0xE0001),  # language tag
    (0xE0020, 0xE007F),  # tag characters (invisible ASCII)
)

#: Invisible characters that can stand for a blank: the C0 and C1 control characters other than
#: tab, line feed and carriage return (also DEL, NEL, vertical tab, form feed and the
#: information separators U+001C-001F), and the Hangul fillers, which many fonts draw as an
#: empty glyph with a width. The analysis view removes them like every invisible character, so
#: they cannot split a keyword or a value; the rule scanner also reads the text with each of them
#: as a blank (``blank_reading``), so they cannot glue a keyword to its value either.
SEPARATOR_RANGES: Final[tuple[tuple[int, int], ...]] = (
    (0x0000, 0x0008),
    (0x000B, 0x000C),
    (0x000E, 0x001F),
    (0x007F, 0x009F),
    (0x115F, 0x1160),
    (0x3164, 0x3164),
    (0xFFA0, 0xFFA0),
)

#: Variation selectors: the Mongolian free variation selectors, VS1-VS16 and VS17-VS256. One
#: selector after a base character picks a glyph (emoji or text presentation, ideographic
#: variation sequences); a run of them can carry hidden bytes (``has_blocked_characters``).
SELECTOR_RANGES: Final[tuple[tuple[int, int], ...]] = (
    (0x180B, 0x180D),
    (0x180F, 0x180F),
    (0xFE00, 0xFE0F),
    (0xE0100, 0xE01EF),
)

#: Invisible characters that are neither Cf nor separators nor selectors: combining grapheme
#: joiner and Khmer inherent vowels.
_OTHER_IGNORABLE_RANGES: Final[tuple[tuple[int, int], ...]] = (
    (0x034F, 0x034F),
    (0x17B4, 0x17B5),
)

#: Further invisible characters that are not Cf: separators, selectors and the other ignorable
#: characters. Together with ``FORMAT_RANGES`` and ``BLOCKED_RANGES`` they cover every
#: Default_Ignorable_Code_Point (unit test).
OTHER_INVISIBLE_RANGES: Final = tuple(
    sorted(SEPARATOR_RANGES + SELECTOR_RANGES + _OTHER_IGNORABLE_RANGES)
)

REMOVABLE_RANGES: Final = tuple(sorted(FORMAT_RANGES + OTHER_INVISIBLE_RANGES))
#: The same characters as a set (fewer than 600), for fast membership tests.
_REMOVABLE_CHARS: Final = frozenset(
    chr(code) for low, high in REMOVABLE_RANGES for code in range(low, high + 1)
)


def _char_class(ranges: tuple[tuple[int, int], ...]) -> str:
    items = []
    for low, high in ranges:
        if low == high:
            items.append(f"\\U{low:08x}")
        else:
            items.append(f"\\U{low:08x}-\\U{high:08x}")
    return "[" + "".join(items) + "]"


#: Matches exactly one removable (invisible) character.
REMOVABLE_PATTERN: Final = re.compile(_char_class(REMOVABLE_RANGES))

#: Matches exactly one separator (``SEPARATOR_RANGES``).
SEPARATOR_PATTERN: Final = re.compile(_char_class(SEPARATOR_RANGES))

_SELECTOR_PATTERN: Final = re.compile(_char_class(SELECTOR_RANGES))
#: Two selectors in a row, once every other invisible character is deleted.
_SELECTOR_PAIR: Final = re.compile(_char_class(SELECTOR_RANGES) + "{2}")
#: Invisible characters other than selectors: they do not end a run of selectors.
_INVISIBLE_NON_SELECTOR: Final = re.compile(
    _char_class(tuple(sorted(FORMAT_RANGES + SEPARATOR_RANGES + _OTHER_IGNORABLE_RANGES)))
)


#: Code points that block the whole text (ADR-015 N2, class ``block``): the unassigned U+2065,
#: deprecated format characters, interlinear annotation and its unassigned neighbours, and the
#: tag block outside the tag characters (language tag U+E0001, unassigned code points).
BLOCKED_RANGES: Final[tuple[tuple[int, int], ...]] = (
    (0x2065, 0x2065),
    (0x206A, 0x206F),
    (0xFFF0, 0xFFFB),
    (0xE0000, 0xE001F),
    (0xE0080, 0xE00FF),
    (0xE01F0, 0xE0FFF),
)

#: Matches one code point that blocks the text.
BLOCKED_PATTERN: Final = re.compile(_char_class(BLOCKED_RANGES))

#: Tag characters U+E0020-E007F: invisible copies of ASCII that a model can read. They are only
#: allowed inside the emoji tag sequences of the RGI subdivision flags (England, Scotland,
#: Wales); anywhere else they block (ADR-015 N2, class ``tag``; threat LT-08).
TAG_PATTERN: Final = re.compile("[\U000e0020-\U000e007f]")
RGI_TAG_PAYLOADS: Final = ("gbeng", "gbsct", "gbwls")
RGI_TAG_SEQUENCE: Final = re.compile(
    "\U0001f3f4(?:"
    + "|".join(
        "".join(chr(0xE0000 + ord(char)) for char in payload) for payload in RGI_TAG_PAYLOADS
    )
    + ")\U000e007f"
)


def has_blocked_characters(text: str) -> bool:
    """True if ``text`` holds a code point that blocks it: a ``BLOCKED_RANGES`` code point, a
    tag character outside an RGI flag sequence or a run of variation selectors."""
    if BLOCKED_PATTERN.search(text) is not None or has_selector_run(text):
        return True
    if TAG_PATTERN.search(text) is None:
        return False
    return TAG_PATTERN.search(RGI_TAG_SEQUENCE.sub("", text)) is not None


def has_selector_run(text: str) -> bool:
    """True if two variation selectors follow each other with only invisible characters between
    them.

    A variation sequence is one base character and one selector, so this never happens in an
    emoji, an ideographic variation sequence or Mongolian text. Hidden text, however, is encoded
    as such a run: one selector per byte after a base character (ADR-015 N2, threat LT-08).
    Removing the run would hide that text from every recognizer while it still reaches the
    provider, so it blocks like the tag characters.
    """
    if _SELECTOR_PATTERN.search(text) is None:
        return False
    return _SELECTOR_PAIR.search(_INVISIBLE_NON_SELECTOR.sub("", text)) is not None


def is_removable(char: str) -> bool:
    """True if the normalizer removes ``char`` from the analysis view."""
    return char in _REMOVABLE_CHARS


def blank_reading(text: str) -> str:
    """``text`` with every separator (``SEPARATOR_RANGES``) replaced by U+0020.

    Same length, so offsets of this reading are offsets of ``text``.
    """
    if SEPARATOR_PATTERN.search(text) is None:
        return text
    return SEPARATOR_PATTERN.sub(" ", text)


def non_starter_ranges() -> tuple[tuple[int, int], ...]:
    """Ranges of code points with a non-zero canonical combining class (all below U+1F000)."""
    ranges: list[tuple[int, int]] = []
    for code_point in range(0x0300, 0x1F000):
        if 0xD800 <= code_point <= 0xDFFF or not unicodedata.combining(chr(code_point)):
            continue
        if ranges and ranges[-1][1] == code_point - 1:
            ranges[-1] = (ranges[-1][0], code_point)
        else:
            ranges.append((code_point, code_point))
    return tuple(ranges)


#: More than 31 non-starters in a row: the segment exceeds 32 code points (K3, stream-safe
#: text has at most 30), which only happens in crafted input.
SEGMENT_FLOOD_PATTERN: Final = re.compile(_char_class(non_starter_ranges()) + "{32}")


def composition_seconds() -> frozenset[int]:
    """Code points that can be the second part of a canonical composition (superset).

    Hangul vowel and trailing jamo compose algorithmically; all other pairs come from
    two-part canonical decompositions, which all lie below U+30000.
    """
    seconds = set(range(0x1161, 0x1176)) | set(range(0x11A8, 0x11C3))
    for code_point in range(0x30000):
        if 0xD800 <= code_point <= 0xDFFF:
            continue
        decomposition = unicodedata.decomposition(chr(code_point))
        if decomposition and not decomposition.startswith("<"):
            parts = decomposition.split()
            if len(parts) == 2:
                seconds.add(int(parts[1], 16))
    return frozenset(seconds)
