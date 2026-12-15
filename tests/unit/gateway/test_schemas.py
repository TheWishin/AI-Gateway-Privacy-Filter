"""Contract tests for the Pydantic models (ST-API-06, T07, T25 proposal)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pydantic
import pytest
from gateway.api.schemas.common import ErrorDetails
from gateway.api.schemas.control import (
    ApiKeyCreateRequest,
    LoginRequest,
    PolicyCreateRequest,
    PolicyList,
    ProviderConfigCreateRequest,
)
from gateway.api.schemas.data import ChatCompletionRequest, PrivacyPreviewRequest
from gateway.platform.errors import ErrorReason, GatewayError
from gateway.platform.validation import validate_model
from gw_privacy.policy.defaults import default_policy_document

EXAMPLES = Path(__file__).resolve().parents[3] / "docs" / "design" / "api" / "examples"


def _chat(**overrides: Any) -> dict[str, Any]:
    body: dict[str, Any] = {"model": "demo", "messages": [{"role": "user", "content": "Hallo"}]}
    body.update(overrides)
    return body


def _reject(model: type, data: Any) -> GatewayError:
    with pytest.raises(GatewayError) as info:
        validate_model(model, data)
    return info.value


def test_minimal_chat_request_is_valid() -> None:
    request = validate_model(ChatCompletionRequest, _chat())
    assert request.messages[0].role == "user"


def test_documented_chat_examples_are_valid() -> None:
    examples = json.loads((EXAMPLES / "chat-completions-requests.json").read_text("utf-8"))
    for example in examples["examples"]:
        if example["expected_decision"] is None:  # documented schema error (CC-REQ-07)
            _reject(ChatCompletionRequest, example["body"])
        else:
            validate_model(ChatCompletionRequest, example["body"])


def test_documented_unsupported_parameters_are_rejected() -> None:
    examples = json.loads((EXAMPLES / "unsupported-parameters.json").read_text("utf-8"))
    for example in examples["examples"]:
        request = example["request"]
        body = request.get("body")
        if request.get("path") != "/v1/chat/completions" or not isinstance(body, dict):
            continue
        if example["expected_response"]["status"] != 400:
            continue
        _reject(ChatCompletionRequest, body)


@pytest.mark.parametrize(
    ("overrides", "reason"),
    [
        ({"stream": True}, ErrorReason.UNSUPPORTED_FEATURE),
        ({"tools": []}, ErrorReason.UNKNOWN_FIELD),
        ({"temperature": 0.2}, ErrorReason.UNKNOWN_FIELD),
        ({"max_tokens": 2049}, ErrorReason.LIMIT_EXCEEDED),
        ({"max_tokens": "10"}, ErrorReason.INVALID_VALUE),
        ({"messages": []}, ErrorReason.LIMIT_EXCEEDED),
        ({"messages": [{"role": "user", "content": "x"}] * 31}, ErrorReason.LIMIT_EXCEEDED),
        ({"messages": [{"role": "system", "content": "x"}]}, ErrorReason.INVALID_VALUE),
        ({"response_format": {"type": "json_object"}}, ErrorReason.UNSUPPORTED_FEATURE),
        ({"model": "Not A Valid Alias"}, ErrorReason.INVALID_VALUE),
    ],
)
def test_chat_request_rejections(overrides: dict[str, Any], reason: ErrorReason) -> None:
    assert _reject(ChatCompletionRequest, _chat(**overrides)).reason is reason


def test_unknown_field_name_is_not_echoed() -> None:
    error = _reject(ChatCompletionRequest, _chat(**{"Frau_Erika_Muster": 1}))
    assert "Erika" not in json.dumps(error.body_details())


def test_content_is_never_echoed() -> None:
    error = _reject(
        ChatCompletionRequest,
        {"model": "demo", "messages": [{"role": "user", "content": "Frau Erika Muster", "x": 1}]},
    )
    assert "Erika" not in json.dumps(error.body_details())


def test_preview_request() -> None:
    validate_model(PrivacyPreviewRequest, {"model": "demo", "text": "Hallo"})
    _reject(PrivacyPreviewRequest, {"model": "demo", "text": ""})
    _reject(PrivacyPreviewRequest, {"model": "demo", "text": "x" * 65_537})


def test_default_policy_document_matches_schema() -> None:
    validate_model(PolicyCreateRequest, {"definition": default_policy_document()})


def test_policy_definition_v1_is_rejected() -> None:
    document = default_policy_document()
    document["schema_version"] = 1
    _reject(PolicyCreateRequest, {"definition": document})


def test_control_requests() -> None:
    validate_model(LoginRequest, {"password": "x"})
    validate_model(ApiKeyCreateRequest, {"expires_in_days": 30})
    _reject(ApiKeyCreateRequest, {"expires_in_days": 0})
    validate_model(
        ProviderConfigCreateRequest,
        {
            "name": "openai",
            "adapter_type": "openai_compatible_external",
            "endpoint_ref": "openai-api",
            "region_claim": "US",
        },
    )
    _reject(
        ProviderConfigCreateRequest,
        {
            "name": "custom",
            "adapter_type": "openai_compatible_external",
            "endpoint_ref": "x1",
            "region_claim": "US",
        },
    )


def test_optional_fields_keep_the_contract_limits() -> None:
    # The limits of gateway-d1.yaml also hold where the field is optional (``anyOf`` branch).
    provider = {
        "name": "openai",
        "adapter_type": "openai_compatible_external",
        "endpoint_ref": "openai-api",
        "region_claim": "US",
    }
    validate_model(ProviderConfigCreateRequest, dict(provider, secret="s" * 4096))
    _reject(ProviderConfigCreateRequest, dict(provider, secret="s" * 4097))
    with pytest.raises(pydantic.ValidationError):
        PolicyList(data=[], next_cursor="c" * 513)
    with pytest.raises(pydantic.ValidationError):
        ErrorDetails(param="/" + "a" * 128)
