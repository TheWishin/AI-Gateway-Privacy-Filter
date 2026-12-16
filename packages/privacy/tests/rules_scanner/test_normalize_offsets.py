"""Normalizer: NFKC analysis view, removal of invisible characters and the offset map."""

from __future__ import annotations

import itertools
import sys
import unicodedata

import pytest
from gw_privacy.normalize import CONTENT_REFUSALS, NormalizationError, NormalizedText, normalize
from gw_privacy.normalize._chars import (
    FORMAT_RANGES,
    REMOVABLE_PATTERN,
    SEPARATOR_PATTERN,
    blank_reading,
    has_blocked_characters,
    has_selector_run,
    is_removable,
)
from hypothesis import assume, given, settings
from hypothesis import strategies as st

ZWSP = "\N{ZERO WIDTH SPACE}"
FFI = "\N{LATIN SMALL LIGATURE FFI}"
ACUTE = "\N{COMBINING ACUTE ACCENT}"
SALLALLAHOU = "\N{ARABIC LIGATURE SALLALLAHOU ALAYHE WASALLAM}"

#: Characters that make NFKC expand, contract, compose, reorder or remove text.
TRICKY = (
    ZWSP,
    FFI,
    ACUTE,
    SALLALLAHOU,
    "\N{SOFT HYPHEN}",
    "\N{ZERO WIDTH JOINER}",
    "\N{LEFT-TO-RIGHT MARK}",
    "\N{RIGHT-TO-LEFT OVERRIDE}",
    "\N{ZERO WIDTH NO-BREAK SPACE}",
    "\N{VARIATION SELECTOR-16}",
    "\N{TAG LATIN SMALL LETTER A}",
    "\N{HANGUL FILLER}",
    "\N{COMBINING DOT BELOW}",
    "\N{COMBINING GREEK DIALYTIKA TONOS}",
    "\N{FULLWIDTH LATIN CAPITAL LETTER A}",
    "\N{FULLWIDTH DIGIT SEVEN}",
    "\N{FULLWIDTH COMMERCIAL AT}",
    "\N{HALFWIDTH KATAKANA LETTER KA}",
    "\N{HALFWIDTH KATAKANA VOICED SOUND MARK}",
    "\N{HANGUL CHOSEONG KIYEOK}",
    "\N{HANGUL JUNGSEONG A}",
    "\N{HANGUL JONGSEONG KIYEOK}",
    "\N{LATIN SMALL LETTER SHARP S}",
    "\N{GREEK CAPITAL LETTER SIGMA}",
    "\N{ROMAN NUMERAL TWELVE}",
    "\N{SQUARE ERG}",
    "\N{CIRCLED DIGIT ONE}",
    "\N{DIGIT ONE FULL STOP}",
    "\N{SUPERSCRIPT TWO}",
    "\N{VULGAR FRACTION ONE HALF}",
    "\N{NO-BREAK SPACE}",
    "\N{IDEOGRAPHIC SPACE}",
    "\N{MATHEMATICAL BOLD CAPITAL A}",
    "\N{DEVANAGARI LETTER QA}",
    "\N{DEVANAGARI SIGN NUKTA}",
    "\N{ANGSTROM SIGN}",
    "\x00",
    "\x7f",
    "\t",
    "\n",
    "e",
    "A",
    "1",
    " ",
    "@",
    ".",
)

texts = st.text(
    alphabet=st.one_of(st.characters(exclude_categories=("Cs",)), st.sampled_from(TRICKY)),
    max_size=32,
)
PROPERTY_SETTINGS = settings(max_examples=250, deadline=None, derandomize=True)


def _kept(text: str) -> str:
    return REMOVABLE_PATTERN.sub("", text)


