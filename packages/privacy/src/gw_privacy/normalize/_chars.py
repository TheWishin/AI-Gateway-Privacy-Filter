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

#: Separators: the C0 and C1 control characters other than tab, line feed and carriage return,
#: and the Hangul fillers, which many fonts draw as an empty glyph with a width. A separator can
#: stand for nothing (hidden inside a word), for a blank or, if it is white space
#: (``SPACE_SEPARATOR_RANGES``), for a line or record break. The text does not say which, so
#: the rule scanner and the name heuristic read a text with separators several times
#: (``gw_privacy.normalize._readings``, ADR-015 N2).
SEPARATOR_RANGES: Final[tuple[tuple[int, int], ...]] = (
    (0x0000, 0x0008),
    (0x000B, 0x000C),
    (0x000E, 0x001F),
    (0x007F, 0x009F),
    (0x115F, 0x1160),
    (0x3164, 0x3164),
    (0xFFA0, 0xFFA0),
)

#: Separators that are white space (``str.isspace``): vertical tab, form feed, the information
#: separators U+001C-001F and NEL. Line and record breaks for the recognizers, so the analysis
#: view keeps them; the other separators are invisible and the view removes them.
SPACE_SEPARATOR_RANGES: Final[tuple[tuple[int, int], ...]] = (
    (0x000B, 0x000C),
    (0x001C, 0x001F),
    (0x0085, 0x0085),
)

#: Separators that the analysis view removes: all separators except the white space ones.
_INVISIBLE_SEPARATOR_RANGES: Final[tuple[tuple[int, int], ...]] = (
    (0x0000, 0x0008),
    (0x000E, 0x001B),
    (0x007F, 0x0084),
    (0x0086, 0x009F),
    (0x115F, 0x1160),
    (0x3164, 0x3164),
    (0xFFA0, 0xFFA0),
)

#: Variation selectors: the Mongolian free variation selectors, VS1-VS16 and VS17-VS256. One
#: selector after a matching base character picks a glyph (emoji or text presentation,
#: standardized and ideographic variation sequences); further selectors can carry hidden bytes
#: (``has_hidden_selectors``).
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

#: Further invisible characters that are not Cf: invisible separators, selectors and the other
#: ignorable characters. Together with ``FORMAT_RANGES`` and ``BLOCKED_RANGES`` they cover every
#: Default_Ignorable_Code_Point (unit test).
OTHER_INVISIBLE_RANGES: Final = tuple(
    sorted(_INVISIBLE_SEPARATOR_RANGES + SELECTOR_RANGES + _OTHER_IGNORABLE_RANGES)
)

