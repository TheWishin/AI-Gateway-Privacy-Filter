"""OpenAI and Anthropic adapters (D1-07): request building and strict answer mapping."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import httpx
import pytest
from gateway.adapters.providers.anthropic import (
    ANTHROPIC_API_VERSION,
    ANTHROPIC_PAYLOAD_FIELDS,
    AnthropicAdapter,
    parse_message,
)
from gateway.adapters.providers.http import ANTHROPIC_MESSAGES_URL, OPENAI_CHAT_COMPLETIONS_URL
from gateway.adapters.providers.openai import (
    OPENAI_PAYLOAD_FIELDS,
    OpenAIAdapter,
    parse_chat_completion,
)
from gateway.adapters.secrets import InMemoryProviderSecrets
from gateway.domain.providers import (
    CanonicalMessage,
    CanonicalRequest,
    CanonicalResponse,
    ProviderError,
    ProviderPort,
    ProviderReason,
    TokenUsage,
)
from hypothesis import given, settings
from hypothesis import strategies as st

from tests.unit.gateway.providers.conftest import MockFactory
from tests.unit.gateway.providers.support import Recorder, make_request, synthetic_key

FIXTURES = Path(__file__).resolve().parents[3] / "fixtures" / "providers"
Adapter = OpenAIAdapter | AnthropicAdapter

OPENAI_OK = json.loads((FIXTURES / "openai" / "ok.json").read_text("utf-8"))["response"]
ANTHROPIC_OK = json.loads((FIXTURES / "anthropic" / "ok.json").read_text("utf-8"))["response"]


def _fixtures(provider: str) -> list[Any]:
    paths = sorted((FIXTURES / provider).glob("*.json"))
    assert len(paths) >= 20
    return [pytest.param(json.loads(p.read_text("utf-8")), id=p.stem) for p in paths]


def _check(result: CanonicalResponse | ProviderError, expect: dict[str, Any]) -> None:
    if "reason" in expect:
        assert isinstance(result, ProviderError)
        assert result.reason.value == expect["reason"]
        assert result.dispatched is True
    else:
        assert isinstance(result, CanonicalResponse)
        assert result.text == expect["text"]
        assert result.finish_reason == expect["finish_reason"]
        assert [result.usage.input_tokens, result.usage.output_tokens] == expect["usage"]


def _run(parse: Any, data: Any) -> CanonicalResponse | ProviderError:
    try:
        response: CanonicalResponse = parse(data)
    except ProviderError as error:
        return error
    return response


@pytest.mark.parametrize("case", _fixtures("openai"))
def test_openai_recorded_answers(case: dict[str, Any]) -> None:
    _check(_run(parse_chat_completion, case["response"]), case["expect"])


@pytest.mark.parametrize("case", _fixtures("anthropic"))
def test_anthropic_recorded_answers(case: dict[str, Any]) -> None:
    _check(_run(parse_message, case["response"]), case["expect"])


json_values = st.recursive(
    st.none() | st.booleans() | st.integers() | st.text(max_size=20),
    lambda children: (
        st.lists(children, max_size=4) | st.dictionaries(st.text(max_size=12), children, max_size=5)
    ),
    max_leaves=25,
)


@settings(max_examples=150)
@given(st.dictionaries(st.sampled_from(sorted(OPENAI_OK)), json_values, max_size=8))
def test_openai_parser_only_raises_provider_errors(data: dict[str, Any]) -> None:
    assert isinstance(
        _run(parse_chat_completion, {**OPENAI_OK, **data}), CanonicalResponse | ProviderError
    )


@settings(max_examples=150)
@given(st.dictionaries(st.sampled_from(sorted(ANTHROPIC_OK)), json_values, max_size=8))
def test_anthropic_parser_only_raises_provider_errors(data: dict[str, Any]) -> None:
    assert isinstance(
        _run(parse_message, {**ANTHROPIC_OK, **data}), CanonicalResponse | ProviderError
    )


# The same contract one level deeper: fields inside the nested objects get arbitrary JSON values.
# Same example budget as the top-level tests above: with it, the Anthropic test below found the
# non-string block type crash in 30 of 30 seeded runs. No deadline: these tests check which
# exceptions escape, not speed. deadline=None only matters in local runs: in CI, Hypothesis loads
# its built-in "ci" profile, which has no deadline anyway.
NESTED = settings(max_examples=150, deadline=None)
ANTHROPIC_BLOCK = ANTHROPIC_OK["content"][0]
OPENAI_CHOICE = OPENAI_OK["choices"][0]


def _fields(*names: str) -> st.SearchStrategy[dict[str, Any]]:
    """Some of ``names`` set to arbitrary JSON values; the others keep the fixture's values."""
    keys = sorted(set(names))
    return st.dictionaries(st.sampled_from(keys), json_values, max_size=len(keys))