def _view_or_skip(text: str) -> NormalizedText:
    try:
        return normalize(text)
    except NormalizationError as error:
        # Only the documented limits and blocking characters may refuse a short text.
        assert error.code in {"EXPANSION_LIMIT", "SEGMENT_TOO_LONG"} or (
            error.code == "FORBIDDEN_CHARACTER" and has_blocked_characters(text)
        )
        assume(False)
        raise


# --------------------------------------------------------------------------------------
# Unit cases
# --------------------------------------------------------------------------------------


def test_ascii_is_identity() -> None:
    result = normalize("Anna Muster\tschreibt\n")
    assert result.analysis == "Anna Muster\tschreibt\n"
    assert result.offsets == tuple(range(len(result.analysis) + 1))
    assert result.removed_invisible == 0


def test_empty_text() -> None:
    result = normalize("")
    assert result.analysis == ""
    assert result.offsets == (0,)
    with pytest.raises(NormalizationError, match=r"^INVALID_SPAN$"):
        result.to_original(0, 0)


def test_zero_width_space_is_removed_and_mapped() -> None:
    result = normalize(f"a{ZWSP}b")
    assert result.analysis == "ab"
    assert result.offsets == (0, 2, 3)
    assert result.removed_invisible == 1
    assert result.to_original(0, 2) == (0, 3)
    assert result.to_original(1, 2) == (2, 3)
    # The removed character directly before the next segment belongs to the span.
    assert result.to_original(0, 1) == (0, 2)


def test_ascii_control_characters_are_removed() -> None:
    result = normalize("a\x00b\x1bc\x7f")
    assert result.analysis == "abc"
    assert result.removed_invisible == 3
    assert result.offsets[-1] == 6
    # Also vertical tab, form feed and the information separators (B3).
    assert normalize("a\x0bb\x0cc\x1cd\x1fe").analysis == "abcde"


def test_fullwidth_maps_one_to_one() -> None:
    text = "\N{FULLWIDTH LATIN CAPITAL LETTER A}\N{FULLWIDTH DIGIT ONE}"
    result = normalize(text)
    assert result.analysis == "A1"
    assert result.offsets == (0, 1, 2)


def test_ligature_expands_and_maps_back_whole() -> None:
    result = normalize(f"{FFI}x")
    assert result.analysis == "ffix"
    assert result.offsets == (0, 0, 0, 1, 2)
    assert result.to_original(1, 2) == (0, 1)
    assert result.to_original(3, 4) == (1, 2)
    assert result.to_original(0, 4) == (0, 2)


def test_composition_contracts_and_covers_both_characters() -> None:
    result = normalize(f"e{ACUTE}x")
    assert result.analysis == "\N{LATIN SMALL LETTER E WITH ACUTE}x"
    assert result.offsets == (0, 2, 3)
    assert result.to_original(0, 1) == (0, 2)


def test_halfwidth_katakana_with_voiced_mark_composes() -> None:
    text = "\N{HALFWIDTH KATAKANA LETTER KA}\N{HALFWIDTH KATAKANA VOICED SOUND MARK}"
    result = normalize(text)
    assert result.analysis == "\N{KATAKANA LETTER GA}"
    assert result.offsets == (0, 2)


def test_removed_invisible_counts_every_removed_character() -> None:
    text = (
        "a\N{SOFT HYPHEN}b\N{LEFT-TO-RIGHT MARK}c\N{ZERO WIDTH JOINER}"
        "d\N{VARIATION SELECTOR-16}e\N{ZERO WIDTH NO-BREAK SPACE}"
    )
    result = normalize(text)
    assert result.analysis == "abcde"
    assert result.removed_invisible == 5


def test_line_breaks_and_tabs_are_kept() -> None:
    assert normalize("a\r\n\tb c").analysis == "a\r\n\tb c"


