"""Demo provider (D1-07): deterministic, offline, echoes placeholders only."""

from __future__ import annotations

import socket

import pytest
from gateway.adapters.providers.demo import (
    DEMO_INVENTED_PLACEHOLDER,
    DEMO_SYNTHETIC_IBAN,
    MAX_LISTED_PLACEHOLDERS,
    DemoProvider,
    placeholders_in,
)
from gateway.domain.providers import (
    DEMO_PROVIDER_ID,
    CanonicalRequest,
    ProviderError,
    ProviderPort,
    ProviderReason,
)
from hypothesis import given
from hypothesis import strategies as st

from tests.unit.gateway.providers.support import make_request

PROVIDER = DemoProvider()


def _answer(*messages: tuple[str, str], max_tokens: int = 2048) -> str:
    request = make_request(*messages, model="demo-offline", max_tokens=max_tokens)  # type: ignore[arg-type]
    return PROVIDER.complete(request, timeout_s=1.0).text


def _iban_is_valid(iban: str) -> bool:
    compact = iban.replace(" ", "")
    moved = compact[4:] + compact[:4]
    digits = "".join(str(int(ch, 36)) for ch in moved)
    return int(digits) % 97 == 1


def test_is_a_provider_port() -> None:
    assert isinstance(PROVIDER, ProviderPort)
    assert PROVIDER.provider_id == DEMO_PROVIDER_ID


def test_lists_received_placeholders_in_german() -> None:
    text = _answer(("user", "Bitte schreibe an Frau [PERSON_1] ([EMAIL_1])."))
    assert "Platzhalter: [PERSON_1], [EMAIL_1]." in text
    assert text.startswith("Demo-Anbieter (Simulation im Gateway, keine echte KI):")
    assert "Originalwerte habe ich nie gesehen" in text


def test_distinct_tokens_in_order_of_first_appearance() -> None:
    text = "Herr [PERSON_2] und [PERSON_1], wieder [PERSON_2], IBAN [REDACTED], [IP_1] [REDACTED]"
    assert placeholders_in(text) == ["[PERSON_2]", "[PERSON_1]", "[REDACTED]", "[IP_1]"]


def test_without_placeholders() -> None:
    text = _answer(("user", "Fasse die Vorteile flexibler Arbeitszeiten zusammen."))
    assert "Sie enthielt keine Platzhalter." in text


def test_only_the_last_user_message_counts() -> None:
    text = _answer(
        ("user", "Alt: [PERSON_7]"), ("assistant", "[EMAIL_3]"), ("user", "Neu: [PHONE_1]")
    )
    assert "[PHONE_1]" in text
    assert "[PERSON_7]" not in text and "[EMAIL_3]" not in text


def test_long_lists_are_capped() -> None:
    tokens = " ".join(f"[PERSON_{i}]" for i in range(1, MAX_LISTED_PLACEHOLDERS + 6))
    text = _answer(("user", tokens))
    assert f"[PERSON_{MAX_LISTED_PLACEHOLDERS}]" in text
    assert f"[PERSON_{MAX_LISTED_PLACEHOLDERS + 1}]" not in text
    assert "und 5 weitere" in text


@pytest.mark.parametrize(
    "trigger", ["Demo: Antwortprüfung", "demo: antwortpruefung", "DEMO: ANTWORTPRÜFUNG bitte"]
)
def test_answer_check_trigger(trigger: str) -> None:
    text = _answer(("user", f"{trigger} für [PERSON_1]"))
    assert DEMO_SYNTHETIC_IBAN in text
    assert DEMO_INVENTED_PLACEHOLDER in text
    assert "[PERSON_1]" in text


def test_trigger_iban_is_synthetic_and_valid() -> None:
    assert _iban_is_valid(DEMO_SYNTHETIC_IBAN)
    assert DEMO_SYNTHETIC_IBAN.replace(" ", "")[4:9] == "00000"  # test bank code


def test_no_trigger_no_iban() -> None:
    assert DEMO_SYNTHETIC_IBAN not in _answer(("user", "Antwortprüfung ohne Präfix"))


def test_raw_values_are_never_echoed() -> None:
    raw = "anna.muster@example.com"
    text = _answer(("user", f"Schreibe an {raw} und [PERSON_1]"))
    assert raw not in text


@given(
    st.lists(st.sampled_from(["[PERSON_1]", "[EMAIL_1]", "[IBAN_2]", "[REDACTED]"]), max_size=5),
    st.lists(st.text(alphabet="abcdefghijklmnop äöü.,!?0123456789", max_size=12), max_size=6),
    st.lists(st.text(alphabet="qrstuvwxyz ÄÖÜ-:;0123456789", max_size=12), max_size=6),
)
def test_answer_depends_only_on_placeholders(
    tokens: list[str], filler_a: list[str], filler_b: list[str]
) -> None:
    def text_with(filler: list[str]) -> str:
        parts = [
            f"{token} {filler[i] if i < len(filler) else ''}" for i, token in enumerate(tokens)
        ]
        return " ".join(parts) + " " + " ".join(filler)

    assert _answer(("user", text_with(filler_a))) == _answer(("user", text_with(filler_b)))


def test_deterministic_and_usage() -> None:
    request = make_request(("user", "Hallo [PERSON_1] du"), model="demo-offline")
    first = PROVIDER.complete(request, timeout_s=1.0)
    second = PROVIDER.complete(request, timeout_s=1.0)
    assert first == second
    assert first.finish_reason == "stop"
    assert first.usage.input_tokens == 3
    assert first.usage.output_tokens == len(first.text.split())


def test_max_tokens_cuts_the_answer() -> None:
    request = make_request(("user", "[PERSON_1]"), model="demo-offline", max_tokens=4)
    response = PROVIDER.complete(request, timeout_s=1.0)
    assert response.finish_reason == "length"
    assert len(response.text.split(" ")) == 4
    assert response.usage.output_tokens == 4


def test_works_without_any_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def no_network(*args: object, **kwargs: object) -> None:
        raise AssertionError("demo provider must not open sockets")

    monkeypatch.setattr(socket, "socket", no_network)
    monkeypatch.setattr(socket, "create_connection", no_network)
    assert "[EMAIL_1]" in _answer(("user", "[EMAIL_1]"))


def test_repr_has_no_content() -> None:
    assert repr(PROVIDER) == "DemoProvider()"


@pytest.mark.parametrize(
    ("request_", "timeout_s", "reason"),
    [
        (make_request(max_tokens=0), 1.0, ProviderReason.CAPABILITY_UNSUPPORTED),
        (
            CanonicalRequest(request_id="req_x", provider_model="demo", messages=(), max_tokens=5),
            1.0,
            ProviderReason.CAPABILITY_UNSUPPORTED,
        ),
        (make_request(), 0.0, ProviderReason.CONFIG_INVALID),
    ],
)
def test_invalid_input_fails_closed(
    request_: CanonicalRequest, timeout_s: float, reason: ProviderReason
) -> None:
    with pytest.raises(ProviderError) as info:
        PROVIDER.complete(request_, timeout_s=timeout_s)
    assert info.value.reason is reason
    assert info.value.dispatched is False
