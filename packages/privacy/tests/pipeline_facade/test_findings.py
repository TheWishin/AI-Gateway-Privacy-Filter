"""Internal span helpers: issuable placeholders, neutral scan view, placeholder containment and
the overlap resolution guard."""

from __future__ import annotations

import unicodedata
from collections.abc import Sequence
from types import ModuleType

import pytest
from gw_privacy import _findings as findings_module
from gw_privacy import egress, output, pipeline, rules, transform
from gw_privacy._findings import (
    ISSUABLE_PLACEHOLDER,
    PlaceholderSpans,
    is_issuable_placeholder,
    known_tokens,
    neutral_view,
    scan_rules,
    verify_resolution,
)
from gw_privacy.types import (
    PLACEHOLDER_LABEL,
    PLACEHOLDER_PATTERN,
    Action,
    EntityType,
    Finding,
    PolicySnapshot,
    Source,
)
from hypothesis import given, settings
from hypothesis import strategies as st

from .conftest import COMPACT_IBAN, FakeScanner, fake_resolve, make_policy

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


def test_forged_tokens_are_never_spans() -> None:
    # Even if a caller passes a forged token, it exempts nothing.
    forged = f"[{COMPACT_IBAN}_1]"
    text = f"Konto {forged} und [PERSON_1]"
    spans = PlaceholderSpans(text, frozenset({forged, "[PERSON_1]"}))
    start = text.index(COMPACT_IBAN)
    assert not spans.contains(Finding(EntityType.IBAN, start, start + 21, Source.RULE))
    person = text.index("[PERSON_1]")
    assert spans.contains(Finding(EntityType.PERSON, person, person + 10, Source.MODEL))


def test_issuable_placeholders() -> None:
    for label in PLACEHOLDER_LABEL.values():
        assert is_issuable_placeholder(f"[{label}_1]")
        assert is_issuable_placeholder(f"[{label}_9999]")
        assert not is_issuable_placeholder(f"[{label}_0]")
        assert not is_issuable_placeholder(f"[{label}X_1]")
        assert not is_issuable_placeholder(f"[X{label}_1]")
    assert is_issuable_placeholder("[REDACTED]")
    for token in ("[REDACTED_1]", "[UNBEKANNT]", "[PERSON_1", "PERSON_1", "[Person_1]", ""):
        assert not is_issuable_placeholder(token)
    assert known_tokens(["[PERSON_1]", f"[{COMPACT_IBAN}_1]", "[FOO_2]"]) == {
        "[PERSON_1]",
        "[REDACTED]",
    }
    assert known_tokens([]) == {"[REDACTED]"}


_FRAGMENTS = ["[", "]", "_", "1", "0", "42", "A", "X", "PERSON", "HIGH", "RISK", "IP", "REDACTED"]
_WIDE = ["\uff3b", "\uff3d", "\ufe47", "\ufe48", "\uff30", "\uff11", "\u200b"]


@settings(deadline=None, derandomize=True, max_examples=300)
@given(st.lists(st.sampled_from([*_FRAGMENTS, *_WIDE, " ", "x"]), max_size=30).map("".join))
def test_property_issuable_pattern_is_the_grammar_filtered_by_label(text: str) -> None:
    labels = set(PLACEHOLDER_LABEL.values())
    expected = [
        match.span()
        for match in PLACEHOLDER_PATTERN.finditer(text)
        if match.group(0) == "[REDACTED]" or match.group(1).rpartition("_")[0] in labels
    ]
    assert [match.span() for match in ISSUABLE_PLACEHOLDER.finditer(text)] == expected
    view = neutral_view(text)
    assert len(view) == len(text)
    # In the view only issuable placeholders keep the placeholder shape, also after the
    # normalization a scanner may apply (NFKC, invisible characters removed).
    assert [m.span() for m in PLACEHOLDER_PATTERN.finditer(view)] == expected
    normalized = unicodedata.normalize("NFKC", view).replace("\u200b", "")
    tokens = {text[start:end] for start, end in expected}
    assert {m.group(0) for m in PLACEHOLDER_PATTERN.finditer(normalized)} <= tokens


def test_neutral_view_keeps_only_issuable_brackets() -> None:
    text = f"Konto [{COMPACT_IBAN}_1] fuer [PERSON_1], [ANHANG_2] und [REDACTED]"
    assert neutral_view(text) == (
        f"Konto  {COMPACT_IBAN}_1  fuer [PERSON_1],  ANHANG_2  und [REDACTED]"
    )
    wide = f"Konto \uff3b{COMPACT_IBAN}_1\uff3d, [\u200bAHV_1], [1] a[0]"
    assert neutral_view(wide) == f"Konto  {COMPACT_IBAN}_1 ,  \u200bAHV_1 ,  1  a 0 "
    unchanged = "Hallo [PERSON_1] und [REDACTED]"
    assert neutral_view(unchanged) is unchanged


def test_scan_rules_unites_text_and_view_without_duplicates(
    monkeypatch: pytest.MonkeyPatch, policy: PolicySnapshot
) -> None:
    seen: list[str] = []
    fake = FakeScanner()

    def recording_scan(text: str, *, custom_terms: Sequence[str] = ()) -> list[Finding]:
        seen.append(text)
        return fake(text, custom_terms=custom_terms)

    monkeypatch.setattr(rules, "scan", recording_scan)
    text = f"Konto [{COMPACT_IBAN}_1] und a@example.com"
    findings = scan_rules(text, policy)
    assert [finding.entity for finding in findings] == [EntityType.IBAN, EntityType.EMAIL]
    assert seen == [text, neutral_view(text)]
    seen.clear()
    assert scan_rules("Hallo [PERSON_1]", policy) == []
    assert seen == ["Hallo [PERSON_1]"]


P_DE = "Pass" + "wort"
KW = "Kenn" + "wort"


@pytest.mark.parametrize(
    "text",
    [
        # The secret rule decides bracketed templates on the text; the view without brackets
        # must not turn their first word into a password (FP-NEUTRAL-VIEW-BRACKET).
        P_DE + ": [tempor\N{LATIN SMALL LETTER A WITH DIAERESIS}res " + P_DE + "]",
        KW + ": [Initial" + KW.lower() + "]",
        P_DE + ": ［Initial" + KW.lower() + "］",
    ],
)
def test_scan_rules_keeps_bracketed_templates(text: str, policy: PolicySnapshot) -> None:
    assert scan_rules(text, policy) == []


@pytest.mark.parametrize(
    ("text", "value"),
    [
        # A blank after the bracket: only the view finds the value, and it is kept.
        (P_DE + ": [ Sommer2026! ]", "Sommer2026!"),
        (P_DE + ": ［ Sommer2026! ］", "Sommer2026!"),
        ("PW: [ Haus2026! ]", "Haus2026!"),
        (P_DE + ": [ Sonnenblume ]", "Sonnenblume"),
    ],
)
def test_scan_rules_keeps_a_value_after_a_blanked_bracket(
    text: str, value: str, policy: PolicySnapshot
) -> None:
    findings = scan_rules(text, policy)
    assert [(f.entity, text[f.start : f.end]) for f in findings] == [(EntityType.SECRET, value)]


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