#: Invisible characters that can stand for a blank (``SEPARATOR_RANGES``).
SEPARATORS = (
    "\x00",
    "\x08",
    "\x0b",  # vertical tab
    "\x0c",  # form feed
    "\x1c",  # information separators U+001C-001F
    "\x1f",
    "\x7f",
    "\x85",  # next line
    "\x90",
    "\x9f",
    "\N{HANGUL CHOSEONG FILLER}",
    "\N{HANGUL JUNGSEONG FILLER}",
    "\N{HANGUL FILLER}",
    "\N{HALFWIDTH HANGUL FILLER}",
)


@pytest.mark.parametrize("separator", SEPARATORS, ids=lambda char: f"U+{ord(char):04X}")
def test_separators_are_removed_and_read_as_blanks(separator: str) -> None:
    """ADR-015 N2: a separator can neither split a keyword (removed in the view) nor glue a
    keyword to its value (blank in the second reading of the scanner)."""
    text = f"pass{separator}word"
    result = normalize(text)
    assert result.analysis == "password"
    assert result.removed_invisible == 1
    assert result.to_original(0, 8) == (0, len(text))
    assert blank_reading(text) == "pass word"


def test_blank_reading_keeps_length_and_every_other_character() -> None:
    text = "a\x1fb\N{HANGUL FILLER}c\x85d\te\r\nf\N{ZERO WIDTH SPACE}g\N{VARIATION SELECTOR-16}"
    reading = blank_reading(text)
    assert reading == "a b c d\te\r\nf\N{ZERO WIDTH SPACE}g\N{VARIATION SELECTOR-16}"
    assert len(reading) == len(text)
    plain = "Kein Trennzeichen\tim Text\n"
    assert blank_reading(plain) is plain


@PROPERTY_SETTINGS
@given(texts)
def test_blank_reading_replaces_exactly_the_separators(text: str) -> None:
    reading = blank_reading(text)
    assert len(reading) == len(text)
    for original, read in zip(text, reading, strict=True):
        if SEPARATOR_PATTERN.fullmatch(original):
            assert read == " " and is_removable(original)
        else:
            assert read == original


def test_every_format_character_is_removed() -> None:
    """The Cf table covers every format character the runtime knows."""
    missing = [
        code
        for code in range(sys.maxunicode + 1)
        if unicodedata.category(chr(code)) == "Cf" and not is_removable(chr(code))
    ]
    assert missing == []
    assert all(unicodedata.category(chr(low)) == "Cf" for low, _ in FORMAT_RANGES)


#: Default_Ignorable_Code_Point of Unicode 15.0 (DerivedCoreProperties.txt); ``unicodedata``
#: does not expose the property.
DEFAULT_IGNORABLE = (
    (0x00AD, 0x00AD),
    (0x034F, 0x034F),
    (0x061C, 0x061C),
    (0x115F, 0x1160),
    (0x17B4, 0x17B5),
    (0x180B, 0x180F),
    (0x200B, 0x200F),
    (0x202A, 0x202E),
    (0x2060, 0x206F),
    (0x3164, 0x3164),
    (0xFE00, 0xFE0F),
    (0xFEFF, 0xFEFF),
    (0xFFA0, 0xFFA0),
    (0xFFF0, 0xFFF8),
    (0x1BCA0, 0x1BCA3),
    (0x1D173, 0x1D17A),
    (0xE0000, 0xE0FFF),
)


def test_every_default_ignorable_character_is_removed_or_blocks() -> None:
    """Invisible characters may not split a value: each one is removed or blocks the text
    (review SEC-D103-07, Khmer inherent vowels)."""
    missing = [
        hex(code)
        for low, high in DEFAULT_IGNORABLE
        for code in range(low, high + 1)
        if not is_removable(chr(code)) and not has_blocked_characters(chr(code))
    ]
    assert missing == []


def test_khmer_inherent_vowel_does_not_split_a_value() -> None:
    view = normalize("AHV 756.1234\N{KHMER VOWEL INHERENT AA}.5678.97")
    assert view.analysis == "AHV 756.1234.5678.97"
    assert view.removed_invisible == 1