REMOVABLE_RANGES: Final = tuple(sorted(FORMAT_RANGES + OTHER_INVISIBLE_RANGES))
#: The same characters as a set (fewer than 600), for fast membership tests.
_REMOVABLE_CHARS: Final = frozenset(
    chr(code) for low, high in REMOVABLE_RANGES for code in range(low, high + 1)
)
_SEPARATOR_CHARS: Final = frozenset(
    chr(code) for low, high in SEPARATOR_RANGES for code in range(low, high + 1)
)
_SPACE_SEPARATOR_CHARS: Final = frozenset(
    chr(code) for low, high in SPACE_SEPARATOR_RANGES for code in range(low, high + 1)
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

#: Matches one run of invisible characters: separators and removable characters.
INVISIBLE_RUN_PATTERN: Final = re.compile(
    _char_class(tuple(sorted(SEPARATOR_RANGES + REMOVABLE_RANGES))) + "+"
)

_SELECTOR_PATTERN: Final = re.compile(_char_class(SELECTOR_RANGES))
#: Invisible characters other than selectors: they do not end a run of selectors.
_INVISIBLE_NON_SELECTOR: Final = frozenset(
    chr(code)
    for low, high in sorted(FORMAT_RANGES + SEPARATOR_RANGES + _OTHER_IGNORABLE_RANGES)
    for code in range(low, high + 1)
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
    tag character outside an RGI flag sequence or variation selectors that can carry hidden
    bytes (``has_hidden_selectors``)."""
    if BLOCKED_PATTERN.search(text) is not None or has_hidden_selectors(text):
        return True
    if TAG_PATTERN.search(text) is None:
        return False
    return TAG_PATTERN.search(RGI_TAG_SEQUENCE.sub("", text)) is not None


#: Presentation selectors: VS15 (text) and VS16 (emoji).
_PRESENTATION: Final = frozenset("\ufe0e\ufe0f")
#: Selectors without a valid base that a field may hold (leftovers of deleted emoji).
_MAX_BASELESS_SELECTORS: Final = 1
#: Bases of emoji presentation sequences (emoji-variation-sequences.txt, generously): keycap
#: bases, copyright and registered sign, the symbol blocks with emoji and the emoji planes.
_EMOJI_BASE_RANGES: Final[tuple[tuple[int, int], ...]] = (
    (0x0023, 0x0023),
    (0x002A, 0x002A),
    (0x0030, 0x0039),
    (0x00A9, 0x00A9),
    (0x00AE, 0x00AE),
    (0x203C, 0x203C),
    (0x2049, 0x2049),
    (0x2100, 0x21FF),
    (0x2300, 0x23FF),
    (0x2460, 0x24FF),
    (0x25A0, 0x27BF),
    (0x2900, 0x297F),
    (0x2B00, 0x2BFF),
    (0x3030, 0x3030),
    (0x303D, 0x303D),
    (0x3297, 0x3297),
    (0x3299, 0x3299),
    (0x1F000, 0x1FAFF),
)
#: CJK ideographs: the only bases of ideographic variation sequences (VS17-VS256).
_IDEOGRAPH_RANGES: Final[tuple[tuple[int, int], ...]] = (
    (0x2E80, 0x2FDF),
    (0x3005, 0x3007),
    (0x3021, 0x3029),
    (0x3038, 0x303B),
    (0x3400, 0x4DBF),
    (0x4E00, 0x9FFF),
    (0xF900, 0xFAFF),
    (0x20000, 0x3FFFF),
)
#: Bases of standardized variation sequences with VS1-VS14 (StandardizedVariants.txt,
#: generously): digit zero, quotation marks, arrows and mathematical operators, Myanmar,
#: Phags-pa, CJK punctuation and ideographs, Manichaean and Egyptian hieroglyphs.
_STANDARDIZED_BASE_RANGES: Final[tuple[tuple[int, int], ...]] = (
    (0x0030, 0x0030),
    (0x1000, 0x109F),
    (0x2018, 0x201D),
    (0x2190, 0x22FF),
    (0x27C0, 0x27FF),
    (0x2980, 0x2AFF),
    (0x3001, 0x3002),
    (0xA840, 0xA877),
    (0xA9E0, 0xA9FF),
    (0xAA60, 0xAA7F),
    (0xFF01, 0xFF1F),
    (0x10AC0, 0x10AFF),
    (0x13000, 0x1342F),
    *_IDEOGRAPH_RANGES,
)


def _in_ranges(char: str, ranges: tuple[tuple[int, int], ...]) -> bool:
    code = ord(char)
    return any(low <= code <= high for low, high in ranges)


def _has_valid_base(selector: str, base: str) -> bool:
    """True if ``base`` (the character directly before ``selector``) can carry it: VS15/VS16
    after an emoji base, VS1-VS14 after a base of a standardized variation sequence, VS17-VS256
    after a CJK ideograph, a Mongolian free variation selector after a Mongolian letter."""
    if selector in _PRESENTATION:
        return _in_ranges(base, _EMOJI_BASE_RANGES)
    code = ord(selector)
    if 0xFE00 <= code <= 0xFE0D:
        return _in_ranges(base, _STANDARDIZED_BASE_RANGES)
    if code >= 0xE0100:
        return _in_ranges(base, _IDEOGRAPH_RANGES)
    return 0x1800 <= ord(base) <= 0x18AF and unicodedata.category(base) in ("Lo", "Lm")


def has_hidden_selectors(text: str) -> bool:
    """True if the variation selectors in ``text`` can carry hidden bytes (ADR-015 N2, threat
    LT-08): two selectors in a row, or more than one selector without a valid base.

    A variation sequence is one base character and one selector, so an emoji, an ideographic
    variation sequence or Mongolian text never holds a run of selectors. Hidden text, however,
    is encoded as one selector per byte, in a run after a base character or spread over
    blanks, combining marks or other characters that are no valid base. Removing such
    selectors would hide that text from every recognizer while it still reaches the provider,
    so they block like the tag characters. Other invisible characters between two selectors do
    not end a run. Allowed besides single selectors after a valid base: a doubled presentation
    selector directly after an emoji base (faulty software writes VS16 twice) and one selector
    without a valid base per field (the leftover of a deleted emoji).
    """
    if _SELECTOR_PATTERN.search(text) is None:
        return False
    baseless = 0
    previous_selector = -2  # index of the previous selector that counted as valid
    for match in _SELECTOR_PATTERN.finditer(text):
        index = match.start()
        selector = match.group()
        before = index - 1
        while before >= 0 and text[before] in _INVISIBLE_NON_SELECTOR:
            before -= 1
        if before >= 0 and _SELECTOR_PATTERN.fullmatch(text[before]):
            doubled = (
                before == index - 1 == previous_selector
                and selector in _PRESENTATION
                and text[before] in _PRESENTATION
                and before > 0
                and _in_ranges(text[before - 1], _EMOJI_BASE_RANGES)
            )
            if not doubled:
                return True  # a run of selectors
            continue
        if index > 0 and _has_valid_base(selector, text[index - 1]):
            previous_selector = index
            continue
        baseless += 1
        if baseless > _MAX_BASELESS_SELECTORS:
            return True
    return False


def is_removable(char: str) -> bool:
    """True if the normalizer removes ``char`` from the analysis view."""
    return char in _REMOVABLE_CHARS


def is_separator(char: str) -> bool:
    """True if ``char`` is a separator (``SEPARATOR_RANGES``)."""
    return char in _SEPARATOR_CHARS


def is_space_separator(char: str) -> bool:
    """True if ``char`` is a white space separator (``SPACE_SEPARATOR_RANGES``)."""
    return char in _SPACE_SEPARATOR_CHARS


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
