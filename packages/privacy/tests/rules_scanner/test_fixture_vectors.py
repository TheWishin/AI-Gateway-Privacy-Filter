"""Recognizer fixture vectors (tests/fixtures/recognizers, T01, T02) against ``scan``.

Each vector is compared on the D1 rule types its file is about. Deviations are listed
explicitly with their reason; every other vector must match exactly.
"""

from __future__ import annotations

import pytest
from gw_privacy.rules import ScanError, scan
from gw_privacy.types import Certainty, EntityType

from ._support import Vector, load_vectors

VECTORS = list(load_vectors())

#: Fixtures expect "no span" where D1 reports a HEURISTIC finding: a look-alike with an invalid
#: check digit is a finding (ST-RULE-11, Certainty docstring), the decision stays fail closed.
_INVALID_CHECK_DIGIT = "invalid check digit: HEURISTIC finding (ST-RULE-11), fixture expects none"
#: Luhn-valid numbers that the fixture reclassifies (IMEI, ICCID, order numbers by context).
#: DEVICE_ID is no D1 type and context suppression is not in D1: over-detection, fail closed.
_LUHN_RECLASS = "Luhn-valid look-alike reported as card (no DEVICE_ID or context rule in D1)"

#: id -> (kind, reason). Kinds: "over" (expected spans are a subset of the findings),
#: "blocked" (the scan refuses with ScanError), "candidates" (the rule candidates of the
#: vector match; the expectation is the merged result of the resolver), "disclaimer" (the
#: marking is reported as HEURISTIC, the disclaimer flag has no channel in Finding).
DEVIATIONS: dict[str, tuple[str, str]] = {
    **{f"ahv-heu-0{i}": ("over", _INVALID_CHECK_DIGIT) for i in range(1, 6)},
    "trennzeichen-leerraum-013": ("over", _INVALID_CHECK_DIGIT),
    "trennzeichen-leerraum-024": ("over", _INVALID_CHECK_DIGIT),
    "trennzeichen-leerraum-031": ("over", _INVALID_CHECK_DIGIT),
    "vk-ahv-fw-bad": ("over", _INVALID_CHECK_DIGIT),
    "vk-card-fw-bad": ("over", _INVALID_CHECK_DIGIT),
    "trennzeichen-leerraum-043": (
        "over",
        "line break inside an AHV number is joined (AHV fixture vectors require it)",
    ),
    "trennzeichen-leerraum-056": (
        "over",
        "an ellipsis between digit groups becomes dots under NFKC (documented limit)",
    ),
    "trennzeichen-leerraum-058": ("over", "valid IBAN glued to a keyword is reported"),
    "vk-ahv-paren": ("over", "digit-full-stop forms fold to digits (documented limit)"),
    "zw-ahv-lrm-delegiert": ("over", "the left-to-right mark is removed by the normalizer"),
    "phone-ch-n16": ("over", "international numbers are phone findings in D1"),
    "phone-ch-u09": ("over", "international numbers are phone findings in D1"),
    "phone-ch-g03": ("over", "international numbers are phone findings in D1"),
    "iban-ch-li-neg-03": ("over", "IBANs of every registry country are findings in D1"),
    "iban-nb-ch-neg-01": ("over", "CH IBAN delegated by the neighbour file, found here"),
    **{
        f"luhn-la-{n:02d}": ("over", _LUHN_RECLASS)
        for n in (1, 4, 5, 6, 11, 12, 13, 14, 15, 21, 22, 28, 29, 36)
    },
    "t02-u-01": ("over", "unknown language is a decision of the pipeline, not of the scan"),
    "t02-o-02": ("candidates", "expectation is the merged union (resolver, proposal AEV-1)"),
    "t02-o-03": ("candidates", "expectation is the merged union (resolver, proposal AEV-1)"),
    "t02-o-04": ("candidates", "expectation is the merged union (resolver, proposal AEV-1)"),
    "t02-o-08": ("candidates", "expectation is the merged union (resolver, proposal AEV-1)"),
    **{
        f"confidentiality-markings-0{n}-{suffix}": ("disclaimer", "OP-1: no disclaimer flag")
        for n, suffix in (
            (38, "disclaimer-en-inline"),
            (39, "disclaimer-en-caps"),
            (40, "disclaimer-de-heading"),
            (41, "disclaimer-fr"),
        )
    },
    "tenant-term-lists-041-limit-greek-zeta": (
        "over",
        "Greek capital Zeta is folded to Z (homoglyph map), the documented limit is closed",
    ),
    "vk-block-expansion": ("blocked", "NFKC expansion bomb: EXPANSION_LIMIT (rule K10)"),
    "zw-iban-deprecated": ("blocked", "deprecated format character: FORBIDDEN_CHARACTER (N2)"),
    "zw-iban-annotation": ("blocked", "interlinear annotation: FORBIDDEN_CHARACTER (N2)"),
    "zw-email-tags": ("blocked", "tag characters outside a flag: FORBIDDEN_CHARACTER (N2)"),
    "tenant-term-lists-048-evasion-tag-char": (
        "blocked",
        "tag character outside a flag: FORBIDDEN_CHARACTER (ADR-015 N2 blocks the field)",
    ),
    "vk-block-segment": ("blocked", "combining mark flood: SEGMENT_TOO_LONG (rule K3)"),
}


def _got(vector: Vector) -> set[tuple[str, int, int]]:
    findings = scan(vector.text, custom_terms=vector.custom_terms)
    return {
        (f.entity.value, f.start, f.end)
        for f in findings
        if f.entity.value in vector.owned
        # Tenant-term vectors are about tenant terms only, not about generic markings.
        and not (vector.custom_terms and f.recognizer != "rule.custom_term")
    }


def test_deviation_list_is_current() -> None:
    assert set(DEVIATIONS) <= {vector.id for vector in VECTORS}
    assert len(VECTORS) > 500


@pytest.mark.parametrize("vector", VECTORS, ids=lambda v: v.id)
def test_vector(vector: Vector) -> None:
    kind, _reason = DEVIATIONS.get(vector.id, ("exact", ""))
    if kind == "blocked":
        with pytest.raises(ScanError):
            scan(vector.text, custom_terms=vector.custom_terms)
        return
    got = _got(vector)
    if kind == "exact":
        assert got == vector.expected
    elif kind == "over":
        assert vector.expected <= got
    elif kind == "candidates":
        assert got == vector.candidates
    else:
        assert kind == "disclaimer"
        findings = scan(vector.text)
        assert vector.expected <= got
        assert findings
        assert all(
            f.entity is EntityType.CONFIDENTIAL and f.certainty is Certainty.HEURISTIC
            for f in findings
        )