@NESTED
@given(
    blocks=st.lists(_fields("type", "text", "citations"), min_size=1, max_size=3),
    usage=_fields(*ANTHROPIC_OK["usage"]),
)
def test_anthropic_parser_only_raises_provider_errors_for_nested_fields(
    blocks: list[dict[str, Any]], usage: dict[str, Any]
) -> None:
    data = {
        **ANTHROPIC_OK,
        "content": [{**ANTHROPIC_BLOCK, **block} for block in blocks],
        "usage": {**ANTHROPIC_OK["usage"], **usage},
    }
    assert isinstance(_run(parse_message, data), CanonicalResponse | ProviderError)


@NESTED
@given(
    choice=_fields(*OPENAI_CHOICE),
    message=_fields(
        *OPENAI_CHOICE["message"], "audio", "function_call", "tool_calls", "unknown_field"
    ),
    usage=_fields(*OPENAI_OK["usage"]),
)
def test_openai_parser_only_raises_provider_errors_for_nested_fields(
    choice: dict[str, Any], message: dict[str, Any], usage: dict[str, Any]
) -> None:
    # A "message" drawn for the choice replaces the whole message (it may be no object at all).
    merged = {**OPENAI_CHOICE, "message": {**OPENAI_CHOICE["message"], **message}, **choice}
    data = {**OPENAI_OK, "choices": [merged], "usage": {**OPENAI_OK["usage"], **usage}}
    assert isinstance(_run(parse_chat_completion, data), CanonicalResponse | ProviderError)


@pytest.mark.parametrize("block_type", [[], {}, None, 5], ids=["list", "object", "null", "number"])
@pytest.mark.parametrize("after_text", [False, True], ids=["only-block", "after-text-block"])
def test_anthropic_block_type_that_is_not_a_string_is_unsupported(
    block_type: object, *, after_text: bool
) -> None:
    """Blocked like every block type the adapter does not know, also a list or an object (found
    by fuzzing: such a type once escaped the parser as ``TypeError``)."""
    content = [ANTHROPIC_BLOCK] if after_text else []
    result = _run(parse_message, {**ANTHROPIC_OK, "content": [*content, {"type": block_type}]})
    assert isinstance(result, ProviderError)
    assert result.reason is ProviderReason.RESPONSE_UNSUPPORTED
    assert result.usage == TokenUsage(input_tokens=61, output_tokens=27)
    assert result.__context__ is None


@pytest.mark.parametrize(
    "stop_reason", ["end_turn", "stop_sequence", "max_tokens", "model_context_window_exceeded"]
)
@pytest.mark.parametrize(
    "content",
    [
        [],
        [{"type": "thinking", "thinking": "", "signature": "sig-synthetic"}],
        [{"type": "redacted_thinking", "data": "c3ludGhldGlj"}, {"type": "text", "text": ""}],
    ],
    ids=["no-block", "thinking-only", "empty-text"],
)
def test_anthropic_answer_without_text_is_schema_error(
    stop_reason: str, content: list[dict[str, str]]
) -> None:
    """No text is never an answer, also not when the limit cut it off (same rule as OpenAI)."""
    result = _run(parse_message, {**ANTHROPIC_OK, "content": content, "stop_reason": stop_reason})
    assert isinstance(result, ProviderError)
    assert result.reason is ProviderReason.RESPONSE_SCHEMA


