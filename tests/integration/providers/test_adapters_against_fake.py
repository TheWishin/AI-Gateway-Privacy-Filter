"""OpenAI and Anthropic adapters against the in-process fake provider (D1-07, T04, T07, T10)."""

from __future__ import annotations

import logging
from typing import Any

import pytest
from fake_provider.app import CANARY, ReceivedRequest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from gateway.adapters.providers.anthropic import (
    ANTHROPIC_API_VERSION,
    ANTHROPIC_PAYLOAD_FIELDS,
    AnthropicAdapter,
)
from gateway.adapters.providers.openai import OPENAI_PAYLOAD_FIELDS, OpenAIAdapter
from gateway.adapters.providers.registry import GatewayProviderRegistry
from gateway.adapters.secrets import InMemoryProviderSecrets
from gateway.domain.providers import ProviderError, ProviderPort, ProviderReason
from gateway.platform.config import load_settings

from tests.conftest import TEST_ENV
from tests.unit.gateway.providers.support import FakeConfigs, config, make_request, synthetic_key

COMMON_HEADERS = {
    "host",
    "connection",
    "content-type",
    "content-length",
    "accept",
    "accept-encoding",
    "user-agent",
}
ALLOWED_HEADERS = {
    "openai": COMMON_HEADERS | {"authorization"},
    "anthropic": COMMON_HEADERS | {"x-api-key", "anthropic-version"},
}
PAYLOAD_FIELDS = {"openai": OPENAI_PAYLOAD_FIELDS, "anthropic": ANTHROPIC_PAYLOAD_FIELDS}
HOSTS = {"openai": "api.openai.com", "anthropic": "api.anthropic.com"}
TRANSFORMED = "Bitte schreibe an Frau [PERSON_1] ([EMAIL_1]) wegen [IBAN_1]."

ERROR_SCENARIOS = [
    ("fake-400", ProviderReason.UPSTREAM_REJECTED, 400),
    ("fake-401", ProviderReason.UPSTREAM_AUTH_FAILED, 401),
    ("fake-429", ProviderReason.UPSTREAM_RATE_LIMITED, 429),
    ("fake-500", ProviderReason.UPSTREAM_UNAVAILABLE, 500),
    ("fake-503", ProviderReason.UPSTREAM_UNAVAILABLE, 503),
    ("fake-redirect", ProviderReason.REDIRECT_REFUSED, 307),
    ("fake-invalid-json", ProviderReason.RESPONSE_NOT_JSON, None),
    ("fake-html", ProviderReason.RESPONSE_NOT_JSON, 200),
    ("fake-gzip", ProviderReason.RESPONSE_UNSUPPORTED, 200),
    ("fake-tool-call", ProviderReason.RESPONSE_UNSUPPORTED, None),
    ("fake-multi-choice", ProviderReason.RESPONSE_UNSUPPORTED, None),
    ("fake-refusal", ProviderReason.RESPONSE_UNSUPPORTED, None),
    ("fake-content-filter", ProviderReason.RESPONSE_UNSUPPORTED, None),
    ("fake-too-large", ProviderReason.RESPONSE_TOO_LARGE, 200),
    ("fake-empty", ProviderReason.RESPONSE_SCHEMA, None),
    ("fake-schema", ProviderReason.RESPONSE_SCHEMA, None),
]


def _adapter(
    provider: str,
    openai_http: TestClient,
    anthropic_http: TestClient,
    secrets: InMemoryProviderSecrets,
) -> ProviderPort:
    if provider == "openai":
        return OpenAIAdapter(client=openai_http, secrets=secrets)
    return AnthropicAdapter(client=anthropic_http, secrets=secrets)


def _received(app: FastAPI) -> list[ReceivedRequest]:
    received: list[ReceivedRequest] = app.state.received
    return received


@pytest.fixture(params=["openai", "anthropic"])
def provider(request: pytest.FixtureRequest) -> str:
    value: str = request.param
    return value


@pytest.fixture
def adapter(
    provider: str,
    openai_http: TestClient,
    anthropic_http: TestClient,
    secrets: InMemoryProviderSecrets,
) -> ProviderPort:
    return _adapter(provider, openai_http, anthropic_http, secrets)


