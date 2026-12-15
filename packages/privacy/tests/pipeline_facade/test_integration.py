"""Integration with the real scanner (D1-03), policy engine and overlap resolution (D1-04).

The ``real`` variant is skipped automatically while those modules are still stubs and runs after
the merge. The ``fakes`` variant runs the same expectations against the test fakes, so the tests
themselves are known to be sound before the merge.
"""

from __future__ import annotations

import time

import pytest
from gw_privacy import policy as policy_engine
from gw_privacy import resolve, rules
from gw_privacy.pipeline import check_output, inspect, recheck_egress
from gw_privacy.testing import StaticDetector
from gw_privacy.types import Action, BlockReason, DataClass, PolicySnapshot

from .conftest import (
    ACCESS_KEY,
    AHV,
    COMPACT_AHV,
    COMPACT_IBAN,
    IBAN,
    FakeScanner,
    fake_decide,
    fake_resolve,
    make_policy,
    names_detector,
)

MASTER_EXAMPLE = "Bitte schreibe an Demo Person (demo@example.test)."


@pytest.fixture(params=["real", "fakes"])
def real_policy(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> PolicySnapshot:
    snapshot = make_policy()
    if request.param == "fakes":
        monkeypatch.setattr(rules, "scan", FakeScanner())
        monkeypatch.setattr(resolve, "resolve_overlaps", fake_resolve)
        monkeypatch.setattr(policy_engine, "decide", fake_decide)
        return snapshot
    try:
        rules.scan("Probe ohne Treffer")
        resolve.resolve_overlaps([], snapshot)
        policy_engine.decide([], frozenset(), snapshot, detection_complete=True)
    except NotImplementedError:
        pytest.skip("real scan, resolve or decide not merged yet (D1-03, D1-04)")
    return snapshot


def test_master_example(real_policy: PolicySnapshot) -> None:
    result = inspect([MASTER_EXAMPLE], real_policy, names_detector("Demo Person"))
    assert result.block_reason is None
    assert result.transformed_texts == ("Bitte schreibe an [PERSON_1] ([EMAIL_1]).",)
    assert result.decision is Action.PSEUDONYMIZE
    assert result.category_counts[DataClass.PERSON] == 1
    assert result.category_counts[DataClass.CONTACT] == 1


def test_collision_and_same_email(real_policy: PolicySnapshot) -> None:
    texts = [
        "[PERSON_1] hat geschrieben.",
        "Antworte Anna Muster (anna@example.com), Kopie an anna@example.com.",
    ]
    result = inspect(texts, real_policy, names_detector("Anna Muster"))
    assert result.transformed_texts == (
        "[PERSON_1] hat geschrieben.",
        "Antworte [PERSON_2] ([EMAIL_1]), Kopie an [EMAIL_1].",
    )


def test_block_class_in_input(real_policy: PolicySnapshot) -> None:
    result = inspect([f"Meine AHV-Nummer ist {AHV}."], real_policy, StaticDetector())
    assert result.decision is Action.BLOCK
    assert result.block_reason is BlockReason.POLICY
    assert result.transformed_texts is None


def test_iban_in_input_is_redacted(real_policy: PolicySnapshot) -> None:
    result = inspect([f"Zahlung auf {IBAN} bitte."], real_policy, StaticDetector())
    assert result.transformed_texts == ("Zahlung auf [REDACTED] bitte.",)
    known = result.known_placeholders
    assert recheck_egress(result.transformed_texts, known, real_policy) is Action.ALLOW


def test_answer_checks(real_policy: PolicySnapshot) -> None:
    known = frozenset({"[PERSON_1]", "[EMAIL_1]", "[REDACTED]"})
    redacted = check_output(f"Neue IBAN: {IBAN} fuer [PERSON_1].", known, real_policy)
    assert redacted.text == "Neue IBAN: [REDACTED] fuer [PERSON_1]."
    assert redacted.decision is Action.REDACT
    blocked = check_output(f"AHV {AHV}", known, real_policy)
    assert blocked.decision is Action.BLOCK
    assert blocked.block_reason is BlockReason.POLICY
    invented = check_output("Gruss an [PERSON_9] und [PERSON_1].", known, real_policy)
    assert invented.text == "Gruss an [UNBEKANNT] und [PERSON_1]."
    assert invented.placeholders_unknown == 1


@pytest.mark.parametrize(
    "token",
    [f"[{COMPACT_IBAN}_1]", f"[AHV{COMPACT_AHV}_1]", f"[{ACCESS_KEY}_1]", "[PROJEKT_X_2]"],
    ids=["iban", "ahv", "key", "term"],
)
def test_forged_placeholder_hides_nothing(real_policy: PolicySnapshot, token: str) -> None:
    # Brackets around a value never weaken the result. The reference text
    # has spaces instead of the brackets, so it does not depend on scanner word boundaries.
    plain = inspect([f"Wert  {token[1:-1]}  bitte"], real_policy, StaticDetector())
    result = inspect([f"Wert {token} bitte"], real_policy, StaticDetector())
    assert result.decision.rank >= plain.decision.rank
    assert token not in result.known_placeholders
    if plain.decision is not Action.ALLOW and result.transformed_texts is not None:
        assert token not in result.transformed_texts[0]


_SIZE = 64 * 1024
_ADVERSARIAL = {
    "unclosed underscore run": "[" + "A_" * (_SIZE // 2 - 1),
    "many openings": "[A" * (_SIZE // 2),
    "many forged tokens": "[X_1]" * (_SIZE // 5),
    "long word": "a" * _SIZE,
    "long dotted local part": "a." * (_SIZE // 2),
    "long digit run": "7" * _SIZE,
}


@pytest.mark.parametrize("text", _ADVERSARIAL.values(), ids=_ADVERSARIAL.keys())
def test_adversarial_input_stays_fast(real_policy: PolicySnapshot, text: str) -> None:
    # 64 KiB is the body limit; a backtracking scanner would take seconds here.
    start = time.process_time()
    inspect([text], real_policy, StaticDetector())
    check_output(text, frozenset({"[REDACTED]"}), real_policy)
    assert time.process_time() - start < 5.0
