from __future__ import annotations

import pytest
from gateway.platform.errors import ErrorCode, ErrorReason, GatewayError
from gateway.platform.strict_json import parse_strict_json


def _reason(raw: bytes) -> ErrorReason | None:
    with pytest.raises(GatewayError) as info:
        parse_strict_json(raw)
    assert info.value.code is ErrorCode.INVALID_REQUEST
    return info.value.reason


def test_valid_object() -> None:
    assert parse_strict_json(b'{"a": 1, "b": [true, null]}') == {"a": 1, "b": [True, None]}


def test_duplicate_key_rejected_at_any_depth() -> None:
    assert _reason(b'{"model": "a", "model": "b"}') is ErrorReason.DUPLICATE_KEY
    assert _reason(b'{"m": [{"role": "user", "role": "assistant"}]}') is ErrorReason.DUPLICATE_KEY


@pytest.mark.parametrize("raw", [b'{"a": NaN}', b'{"a": Infinity}', b'{"a": -Infinity}'])
def test_non_finite_numbers_rejected(raw: bytes) -> None:
    assert _reason(raw) is ErrorReason.MALFORMED_JSON


def test_invalid_utf8_rejected() -> None:
    assert _reason(b'{"a": "\xff"}') is ErrorReason.MALFORMED_JSON


def test_deep_nesting_rejected() -> None:
    raw = b"[" * 40 + b"]" * 40
    assert _reason(raw) is ErrorReason.LIMIT_EXCEEDED


def test_error_never_contains_input() -> None:
    secret_like = b'{"text": "Frau Erika Muster", "text": "x"}'
    with pytest.raises(GatewayError) as info:
        parse_strict_json(secret_like)
    assert "Erika" not in str(info.value)
    assert "Erika" not in repr(info.value.body_details())