@pytest.mark.parametrize("finish_reason", ["stop", "length"])
@pytest.mark.parametrize("content", ["", None], ids=["empty", "null"])
def test_openai_answer_without_text_is_schema_error(
    finish_reason: str, content: str | None
) -> None:
    choice = {**OPENAI_OK["choices"][0], "finish_reason": finish_reason}
    choice["message"] = {**choice["message"], "content": content}
    result = _run(parse_chat_completion, {**OPENAI_OK, "choices": [choice]})
    assert isinstance(result, ProviderError)
    assert result.reason is ProviderReason.RESPONSE_SCHEMA


# --- Request building --------------------------------------------------------------------------


def _openai(client: httpx.Client, secrets: InMemoryProviderSecrets) -> OpenAIAdapter:
    return OpenAIAdapter(client=client, secrets=secrets)


def _anthropic(client: httpx.Client, secrets: InMemoryProviderSecrets) -> AnthropicAdapter:
    return AnthropicAdapter(client=client, secrets=secrets)


def test_adapters_satisfy_the_port(secrets: InMemoryProviderSecrets) -> None:
    with httpx.Client() as client:
        for adapter in (_openai(client, secrets), _anthropic(client, secrets)):
            assert isinstance(adapter, ProviderPort)
            assert synthetic_key(adapter.provider_id) not in repr(adapter)


def test_openai_request_is_rebuilt_from_allowlist(
    mock_client: MockFactory, recorder: Recorder, secrets: InMemoryProviderSecrets
) -> None:
    client = mock_client(lambda request: httpx.Response(200, json=OPENAI_OK))
    request = make_request(
        ("user", "Frage zu [PERSON_1]"), ("assistant", "Antwort"), ("user", "Danke")
    )
    response = _openai(client, secrets).complete(request, timeout_s=5.0)
    assert response.finish_reason == "stop"
    sent = recorder.requests[0]
    assert str(sent.url) == OPENAI_CHAT_COMPLETIONS_URL
    body = json.loads(sent.content)
    assert set(body) == OPENAI_PAYLOAD_FIELDS
    assert body["model"] == "test-model-a"
    assert body["max_completion_tokens"] == 64
    assert body["store"] is False and body["stream"] is False
    assert "n" not in body and "max_tokens" not in body
    assert body["messages"] == [
        {"role": "user", "content": "Frage zu [PERSON_1]"},
        {"role": "assistant", "content": "Antwort"},
        {"role": "user", "content": "Danke"},
    ]
    assert "req_test0001" not in sent.content.decode()
    assert sent.headers["authorization"] == f"Bearer {synthetic_key('openai')}"
    assert "x-api-key" not in sent.headers


def test_anthropic_request_is_rebuilt_from_allowlist(
    mock_client: MockFactory, recorder: Recorder, secrets: InMemoryProviderSecrets
) -> None:
    client = mock_client(lambda request: httpx.Response(200, json=ANTHROPIC_OK))
    request = make_request(("user", "Frage"), ("user", "Nachtrag zu [EMAIL_1]"), max_tokens=100)
    _anthropic(client, secrets).complete(request, timeout_s=5.0)
    sent = recorder.requests[0]
    assert str(sent.url) == ANTHROPIC_MESSAGES_URL
    body = json.loads(sent.content)
    assert set(body) == ANTHROPIC_PAYLOAD_FIELDS
    assert body == {
        "model": "test-model-a",
        "max_tokens": 100,
        "messages": [
            {"role": "user", "content": "Frage"},
            {"role": "user", "content": "Nachtrag zu [EMAIL_1]"},
        ],
        "stream": False,
    }
    assert sent.headers["x-api-key"] == synthetic_key("anthropic")
    assert sent.headers["anthropic-version"] == ANTHROPIC_API_VERSION
    assert "authorization" not in sent.headers