# --------------------------------------------------------------------------------------
# Errors: stable codes, never text
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "code"),
    [
        ("Anna" + chr(0xD800), "LONE_SURROGATE"),
        ("a" * 262_145, "INPUT_TOO_LONG"),
        (SALLALLAHOU * 100, "EXPANSION_LIMIT"),
        ("a" + ACUTE * 32, "SEGMENT_TOO_LONG"),
    ],
    ids=["surrogate", "too-long", "expansion", "segment-flood"],
)
def test_normalize_refuses_with_code_only(text: str, code: str) -> None:
    with pytest.raises(NormalizationError) as info:
        normalize(text)
    assert info.value.code == code
    assert str(info.value) == code
    assert "Anna" not in repr(info.value)
    # Refusals of the content are a policy decision (403), not a fault of the check (503).
    assert code in CONTENT_REFUSALS


def test_content_refusals_exclude_the_technical_codes() -> None:
    assert set(CONTENT_REFUSALS) == {
        "INPUT_TOO_LONG",
        "LONE_SURROGATE",
        "FORBIDDEN_CHARACTER",
        "SEGMENT_TOO_LONG",
        "EXPANSION_LIMIT",
        "ANALYSIS_TOO_LONG",
    }
    assert not {"INVALID_INPUT", "MAPPING_INCONSISTENT", "INVALID_SPAN"} & CONTENT_REFUSALS


def _tags(payload: str) -> str:
    """Tag characters (invisible ASCII) for ``payload``."""
    return "".join(chr(0xE0000 + ord(char)) for char in payload)


BLACK_FLAG = "\N{WAVING BLACK FLAG}"
CANCEL_TAG = "\N{CANCEL TAG}"


@pytest.mark.parametrize(
    "text",
    [
        "AHV " + _tags("756.1234.5678.97"),  # invisible copy of a value (ASCII smuggling)
        "Hallo" + _tags(" STRENG VERTRAULICH"),
        "a\N{LANGUAGE TAG}b",
        BLACK_FLAG + _tags("usca") + CANCEL_TAG,  # not an RGI subdivision flag
        BLACK_FLAG + _tags("gbsct"),  # cancel tag missing
        "Gruss" + CANCEL_TAG,
        "a\N{INHIBIT SYMMETRIC SWAPPING}b",  # deprecated format characters U+206A-206F
        "a\N{NOMINAL DIGIT SHAPES}b",
        "a\N{INTERLINEAR ANNOTATION ANCHOR}b\N{INTERLINEAR ANNOTATION TERMINATOR}",
        "a" + chr(0x2065) + "b",
        "a" + chr(0xFFF0) + "b",
        "a" + chr(0xE0080) + "b",
    ],
    ids=[
        "tag-value",
        "tag-marker",
        "language-tag",
        "flag-not-rgi",
        "flag-without-cancel",
        "cancel-tag",
        "deprecated-206a",
        "deprecated-206f",
        "annotation",
        "unassigned-2065",
        "unassigned-fff0",
        "tag-block-unassigned",
    ],
)
def test_blocking_characters_refuse_the_text(text: str) -> None:
    """ADR-015 N2: these are not removed, the text is refused (the scan blocks)."""
    with pytest.raises(NormalizationError) as info:
        normalize(text)
    assert info.value.code == "FORBIDDEN_CHARACTER"
    assert has_blocked_characters(text)


def _hidden_in_selectors(payload: bytes) -> str:
    """``payload`` as variation selectors, one per byte (known smuggling technique)."""
    return "".join(chr(0xFE00 + b) if b < 16 else chr(0xE0100 + b - 16) for b in payload)


VS15 = "\N{VARIATION SELECTOR-15}"
VS16 = "\N{VARIATION SELECTOR-16}"
IVS_1 = chr(0xE0100)
IVS_2 = chr(0xE0101)
MONGOLIAN_A = "\N{MONGOLIAN LETTER A}"
FVS1 = "\N{MONGOLIAN FREE VARIATION SELECTOR ONE}"
FVS2 = "\N{MONGOLIAN FREE VARIATION SELECTOR TWO}"