def test_ok_answer_and_only_allowlisted_payload(
    provider: str, adapter: ProviderPort, fake_app: FastAPI
) -> None:
    request = make_request(
        ("user", "Vorher [PERSON_2]"),
        ("assistant", "Gerne."),
        ("user", TRANSFORMED),
        model="fake-ok",
    )
    response = adapter.complete(request, timeout_s=5.0)

    assert response.finish_reason == "stop"
    assert "[PERSON_1], [EMAIL_1], [IBAN_1]" in response.text
    assert (response.usage.input_tokens, response.usage.output_tokens) == (21, 9)

    (received,) = _received(fake_app)
    assert received.api == provider
    body: dict[str, Any] = received.body
    assert set(body) == PAYLOAD_FIELDS[provider]
    assert body["model"] == "fake-ok"
    assert body["stream"] is False
    assert all(set(m) == {"role", "content"} for m in body["messages"])
    assert [m["content"] for m in body["messages"]] == ["Vorher [PERSON_2]", "Gerne.", TRANSFORMED]
    assert set(received.headers) <= ALLOWED_HEADERS[provider]
    assert received.headers["host"] == HOSTS[provider]
    assert received.headers["user-agent"] == "gateway-ai"
    assert received.headers["accept-encoding"] == "identity"
    assert "req_test0001" not in str(body) and "req_test0001" not in str(received.headers)
    if provider == "openai":
        assert received.headers["authorization"] == f"Bearer {synthetic_key('openai')}"
    else:
        assert received.headers["x-api-key"] == synthetic_key("anthropic")
        assert received.headers["anthropic-version"] == ANTHROPIC_API_VERSION


def test_length_is_reported(adapter: ProviderPort) -> None:
    response = adapter.complete(make_request(model="fake-length"), timeout_s=5.0)
    assert response.finish_reason == "length"


@pytest.mark.parametrize(("scenario", "reason", "status"), ERROR_SCENARIOS)
def test_error_scenarios_fail_closed_without_provider_text(
    *,
    adapter: ProviderPort,
    fake_app: FastAPI,
    caplog: pytest.LogCaptureFixture,
    scenario: str,
    reason: ProviderReason,
    status: int | None,
) -> None:
    with caplog.at_level(logging.DEBUG), pytest.raises(ProviderError) as info:
        adapter.complete(make_request(model=scenario), timeout_s=5.0)
    error = info.value
    assert error.reason is reason
    assert error.upstream_status == status
    assert error.dispatched is True and error.timed_out is False
    assert error.__cause__ is None and error.__context__ is None
    for sink in (str(error), repr(error), repr(error.args), caplog.text):
        assert CANARY not in sink
    received = _received(fake_app)
    assert len(received) == 1  # no retry, no redirect followed, no fallback
    assert all(r.api != "other" for r in received)


def test_redirect_is_not_followed(adapter: ProviderPort, fake_app: FastAPI) -> None:
    with pytest.raises(ProviderError) as info:
        adapter.complete(make_request(model="fake-redirect"), timeout_s=5.0)
    assert info.value.reason is ProviderReason.REDIRECT_REFUSED
    assert [r.path for r in _received(fake_app)] in (["/v1/chat/completions"], ["/v1/messages"])


def test_slow_provider_hits_the_deadline(adapter: ProviderPort, fake_app: FastAPI) -> None:
    with pytest.raises(ProviderError) as info:
        adapter.complete(make_request(model="fake-timeout"), timeout_s=0.05)
    assert info.value.reason is ProviderReason.DEADLINE_EXCEEDED
    assert info.value.timed_out is True
    assert len(_received(fake_app)) == 1


def test_thinking_blocks_are_discarded(
    anthropic_http: TestClient, secrets: InMemoryProviderSecrets
) -> None:
    adapter = AnthropicAdapter(client=anthropic_http, secrets=secrets)
    response = adapter.complete(make_request(model="fake-thinking"), timeout_s=5.0)
    assert response.text.startswith("Synthetische Antwort der Fake-API.")


def test_registry_routes_to_the_fake_provider(fake_app: FastAPI, openai_http: TestClient) -> None:
    env = dict(TEST_ENV, GATEWAY_ALLOW_REAL_PROVIDERS="true", GATEWAY_OPENAI_MODEL="fake-ok")
    configs = FakeConfigs(config("openai", "openai_compatible_external", model=None))
    keys = InMemoryProviderSecrets()
    keys.set("openai", synthetic_key("openai"))
    registry = GatewayProviderRegistry(load_settings(env), configs, keys, http_client=openai_http)

    resolved = registry.resolve("openai")
    assert resolved is not None
    route, port = resolved
    assert route.provider_model == "fake-ok"
    request = make_request(("user", TRANSFORMED), model=route.provider_model)
    assert "[EMAIL_1]" in port.complete(request, timeout_s=5.0).text
    assert _received(fake_app)[0].body["model"] == "fake-ok"
    assert registry.resolve("anthropic") is None  # no config: not usable, no fallback
