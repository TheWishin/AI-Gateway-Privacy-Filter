"""Differential test of the double-match removal (security review finding dos-limits-01).

The interval lookup in ``_without_double_matches`` and the coverage lookup in ``find_ahv``
replaced pairwise scans (O(AHV x IBAN) and O(strict x loose AHV matches)). The previous
algorithms are kept below as test oracles: findings must be identical, only faster.
Only synthetic values; check digits are computed at runtime.
"""

from __future__ import annotations

from collections.abc import Iterable
from unittest import mock

from gw_privacy import pipeline, rules
from gw_privacy import policy as policy_engine
from gw_privacy.heuristics import HeuristicDetector
from gw_privacy.normalize import normalize
from gw_privacy.policy.defaults import default_policy_document
from gw_privacy.rules._common import Candidate, ean13_valid, match_view
from gw_privacy.rules._numbers import _AHV, _AHV_LOOSE, RECOGNIZER_AHV, RECOGNIZER_IBAN, find_ahv
from gw_privacy.types import Action, BlockReason, Certainty, EntityType
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from ._support import ahv, ahv_dotted, broken_iban, flip_last_digit, grouped, iban, luhn

ORACLE_SETTINGS = settings(
    max_examples=300,
    deadline=None,
    derandomize=True,
    database=None,
    suppress_health_check=[HealthCheck.too_slow],
)

# --------------------------------------------------------------------------------------
# Oracles: the algorithms of main before the fix, unchanged
# --------------------------------------------------------------------------------------


def _oracle_coverage(
    size: int, items: Iterable[Candidate], base: bytearray | None = None
) -> bytearray:
    covered = bytearray(size) if base is None else bytearray(base)
    for item in items:
        covered[item.start : item.end] = b"\x01" * (item.end - item.start)
    return covered


def _oracle_contains(outer: Candidate, inner: Candidate) -> bool:
    return outer.start <= inner.start and inner.end <= outer.end and outer != inner


def _oracle_without_double_matches(candidates: list[Candidate], size: int) -> list[Candidate]:
    strong = _oracle_coverage(
        size,
        (item for item in candidates if item.entity in {EntityType.IBAN, EntityType.CH_AHV}),
    )
    phones = sorted(
        (item for item in candidates if item.entity is EntityType.PHONE),
        key=lambda item: (item.start, -item.end),
    )
    kept_phones: list[Candidate] = []
    reach = -1
    for phone in phones:
        if phone.end <= reach:
            continue
        reach = phone.end
        if strong.find(1, phone.start, phone.end) == -1:
            kept_phones.append(phone)
    blocked = _oracle_coverage(size, kept_phones, base=strong)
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
            item.entity is EntityType.CH_AHV
            and any(_oracle_contains(iban, item) for iban in valid_ibans)
        )
    ]
    return result + kept_phones


def _oracle_find_ahv(view: str) -> list[Candidate]:
    found: list[Candidate] = []
    for match in _AHV.finditer(view):
        digits = "".join(char for char in match.group() if char.isdigit())
        if ean13_valid(digits):
            certainty = Certainty.CONFIRMED
        else:
            start = match.start()
            if start > 0 and view[start - 1].isalpha():
                continue
            certainty = Certainty.HEURISTIC
        found.append(
            Candidate(match.start(), match.end(), EntityType.CH_AHV, certainty, RECOGNIZER_AHV)
        )
    covered = [(item.start, item.end) for item in found]
    for match in _AHV_LOOSE.finditer(view):
        start, end = match.span()
        if any(start < other_end and other_start < end for other_start, other_end in covered):
            continue
        digits = "".join(char for char in match.group() if char.isdigit())
        if ean13_valid(digits):
            found.append(
                Candidate(start, end, EntityType.CH_AHV, Certainty.CONFIRMED, RECOGNIZER_AHV)
            )
    return found


# --------------------------------------------------------------------------------------
# Inputs: valid and broken IBANs, AHV numbers in every separator style, AHV digits inside a
# valid IBAN, phone and card numbers, separators and brackets (neutral view)
# --------------------------------------------------------------------------------------

AHV_COMPACT = ahv("000000000")
NO_IBAN = iban("NO", "86011117947")
CH_IBAN = iban("CH", "00762011623852957")
#: A Swiss IBAN whose account part holds a valid AHV number: no AHV finding inside it.
CH_IBAN_WITH_AHV = iban("CH", "0000" + AHV_COMPACT)

FRAGMENTS = (
    grouped(NO_IBAN),
    NO_IBAN,
    grouped(CH_IBAN),
    CH_IBAN,
    grouped(CH_IBAN_WITH_AHV),
    CH_IBAN_WITH_AHV,
    grouped(CH_IBAN_WITH_AHV, separator="-"),
    grouped(broken_iban("CH", "00762011623852957")),
    AHV_COMPACT,
    ahv_dotted(AHV_COMPACT),
    f"{AHV_COMPACT[:4]} {AHV_COMPACT[4:]}",
    f"{AHV_COMPACT[:3]} {AHV_COMPACT[3:7]}-{AHV_COMPACT[7:11]}\n{AHV_COMPACT[11:]}",
    ahv_dotted(ahv("123456789")),
    ahv_dotted(flip_last_digit(ahv("123456789"))),
    "+41 79 123 45 67",
    "079 123 45 67",
    grouped(luhn("424242424242424")),
    "IBAN ",
    "AHV ",
    " ",
    ",",
    "\n",
    ".",
    "-",
    "[",
    "]",
    "x",
    "0",
    "7",
    "56",
)
TEXTS = st.lists(st.sampled_from(FRAGMENTS), max_size=16).map("".join)


