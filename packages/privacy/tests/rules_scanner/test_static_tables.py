"""Static tables that replaced the lru_caches on request text (INV-13, threat model LP-20;
security review finding privacy-invariants-text-memoization). Each table must answer exactly
what the cached function computed before. Only synthetic values.
"""

from __future__ import annotations

import itertools
import unicodedata
from types import MappingProxyType
from typing import Any

import pytest
from gw_privacy.normalize import _cut_before
from gw_privacy.normalize._chars import composition_seconds
from gw_privacy.rules import _markers, scan
from gw_privacy.rules._numbers import _IIN_RANGES, card_lengths
from gw_privacy.types import EntityType

SECONDS = composition_seconds()


def _rule_cut_before(char: str) -> bool:
    """The cut rule as the cached function computed it (main before the fix)."""
    if unicodedata.combining(char) != 0 or ord(char) in SECONDS:
        return False
    head = unicodedata.normalize("NFKC", char)[:1]
    return bool(head) and unicodedata.combining(head) == 0 and ord(head) not in SECONDS


def test_cut_table_matches_the_rule_for_every_code_point() -> None:
    mismatches = [
        code_point
        for code_point in range(0x110000)
        if not 0xD800 <= code_point <= 0xDFFF
        and _cut_before(chr(code_point)) != _rule_cut_before(chr(code_point))
    ]
    assert mismatches == []


def _issuer_lengths(head: str) -> frozenset[int]:
    """The issuer lookup as the cached function computed it (main before the fix)."""
    lengths: set[int] = set()
    for low, high, allowed in _IIN_RANGES:
        width = len(str(low))
        if len(head) >= width and low <= int(head[:width]) <= high:
            lengths |= allowed
    return frozenset(lengths)


def test_card_length_table_matches_the_issuer_ranges_for_every_head() -> None:
    heads = [""] + [
        "".join(digits)
        for size in range(1, 5)
        for digits in itertools.product("0123456789", repeat=size)
    ]
    assert len(heads) == 11_111
    for head in heads:
        assert card_lengths(head) == _issuer_lengths(head), head
        longer = head + "4000000000"
        assert card_lengths(longer) == _issuer_lengths(longer[:4]), longer


def test_fold_tables_hold_the_fold_of_every_listed_character() -> None:
    for code in itertools.chain(*_markers._TABLE_CODE_POINTS):
        char = chr(code)
        assert _markers._MARKER_FOLDS[char] == _markers._fold_marker_char(char)
        assert _markers._KEY_FOLDS[char] == _markers._fold_key_char(char)


@pytest.mark.parametrize("name", ["_MARKER_FOLDS", "_KEY_FOLDS"])
def test_fold_tables_are_read_only(name: str) -> None:
    """A fill-on-miss change would turn a fold table into a process-wide cache keyed by request
    text (INV-13, threat model LP-20). The tables are read-only views: writing fails."""
    table: Any = getattr(_markers, name)
    assert isinstance(table, MappingProxyType)
    outside = "\N{LATIN CAPITAL LETTER E WITH MACRON AND ACUTE}"
    assert outside not in table
    with pytest.raises(TypeError):
        table[outside] = table["E"]
    assert outside not in table


def test_characters_outside_the_fold_tables_fold_like_the_listed_ones() -> None:
    """Letters beyond U+0800 are folded on each call: a marker and a tenant term written with
    them give the same findings as their ASCII form."""
    e_macron_acute = "\N{LATIN CAPITAL LETTER E WITH MACRON AND ACUTE}"
    a_ring_below = "\N{LATIN CAPITAL LETTER A WITH RING BELOW}"
    assert e_macron_acute not in _markers._MARKER_FOLDS
    assert a_ring_below not in _markers._KEY_FOLDS
    folded = f"V{e_macron_acute}RTRAULICH\nZentrale {a_ring_below}lpha"
    plain = "VERTRAULICH\nZentrale Alpha"
    expected = [
        (finding.entity, finding.start, finding.end)
        for finding in scan(plain, custom_terms=("Alpha",))
    ]
    assert [entity for entity, _, _ in expected] == [EntityType.CONFIDENTIAL] * 2
    found = [
        (finding.entity, finding.start, finding.end)
        for finding in scan(folded, custom_terms=("Alpha",))
    ]
    assert found == expected
