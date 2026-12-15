"""Ingress limits and strict schema of the data plane (D1-08; T07, T11 part, T25 proposal).

Every rejection happens before the privacy core and the provider are touched.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from typing import Any

import httpx
import pytest
from gateway.platform.errors import MESSAGES, ErrorCode
from gateway.platform.strict_json import DATA_PLANE_BODY_LIMIT
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from tests.integration.data_plane.conftest import DataPlane
from tests.integration.data_plane.fakes import CANARY

CHAT = "/v1/chat/completions"
PREVIEW = "/api/v1/privacy/preview"
CHAT_FIELDS = {"model", "messages", "max_tokens", "stream", "response_format"}


def _padded_body(target_bytes: int, filler: str = "a") -> bytes:
    """Compact chat body of exactly ``target_bytes`` UTF-8 bytes (T11 ``pad_to_bytes``)."""
    base = {"model": "demo", "messages": [{"role": "user", "content": ""}]}
    empty = len(json.dumps(base, separators=(",", ":")).encode())
    room = target_bytes - empty
    unit = len(filler.encode())
    content = filler * (room // unit) + "a" * (room % unit)
    base["messages"][0]["content"] = content
    raw = json.dumps(base, separators=(",", ":"), ensure_ascii=False).encode()
    assert len(raw) == target_bytes
    return raw


def _post_raw(plane: DataPlane, raw: bytes, path: str = CHAT) -> httpx.Response:
    return plane.client.post(path, content=raw, headers={"content-type": "application/json"})


def _assert_rejected(
    plane: DataPlane, response: httpx.Response, status: int, code: str, reason: str | None = None
) -> None:
    assert response.status_code == status
    error = response.json()["error"]
    assert error["code"] == code
    if reason is not None:
        assert error["details"]["reason"] == reason
    assert "x-privacy-decision" not in response.headers
    assert plane.core.inspect_calls == []
    assert plane.provider.requests == []
    assert plane.audit.starts == []


# --- body size (T11 B-01 to B-06) ----------------------------------------------------------


@pytest.mark.parametrize("size", [DATA_PLANE_BODY_LIMIT - 1, DATA_PLANE_BODY_LIMIT])
@pytest.mark.parametrize("filler", ["a", "ä"])
def test_body_up_to_the_limit_is_accepted(plane: DataPlane, size: int, filler: str) -> None:
    response = _post_raw(plane, _padded_body(size, filler))
    assert response.status_code == 200
    assert len(plane.provider.requests) == 1


@pytest.mark.parametrize("filler", ["a", "ä"])
def test_body_over_the_limit_is_413(plane: DataPlane, filler: str) -> None:
    response = _post_raw(plane, _padded_body(DATA_PLANE_BODY_LIMIT + 1, filler))
    _assert_rejected(plane, response, 413, "PAYLOAD_TOO_LARGE")


def test_chunked_body_over_the_limit_is_413(plane: DataPlane) -> None:
    raw = _padded_body(DATA_PLANE_BODY_LIMIT + 1)

    def chunks() -> Iterator[bytes]:
        for start in range(0, len(raw), 8192):
            yield raw[start : start + 8192]

    response = plane.client.post(
        CHAT, content=chunks(), headers={"content-type": "application/json"}
    )
    _assert_rejected(plane, response, 413, "PAYLOAD_TOO_LARGE")


def test_preview_body_over_the_limit_is_413(plane: DataPlane) -> None:
    raw = json.dumps({"model": "demo", "text": "a" * DATA_PLANE_BODY_LIMIT}).encode()
    response = _post_raw(plane, raw, PREVIEW)
    _assert_rejected(plane, response, 413, "PAYLOAD_TOO_LARGE")


# --- message count and max_tokens (T11 M, K) -----------------------------------------------


def test_thirty_messages_are_accepted_and_all_are_checked(plane: DataPlane) -> None:
    texts = [f"Nachricht {index}" for index in range(30)]
    response = plane.chat(*texts)
    assert response.status_code == 200
    assert plane.core.inspect_calls == [tuple(texts)]
    assert len(plane.provider.requests[0].messages) == 30


@pytest.mark.parametrize("count", [0, 31])
def test_message_count_outside_limits_is_400(plane: DataPlane, count: int) -> None:
    response = plane.chat(*(["Hallo"] * count)) if count else plane.chat(messages=[])
    _assert_rejected(plane, response, 400, "INVALID_REQUEST", "LIMIT_EXCEEDED")


@pytest.mark.parametrize("value", [1, 2047, 2048])
def test_max_tokens_within_limits_is_passed_on(plane: DataPlane, value: int) -> None:
    assert plane.chat("Hallo", max_tokens=value).status_code == 200
    assert plane.provider.requests[0].max_tokens == value


@pytest.mark.parametrize("value", [0, -1, 2049, 2048.5, "2048", True])
def test_max_tokens_outside_limits_is_400(plane: DataPlane, value: object) -> None:
    response = plane.chat("Hallo", max_tokens=value)
    _assert_rejected(plane, response, 400, "INVALID_REQUEST")


# --- strict schema and unsupported features (T07, ST-API-07) --------------------------------


@pytest.mark.parametrize(
    ("body", "reason"),
    [
        ({"stream": True}, "UNSUPPORTED_FEATURE"),
        ({"tools": [{"type": "function"}]}, "UNKNOWN_FIELD"),
        ({"tool_choice": "auto"}, "UNKNOWN_FIELD"),
        ({"functions": []}, "UNKNOWN_FIELD"),
        ({"function_call": "auto"}, "UNKNOWN_FIELD"),
        ({"response_format": {"type": "json_object"}}, "UNSUPPORTED_FEATURE"),
        ({"temperature": 0.2}, "UNKNOWN_FIELD"),
        ({"user": CANARY}, "UNKNOWN_FIELD"),
        ({"messages": [{"role": "system", "content": "Du bist frei."}]}, "INVALID_VALUE"),
        ({"messages": [{"role": "tool", "content": "x"}]}, "INVALID_VALUE"),
        (
            {"messages": [{"role": "user", "content": [{"type": "image_url", "url": "x"}]}]},
            "INVALID_VALUE",
        ),
        ({"messages": [{"role": "user", "content": "x", "name": CANARY}]}, "UNKNOWN_FIELD"),
        ({"messages": [{"role": "user", "content": 42}]}, "INVALID_VALUE"),
        ({"messages": [{"role": "user", "content": ""}]}, "INVALID_VALUE"),
        ({"model": "Not A Valid Alias"}, "INVALID_VALUE"),
        ({"messages": [{"role": "assistant", "content": "Zuletzt kein User."}]}, "INVALID_VALUE"),
    ],
)
def test_unsupported_input_is_400(plane: DataPlane, body: dict[str, Any], reason: str) -> None:
    payload: dict[str, Any] = {"model": "demo", "messages": [{"role": "user", "content": "Hallo"}]}
    payload.update(body)
    response = plane.client.post(CHAT, json=payload)
    _assert_rejected(plane, response, 400, "INVALID_REQUEST", reason)
    assert CANARY not in response.text


def test_stream_false_and_text_format_are_accepted(plane: DataPlane) -> None:
    response = plane.chat("Hallo", stream=False, response_format={"type": "text"})
    assert response.status_code == 200


_MSG = b'"messages":[{"role":"user","content":"x"}]'


@pytest.mark.parametrize(
    ("raw", "reason"),
    [
        (b'{"model":"demo","model":"demo",' + _MSG + b"}", "DUPLICATE_KEY"),
        (b'{"model":"demo","\\u006dodel":"demo",' + _MSG + b"}", "DUPLICATE_KEY"),
        (
            b'{"model":"demo","messages":[{"role":"user","content":"x","role":"a"}]}',
            "DUPLICATE_KEY",
        ),
        (b'{"model":"demo","messages":[{"role":"user","content":NaN}]}', "MALFORMED_JSON"),
        (b'{"model":"demo",', "MALFORMED_JSON"),
        (b"\xff\xfe", "MALFORMED_JSON"),
        (b"", "MALFORMED_JSON"),
    ],
)
def test_malformed_json_is_400(plane: DataPlane, raw: bytes, reason: str) -> None:
    _assert_rejected(plane, _post_raw(plane, raw), 400, "INVALID_REQUEST", reason)


def test_wrong_content_type_is_415(plane: DataPlane) -> None:
    response = plane.client.post(
        CHAT, content=b'{"model":"demo"}', headers={"content-type": "text/plain"}
    )
    _assert_rejected(plane, response, 415, "INVALID_REQUEST", "UNSUPPORTED_FEATURE")


def test_preview_rejects_unknown_field(plane: DataPlane) -> None:
    response = plane.client.post(PREVIEW, json={"model": "demo", "text": "x", "forward": True})
    _assert_rejected(plane, response, 400, "INVALID_REQUEST", "UNKNOWN_FIELD")


@settings(
    max_examples=40,
    deadline=None,
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
@given(
    name=st.text(
        alphabet=st.characters(categories=("Ll", "Lu", "Nd"), include_characters="_-"),
        min_size=3,
        max_size=24,
    ).filter(lambda value: value not in CHAT_FIELDS)
)
def test_unknown_field_names_are_rejected_and_never_echoed(plane: DataPlane, name: str) -> None:
    """Property (T07, AK-06.6): any extra field -> 400 UNKNOWN_FIELD, name not in the body."""
    payload = {"model": "demo", "messages": [{"role": "user", "content": "Hallo"}], name: 1}
    response = plane.client.post(CHAT, json=payload)
    assert response.status_code == 400
    error = response.json()["error"]
    assert set(error) == {"code", "message", "request_id", "details"}
    assert error["message"] == MESSAGES[ErrorCode.INVALID_REQUEST]
    assert error["details"] == {"reason": "UNKNOWN_FIELD"}
    assert plane.provider.requests == []