@ORACLE_SETTINGS
@given(TEXTS)
def test_scan_matches_the_pairwise_oracle(text: str) -> None:
    with (
        mock.patch.object(rules, "_without_double_matches", _oracle_without_double_matches),
        mock.patch.object(rules, "find_ahv", _oracle_find_ahv),
    ):
        expected = rules.scan(text)
    assert rules.scan(text) == expected


@ORACLE_SETTINGS
@given(TEXTS)
def test_find_ahv_matches_the_oracle(text: str) -> None:
    view = match_view(normalize(text).analysis)
    assert find_ahv(view) == _oracle_find_ahv(view)


_RECOGNIZER = {
    EntityType.IBAN: "rule.iban",
    EntityType.CH_AHV: "rule.ch_ahv",
    EntityType.PHONE: "rule.phone",
    EntityType.PAYMENT_CARD: "rule.payment_card",
    EntityType.EMAIL: "rule.email",
}
CANDIDATES = st.lists(
    st.builds(
        lambda start, length, entity, certainty: Candidate(
            start, start + length, entity, certainty, _RECOGNIZER[entity]
        ),
        st.integers(0, 70),
        st.integers(1, 30),
        st.sampled_from(sorted(_RECOGNIZER, key=lambda entity: entity.value)),
        st.sampled_from([Certainty.CONFIRMED, Certainty.HEURISTIC]),
    ),
    max_size=40,
)


@ORACLE_SETTINGS
@given(CANDIDATES)
def test_double_match_removal_matches_the_oracle(candidates: list[Candidate]) -> None:
    """Arbitrary spans, also nested and overlapping IBANs, with exact duplicates added. The
    scanner only uses the result as a set of findings, so the sets must be equal."""
    candidates = candidates + candidates[::2]
    result = rules._without_double_matches(list(candidates), 100)
    assert len(result) == len(set(result))
    assert set(result) == set(_oracle_without_double_matches(list(candidates), 100))


def test_ahv_digits_inside_a_valid_iban_stay_one_iban_finding() -> None:
    text = f"Konto {grouped(CH_IBAN_WITH_AHV)} und AHV {AHV_COMPACT[:4]} {AHV_COMPACT[4:]}"
    findings = rules.scan(text)
    assert [(finding.entity, text[finding.start : finding.end]) for finding in findings] == [
        (EntityType.IBAN, grouped(CH_IBAN_WITH_AHV)),
        (EntityType.CH_AHV, f"{AHV_COMPACT[:4]} {AHV_COMPACT[4:]}"),
    ]


# --------------------------------------------------------------------------------------
# Regression cases for two mutants the oracle tests above let pass (review of the change)
# --------------------------------------------------------------------------------------


def _iban_with_dotted_ahv(value: str) -> str:
    """A Swiss IBAN written with the AHV number of its account part in the dotted AHV form:
    the AHV recognizer finds it inside the IBAN span."""
    assert value[8:] == AHV_COMPACT
    return f"{value[:4]} {value[4:8]} {ahv_dotted(value[8:])}"


def test_valid_ahv_inside_a_heuristic_iban_stays_an_ahv_finding_and_blocks() -> None:
    """Only a valid IBAN swallows the AHV digits of its account part. With wrong check digits
    the IBAN is a heuristic finding and the valid AHV number stays a finding of its own, so
    the request is blocked. Kills the mutant that lets every IBAN candidate swallow AHV
    matches (without ``item.certainty is Certainty.CONFIRMED``), which weakens detection."""
    broken = _iban_with_dotted_ahv(broken_iban("CH", "0000" + AHV_COMPACT))
    valid = _iban_with_dotted_ahv(CH_IBAN_WITH_AHV)
    policy = policy_engine.parse_policy(
        default_policy_document(), policy_id="pol-oracle", version=1
    )
    detector = HeuristicDetector()

    text = f"Konto {broken} bitte prüfen"
    findings = [(f.entity, f.certainty, text[f.start : f.end]) for f in rules.scan(text)]
    assert findings == [
        (EntityType.IBAN, Certainty.HEURISTIC, broken),
        (EntityType.CH_AHV, Certainty.CONFIRMED, ahv_dotted(AHV_COMPACT)),
    ]
    result = pipeline.inspect([text], policy, detector)
    assert result.decision is Action.BLOCK
    assert result.block_reason is BlockReason.POLICY

    # Control: the same digits inside the valid IBAN stay one IBAN finding, no block.
    text = f"Konto {valid} bitte prüfen"
    findings = [(f.entity, f.certainty, text[f.start : f.end]) for f in rules.scan(text)]
    assert findings == [(EntityType.IBAN, Certainty.CONFIRMED, valid)]
    assert pipeline.inspect([text], policy, detector).decision is not Action.BLOCK


def test_ahv_inside_the_outer_of_two_nested_valid_ibans_is_dropped() -> None:
    """Containment uses the running maximum of the IBAN ends: the later-starting inner IBAN
    ends before the AHV match ends, the outer IBAN still contains it. Kills the mutant that
    compares with the end of the last IBAN starting at or before the AHV match only."""
    outer = Candidate(0, 40, EntityType.IBAN, Certainty.CONFIRMED, RECOGNIZER_IBAN)
    inner = Candidate(5, 20, EntityType.IBAN, Certainty.CONFIRMED, RECOGNIZER_IBAN)
    inside = Candidate(10, 30, EntityType.CH_AHV, Certainty.CONFIRMED, RECOGNIZER_AHV)
    for candidates in ([outer, inner, inside], [inside, inner, outer]):
        result = rules._without_double_matches(list(candidates), 50)
        assert sorted(result, key=lambda item: item.start) == [outer, inner]
        assert set(result) == set(_oracle_without_double_matches(list(candidates), 50))