@pytest.mark.parametrize(
    "text",
    [
        "Hallo \N{GRINNING FACE}" + _hidden_in_selectors(b"Passwort lautet Sommer2026!"),
        "Hallo" + _hidden_in_selectors(b"ab"),
        f"\N{HEAVY BLACK HEART}{VS16}{VS16}",
        f"a{VS15}{ZWSP}{VS16}",  # other invisible characters do not end the run
        f"a{VS16}\x1f{VS16}",
        f"\N{CJK UNIFIED IDEOGRAPH-845B}{IVS_1}{IVS_2}",
        f"{MONGOLIAN_A}{FVS1}{FVS2}",
        f"a{FVS1}{VS16}",
    ],
    ids=[
        "hidden-text",
        "hidden-two-bytes",
        "double-vs16",
        "run-across-zwsp",
        "run-across-control",
        "double-ivs",
        "double-fvs",
        "fvs-and-vs",
    ],
)
def test_runs_of_variation_selectors_refuse_the_text(text: str) -> None:
    """ADR-015 N2 (B2): a variation sequence has exactly one selector; a run carries bytes."""
    assert has_selector_run(text)
    assert has_blocked_characters(text)
    with pytest.raises(NormalizationError) as info:
        normalize(text)
    assert info.value.code == "FORBIDDEN_CHARACTER"
    assert info.value.code in CONTENT_REFUSALS


@pytest.mark.parametrize(
    ("text", "analysis"),
    [
        (
            f"Gruss \N{HEAVY BLACK HEART}{VS16} und \N{COPYRIGHT SIGN}{VS15}",
            "Gruss \N{HEAVY BLACK HEART} und \N{COPYRIGHT SIGN}",
        ),
        (
            f"1{VS16}\N{COMBINING ENCLOSING KEYCAP} 2{VS16}\N{COMBINING ENCLOSING KEYCAP}",
            "1\N{COMBINING ENCLOSING KEYCAP} 2\N{COMBINING ENCLOSING KEYCAP}",
        ),
        (
            f"\N{EYE}{VS16}\N{ZERO WIDTH JOINER}\N{LEFT SPEECH BUBBLE}{VS16}",
            "\N{EYE}\N{LEFT SPEECH BUBBLE}",
        ),
        (
            f"\N{CJK UNIFIED IDEOGRAPH-845B}{IVS_1}\N{CJK UNIFIED IDEOGRAPH-845B}{IVS_2}",
            "\N{CJK UNIFIED IDEOGRAPH-845B}\N{CJK UNIFIED IDEOGRAPH-845B}",
        ),
        (f"{MONGOLIAN_A}{FVS1} {MONGOLIAN_A}{FVS2}", f"{MONGOLIAN_A} {MONGOLIAN_A}"),
        ("1\N{VARIATION SELECTOR-16}2\N{VARIATION SELECTOR-16}3", "123"),
    ],
    ids=["emoji-and-text-presentation", "keycaps", "zwj-sequence", "ivs", "mongolian", "scattered"],
)
def test_single_variation_selectors_are_removed(text: str, analysis: str) -> None:
    """One selector after a base character stays allowed and is removed from the view."""
    assert not has_selector_run(text)
    assert not has_blocked_characters(text)
    assert normalize(text).analysis == analysis


@pytest.mark.parametrize("payload", ["gbeng", "gbsct", "gbwls"])
def test_tag_characters_of_rgi_subdivision_flags_are_removed(payload: str) -> None:
    flag = BLACK_FLAG + _tags(payload) + CANCEL_TAG
    result = normalize(f"Gruss {flag} und {flag}!")
    assert result.analysis == f"Gruss {BLACK_FLAG} und {BLACK_FLAG}!"
    assert result.removed_invisible == 2 * (len(payload) + 1)
    assert not has_blocked_characters(flag)


