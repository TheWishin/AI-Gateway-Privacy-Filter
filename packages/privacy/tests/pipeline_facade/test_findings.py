"""Internal span helpers: placeholder containment and the overlap resolution guard."""

from __future__ import annotations

from types import ModuleType

import pytest
from gw_privacy import _findings as findings_module
from gw_privacy import egress, output, pipeline, transform
from gw_privacy._findings import PlaceholderSpans, verify_resolution
from gw_privacy.types import Action, EntityType, Finding, Source
from hypothesis import given, settings
from hypothesis import strategies as st

from .conftest import fake_resolve, make_policy

_ENTITIES = [EntityType.PERSON, EntityType.EMAIL, EntityType.IBAN, EntityType.PHONE]


def test_placeholder_spans_containment() -> None:
    text = "Frau [PERSON_1] und [PERSON_2]"
    spans = PlaceholderSpans(text, frozenset({"[PERSON_1]"}))
    inside = Finding(EntityType.PERSON, 5, 15, Source.MODEL)
    partly = Finding(EntityType.PERSON, 0, 15, Source.MODEL)
    unknown = Finding(EntityType.PERSON, 20, 30, Source.MODEL)
    assert spans.contains(inside)
    assert not spans.contains(partly)
    assert not spans.contains(unknown)
    assert spans.without_contained([inside, partly, unknown]) == [partly, unknown]
    assert "PERSON" not in repr(spans)


@st.composite
def _finding_lists(draw: st.DrawFn) -> list[Finding]:
    count = draw(st.integers(min_value=0, max_value=8))
    result = []
    for _ in range(count):
        start = draw(st.integers(min_value=0, max_value=40))
        length = draw(st.integers(min_value=1, max_value=12))
        entity = draw(st.sampled_from(_ENTITIES))
        source = draw(st.sampled_from(list(Source)))
        result.append(Finding(entity, start, start + length, source))
    return result


@settings(deadline=None, derandomize=True, max_examples=100)
@given(_finding_lists())
def test_property_guard_accepts_a_correct_resolution(findings: list[Finding]) -> None:
    policy = make_policy(PHONE=Action.ALLOW)
    resolved = fake_resolve(findings, policy)
    verify_resolution(findings, resolved, policy)
    protective = [f for f in resolved if policy.action_for(f.entity) is not Action.ALLOW]
    if protective:
        dropped = [f for f in resolved if f is not protective[0]]
        with pytest.raises(ValueError, match="dropped"):
            verify_resolution(findings, dropped, policy)


def test_guard_rejects_weakened_and_overlapping_results() -> None:
    policy = make_policy()
    iban = Finding(EntityType.IBAN, 0, 10, Source.RULE)
    with pytest.raises(ValueError, match="weakened"):
        verify_resolution([iban], [Finding(EntityType.PERSON, 0, 10, Source.MODEL)], policy)
    with pytest.raises(ValueError, match="overlap"):
        verify_resolution(
            [iban],
            [iban, Finding(EntityType.EMAIL, 5, 12, Source.RULE)],
            policy,
        )
    with pytest.raises(ValueError, match="dropped"):
        verify_resolution([iban], [Finding(EntityType.IBAN, 0, 5, Source.RULE)], policy)
    verify_resolution([iban], [Finding(EntityType.IBAN, 0, 12, Source.RULE)], policy)


@pytest.mark.parametrize("module", [findings_module, egress, output, pipeline, transform])
def test_no_module_level_state(module: ModuleType) -> None:
    # INV-42: no mapping, cache or buffer may outlive a call.
    for name, value in vars(module).items():
        if name.startswith("__"):
            continue
        assert not isinstance(value, (dict, list, set, bytearray)), name
        assert not hasattr(value, "cache_info"), name