@pytest.mark.parametrize("factory", [_openai, _anthropic])
def test_build_request_is_deterministic(factory: Any, secrets: InMemoryProviderSecrets) -> None:
    with httpx.Client() as client:
        adapter = factory(client, secrets)
        first = adapter.build_request(make_request(), "key-for-build-test")
        second = adapter.build_request(make_request(), "key-for-build-test")
    assert first.body == second.body and dict(first.headers) == dict(second.headers)
    assert "key-for-build-test" not in repr(first)


@pytest.mark.parametrize("factory", [_openai, _anthropic])
@pytest.mark.parametrize(
    ("request_", "reason"),
    [
        (make_request(model="bad model id"), ProviderReason.CONFIG_INVALID),
        (make_request(model=""), ProviderReason.CONFIG_INVALID),
        (make_request(max_tokens=0), ProviderReason.CAPABILITY_UNSUPPORTED),
        (make_request(max_tokens=2049), ProviderReason.CAPABILITY_UNSUPPORTED),
        (
            CanonicalRequest(request_id="req_x", provider_model="m", messages=(), max_tokens=5),
            ProviderReason.CAPABILITY_UNSUPPORTED,
        ),
        (
            CanonicalRequest(
                request_id="req_x",
                provider_model="m",
                messages=(CanonicalMessage(role="system", content="x"),),  # type: ignore[arg-type]
                max_tokens=5,
            ),
            ProviderReason.CAPABILITY_UNSUPPORTED,
        ),
        (make_request(("user", "Text \ud800")), ProviderReason.CAPABILITY_UNSUPPORTED),
    ],
)
def test_invalid_requests_are_never_sent(
    *,
    factory: Any,
    request_: CanonicalRequest,
    reason: ProviderReason,
    mock_client: MockFactory,
    recorder: Recorder,
    secrets: InMemoryProviderSecrets,
) -> None:
    adapter = factory(mock_client(lambda request: httpx.Response(200, json={})), secrets)
    with pytest.raises(ProviderError) as info:
        adapter.complete(request_, timeout_s=5.0)
    assert info.value.reason is reason
    assert info.value.dispatched is False
    assert recorder.count == 0


@pytest.mark.parametrize(
    "messages",
    [
        (("assistant", "Vorher"), ("user", "Frage")),
        (("user", "Frage"), ("assistant", "Vorbefüllung")),
    ],
)
def test_anthropic_requires_user_first_and_last(
    messages: tuple[tuple[str, str], ...],
    mock_client: MockFactory,
    recorder: Recorder,
    secrets: InMemoryProviderSecrets,
) -> None:
    adapter = _anthropic(
        mock_client(lambda request: httpx.Response(200, json=ANTHROPIC_OK)), secrets
    )
    with pytest.raises(ProviderError) as info:
        adapter.complete(make_request(*messages), timeout_s=5.0)  # type: ignore[arg-type]
    assert info.value.reason is ProviderReason.CAPABILITY_UNSUPPORTED
    assert recorder.count == 0


def test_openai_accepts_assistant_turns_anywhere(
    mock_client: MockFactory, secrets: InMemoryProviderSecrets
) -> None:
    adapter = _openai(mock_client(lambda request: httpx.Response(200, json=OPENAI_OK)), secrets)
    request = make_request(("assistant", "Hallo"), ("user", "Frage"))
    assert adapter.complete(request, timeout_s=5.0).finish_reason == "stop"


@pytest.mark.parametrize("factory", [_openai, _anthropic])
@pytest.mark.parametrize("key", [None, "", "short", "key with spaces 0000", "key\nnewline0000"])
def test_missing_or_malformed_key_sends_nothing(
    factory: Any, key: str | None, mock_client: MockFactory, recorder: Recorder
) -> None:
    store = InMemoryProviderSecrets()
    if key is not None:
        store.set("openai", key)
        store.set("anthropic", key)
    adapter = factory(mock_client(lambda request: httpx.Response(200, json={})), store)
    with pytest.raises(ProviderError) as info:
        adapter.complete(make_request(), timeout_s=5.0)
    assert info.value.reason is ProviderReason.CREDENTIAL_UNAVAILABLE
    assert info.value.dispatched is False
    assert recorder.count == 0


