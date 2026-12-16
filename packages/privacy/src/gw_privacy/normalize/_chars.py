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

#: Further invisible characters that are not Cf: C0/C1 controls that are not whitespace,
#: combining grapheme joiner, Hangul fillers, Khmer inherent vowels, Mongolian free variation
#: selectors and variation selectors. Together with ``FORMAT_RANGES`` and ``BLOCKED_RANGES``
#: they cover every Default_Ignorable_Code_Point (unit test).
OTHER_INVISIBLE_RANGES: Final[tuple[tuple[int, int], ...]] = (
    (0x0000, 0x0008),
    (0x000E, 0x001B),
    (0x007F, 0x0084),
    (0x0086, 0x009F),
    (0x034F, 0x034F),
    (0x115F, 0x1160),
    (0x17B4, 0x17B5),
    (0x180B, 0x180D),
    (0x180F, 0x180F),
    (0x3164, 0x3164),
    (0xFE00, 0xFE0F),
    (0xFFA0, 0xFFA0),
    (0xE0100, 0xE01EF),
)

REMOVABLE_RANGES: Final = tuple(sorted(FORMAT_RANGES + OTHER_INVISIBLE_RANGES))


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
    """True if ``text`` holds a code point that blocks it: a ``BLOCKED_RANGES`` code point or a
    tag character outside an RGI flag sequence."""
    if BLOCKED_PATTERN.search(text) is not None:
        return True
    if TAG_PATTERN.search(text) is None:
        return False
    return TAG_PATTERN.search(RGI_TAG_SEQUENCE.sub("", text)) is not None


def is_removable(char: str) -> bool:
    """True if the normalizer removes ``char`` from the analysis view."""
    return REMOVABLE_PATTERN.fullmatch(char) is not None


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


def cut_blockers(seconds: frozenset[int]) -> frozenset[int]:
    """Code points before which NFKC can reorder or compose, so no segment may start there.

    These are non-starters (combining class not 0), possible second parts of a canonical
    composition (``seconds``) and characters whose NFKC form starts with one of them. Only a
    character with a decomposition mapping changes under NFKC; all of these, like all
    non-starters, lie below U+30000. Built once from the Unicode data, never from a text.
    """
    blockers = set(seconds)
    for code_point in range(0x30000):
        if 0xD800 <= code_point <= 0xDFFF:
            continue
        char = chr(code_point)
        if unicodedata.combining(char):
            blockers.add(code_point)
        elif unicodedata.decomposition(char):
            head = unicodedata.normalize("NFKC", char)[:1]
            if not head or unicodedata.combining(head) or ord(head) in seconds:
                blockers.add(code_point)
    return frozenset(blockers)