def test_normalize_refuses_non_text() -> None:
    with pytest.raises(NormalizationError, match=r"^INVALID_INPUT$"):
        normalize(b"Anna Muster")  # type: ignore[arg-type]


def test_limits_are_not_hit_by_ordinary_text() -> None:
    assert normalize("a" + ACUTE * 31).analysis.startswith("\N{LATIN SMALL LETTER A WITH ACUTE}")
    assert len(normalize(SALLALLAHOU * 15).analysis) == 18 * 15
    assert len(normalize("a" * 262_144).analysis) == 262_144


@pytest.mark.parametrize(("start", "end"), [(0, 0), (2, 1), (-1, 2), (0, 99), (True, 2)])
def test_to_original_refuses_invalid_spans(start: int, end: int) -> None:
    with pytest.raises(NormalizationError, match=r"^INVALID_SPAN$"):
        normalize("Anna Muster").to_original(start, end)


def test_to_original_refuses_inconsistent_map() -> None:
    broken = NormalizedText(analysis="ab", offsets=(0, 0, 0))
    with pytest.raises(NormalizationError, match=r"^MAPPING_INCONSISTENT$"):
        broken.to_original(0, 1)


def test_repr_carries_no_text() -> None:
    result = normalize(f"anna.muster{ZWSP}@example.com")
    assert "anna" not in repr(result)
    assert "example" not in repr(result)


# --------------------------------------------------------------------------------------
# Properties
# --------------------------------------------------------------------------------------


@PROPERTY_SETTINGS
@given(texts)
def test_offsets_are_a_monotone_map_into_the_original(text: str) -> None:
    result = _view_or_skip(text)
    offsets = result.offsets
    assert len(offsets) == len(result.analysis) + 1
    assert offsets[-1] == len(text)
    assert all(a <= b for a, b in itertools.pairwise(offsets))
    assert all(0 <= offset < len(text) for offset in offsets[:-1])


@PROPERTY_SETTINGS
@given(texts)
def test_view_is_nfkc_of_the_kept_characters(text: str) -> None:
    result = _view_or_skip(text)
    kept = _kept(text)
    assert result.analysis == unicodedata.normalize("NFKC", kept)
    assert result.removed_invisible == len(text) - len(kept)
    # The view is final: normalized and free of removable characters.
    assert unicodedata.is_normalized("NFKC", result.analysis)
    assert not any(is_removable(char) for char in result.analysis)


@settings(max_examples=300, deadline=None, derandomize=True)
@given(texts)
def test_every_view_span_maps_into_bounds_monotone_and_covering(text: str) -> None:
    result = _view_or_skip(text)
    size = len(result.analysis)
    assume(size <= 40)  # all O(size^2) spans are checked
    mapped: dict[tuple[int, int], tuple[int, int]] = {}
    for start in range(size):
        for end in range(start + 1, size + 1):
            original_start, original_end = result.to_original(start, end)
            assert 0 <= original_start < original_end <= len(text)
            # The original span produces every matched view character.
            covered = unicodedata.normalize("NFKC", _kept(text[original_start:original_end]))
            assert result.analysis[start:end] in covered
            mapped[start, end] = (original_start, original_end)
    for (start, end), (original_start, original_end) in mapped.items():
        if end < size:
            assert mapped[start, end + 1][1] >= original_end
        if start + 1 < end:
            assert mapped[start + 1, end][0] >= original_start


@PROPERTY_SETTINGS
@given(texts)
def test_normalizing_the_view_again_changes_nothing(text: str) -> None:
    result = _view_or_skip(text)
    try:
        again = normalize(result.analysis)
    except NormalizationError:
        # NFKC may decompose marks into a run that the segment limit refuses (fail closed).
        return
    assert again.analysis == result.analysis
    assert again.removed_invisible == 0