def test_key_is_read_at_call_time(mock_client: MockFactory, recorder: Recorder) -> None:
    store = InMemoryProviderSecrets()
    adapter = _openai(mock_client(lambda request: httpx.Response(200, json=OPENAI_OK)), store)
    with pytest.raises(ProviderError):
        adapter.complete(make_request(), timeout_s=5.0)
    store.set("openai", synthetic_key("rotated"))
    adapter.complete(make_request(), timeout_s=5.0)
    assert recorder.requests[-1].headers["authorization"].endswith(synthetic_key("rotated"))


def test_secret_store_failure_is_credential_unavailable(mock_client: MockFactory) -> None:
    class BrokenSecrets(InMemoryProviderSecrets):
        def get(self, provider_id: str) -> str | None:
            raise RuntimeError("synthetic store failure")

    adapter = _openai(mock_client(lambda request: httpx.Response(200, json={})), BrokenSecrets())
    with pytest.raises(ProviderError) as info:
        adapter.complete(make_request(), timeout_s=5.0)
    assert info.value.reason is ProviderReason.CREDENTIAL_UNAVAILABLE
    assert info.value.__context__ is None


@pytest.mark.parametrize("factory", [_openai, _anthropic])
def test_invalid_json_answer(
    factory: Any, mock_client: MockFactory, secrets: InMemoryProviderSecrets
) -> None:
    client = mock_client(
        lambda request: httpx.Response(
            200, headers={"content-type": "application/json"}, content=b'{"choices": ['
        )
    )
    with pytest.raises(ProviderError) as info:
        factory(client, secrets).complete(make_request(), timeout_s=5.0)
    assert info.value.reason is ProviderReason.RESPONSE_NOT_JSON
    assert info.value.dispatched is True


# --- Usage of refused answers (the provider bills them) ---------------------------------------


def _openai_choice(**changes: object) -> dict[str, Any]:
    choice: dict[str, Any] = {**OPENAI_OK["choices"][0], **changes}
    return {**OPENAI_OK, "choices": [choice]}


def _openai_empty() -> dict[str, Any]:
    choice = {**OPENAI_OK["choices"][0], "finish_reason": "length"}
    choice["message"] = {**choice["message"], "content": ""}
    return {**OPENAI_OK, "choices": [choice]}


@pytest.mark.parametrize(
    "data",
    [
        pytest.param(_openai_empty(), id="empty-at-limit"),
        pytest.param(_openai_choice(finish_reason="content_filter"), id="content-filter"),
        pytest.param(_openai_choice(finish_reason="tool_calls"), id="tool-calls"),
        pytest.param({**OPENAI_OK, "choices": []}, id="no-choice"),
    ],
)
def test_openai_refused_answer_keeps_the_reported_tokens(data: dict[str, Any]) -> None:
    result = _run(parse_chat_completion, data)
    assert isinstance(result, ProviderError)
    assert result.usage == TokenUsage(input_tokens=41, output_tokens=24)
    assert result.__context__ is None


@pytest.mark.parametrize(
    "data",
    [
        pytest.param({**_openai_empty(), "usage": None}, id="no-usage"),
        pytest.param(
            {**_openai_empty(), "usage": {"prompt_tokens": "41", "completion_tokens": 24}},
            id="implausible-usage",
        ),
        pytest.param(
            {**_openai_empty(), "usage": {"prompt_tokens": 0, "completion_tokens": 0}},
            id="zero-usage",
        ),
        pytest.param({**_openai_empty(), "object": "error"}, id="not-a-chat-completion"),
    ],
)
def test_openai_refused_answer_without_counts_carries_none(data: dict[str, Any]) -> None:
    result = _run(parse_chat_completion, data)
    assert isinstance(result, ProviderError)
    assert result.usage is None


def _anthropic_body(**changes: object) -> dict[str, Any]:
    return {**ANTHROPIC_OK, **changes}


@pytest.mark.parametrize(
    "data",
    [
        pytest.param(_anthropic_body(content=[], stop_reason="max_tokens"), id="empty-at-limit"),
        pytest.param(_anthropic_body(stop_reason="refusal"), id="refusal"),
        pytest.param(
            _anthropic_body(content=[{"type": "tool_use", "id": "t1", "name": "x", "input": {}}]),
            id="tool-use",
        ),
    ],
)
def test_anthropic_refused_answer_keeps_the_reported_tokens(data: dict[str, Any]) -> None:
    result = _run(parse_message, data)
    assert isinstance(result, ProviderError)
    assert result.usage == TokenUsage(input_tokens=61, output_tokens=27)
    assert result.__context__ is None


def test_anthropic_refused_answer_sums_the_input_counters() -> None:
    usage = {
        "input_tokens": 5,
        "output_tokens": 2048,
        "cache_creation_input_tokens": 7,
        "cache_read_input_tokens": None,
    }
    result = _run(parse_message, _anthropic_body(content=[], usage=usage))
    assert isinstance(result, ProviderError)
    assert result.usage == TokenUsage(input_tokens=12, output_tokens=2048)


@pytest.mark.parametrize(
    "data",
    [
        pytest.param(_anthropic_body(content=[], usage=None), id="no-usage"),
        pytest.param(
            _anthropic_body(content=[], usage={"input_tokens": -1, "output_tokens": 3}),
            id="implausible-usage",
        ),
        pytest.param(_anthropic_body(content=[], type="error"), id="not-a-message"),
    ],
)
def test_anthropic_refused_answer_without_counts_carries_none(data: dict[str, Any]) -> None:
    result = _run(parse_message, data)
    assert isinstance(result, ProviderError)
    assert result.usage is None


@pytest.mark.parametrize(
    ("factory", "body", "usage"),
    [
        (_openai, _openai_empty(), TokenUsage(41, 24)),
        (_anthropic, _anthropic_body(content=[]), TokenUsage(61, 27)),
    ],
    ids=["openai", "anthropic"],
)
def test_complete_raises_the_refusal_with_its_tokens(
    factory: Any,
    body: dict[str, Any],
    usage: TokenUsage,
    mock_client: MockFactory,
    secrets: InMemoryProviderSecrets,
) -> None:
    client = mock_client(lambda request: httpx.Response(200, json=body))
    with pytest.raises(ProviderError) as info:
        factory(client, secrets).complete(make_request(), timeout_s=5.0)
    assert info.value.reason is ProviderReason.RESPONSE_SCHEMA
    assert info.value.usage == usage
    assert info.value.__context__ is None


@pytest.mark.parametrize("factory", [_openai, _anthropic])
def test_error_answer_body_is_never_read_for_tokens(
    factory: Any, mock_client: MockFactory, secrets: InMemoryProviderSecrets
) -> None:
    body = {"usage": {"prompt_tokens": 41, "completion_tokens": 24}}
    client = mock_client(lambda request: httpx.Response(500, json=body))
    with pytest.raises(ProviderError) as info:
        factory(client, secrets).complete(make_request(), timeout_s=5.0)
    assert info.value.reason is ProviderReason.UPSTREAM_UNAVAILABLE
    assert info.value.usage is None


def test_provider_error_usage_rules() -> None:
    error = ProviderError(ProviderReason.RESPONSE_SCHEMA, upstream_status=200)
    assert error.usage is None
    assert error.with_usage(TokenUsage()) is error
    counted = error.with_usage(TokenUsage(input_tokens=3, output_tokens=0))
    assert (counted.reason, counted.upstream_status) == (ProviderReason.RESPONSE_SCHEMA, 200)
    assert counted.usage == TokenUsage(input_tokens=3, output_tokens=0)
    assert str(counted) == "response_schema"
    with pytest.raises(ValueError):
        ProviderError(ProviderReason.RESPONSE_SCHEMA, usage=(1, 2))  # type: ignore[arg-type]
