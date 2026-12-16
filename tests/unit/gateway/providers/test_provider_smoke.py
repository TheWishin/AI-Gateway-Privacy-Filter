"""scripts/provider_smoke.py (D1-07): argument handling and output. Never a real call."""

from __future__ import annotations

import importlib.util
import io
import json
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import Any

import httpx
import pytest

from tests.unit.gateway.providers.support import synthetic_key

SCRIPT = Path(__file__).resolve().parents[4] / "scripts" / "provider_smoke.py"
FIXTURES = Path(__file__).resolve().parents[3] / "fixtures" / "providers"
MODEL = "env-model-smoke"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("provider_smoke", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


smoke = _load()


def _env(provider: str, **extra: str) -> dict[str, str]:
    prefix = f"GATEWAY_{provider.upper()}"
    return {f"{prefix}_API_KEY": synthetic_key(provider), f"{prefix}_MODEL": MODEL, **extra}


def _fixture(provider: str, name: str) -> dict[str, Any]:
    data: dict[str, Any] = json.loads((FIXTURES / provider / f"{name}.json").read_text("utf-8"))
    return data["response"]


def _client(
    handler: Callable[[httpx.Request], httpx.Response], seen: list[httpx.Request]
) -> httpx.Client:
    def wrapped(request: httpx.Request) -> httpx.Response:
        request.read()
        seen.append(request)
        return handler(request)

    return httpx.Client(transport=httpx.MockTransport(wrapped))


def _run(argv: list[str], env: dict[str, str], client: httpx.Client) -> tuple[int, str]:
    out = io.StringIO()
    code = smoke.main(argv, environ=env, client=client, stdout=out)
    return code, out.getvalue()


def _answer_ok(provider: str, text: str) -> dict[str, Any]:
    body = _fixture(provider, "ok")
    if provider == "openai":
        body["choices"][0]["message"]["content"] = text
    else:
        body["content"] = [{"type": "text", "text": text}]
    return body


@pytest.mark.parametrize("provider", ["openai", "anthropic"])
def test_success_output(provider: str) -> None:
    seen: list[httpx.Request] = []
    client = _client(lambda r: httpx.Response(200, json=_answer_ok(provider, "OK")), seen)
    code, output = _run(["--provider", provider, "--confirm-real-call"], _env(provider), client)
    assert code == 0
    lines = output.splitlines()
    assert lines[0] == f"Anbieter: {provider}"
    assert lines[1] == "Ergebnis: erfolgreich"
    assert lines[2] == "Abschlussgrund: stop"
    assert lines[3].startswith("Token-Nutzung: Eingabe ")
    assert lines[4] == "Antwortlänge: 2 Zeichen"
    assert lines[5] == "Antwort gleich OK: ja"
    assert len(lines) == 6
    assert synthetic_key(provider) not in output and MODEL not in output
    assert len(seen) == 1
    body = json.loads(seen[0].content)
    assert body["model"] == MODEL
    assert body["messages"] == [{"role": "user", "content": smoke.SMOKE_PROMPT}]
    limit_field = "max_completion_tokens" if provider == "openai" else "max_tokens"
    assert body[limit_field] == smoke.SMOKE_MAX_TOKENS == 2048


def test_answer_other_than_ok() -> None:
    seen: list[httpx.Request] = []
    client = _client(lambda r: httpx.Response(200, json=_answer_ok("openai", "Gerne!")), seen)
    code, output = _run(["--provider", "openai", "--confirm-real-call"], _env("openai"), client)
    assert code == 0
    assert "Antwort gleich OK: nein" in output
    assert "Gerne" not in output  # the answer itself is never printed


def test_refuses_without_confirmation() -> None:
    seen: list[httpx.Request] = []
    client = _client(lambda r: httpx.Response(200, json={}), seen)
    code, output = _run(["--provider", "openai"], _env("openai"), client)
    assert code == 2
    assert "--confirm-real-call" in output
    assert seen == []


@pytest.mark.parametrize(
    ("env", "variable"),
    [
        ({"GATEWAY_OPENAI_MODEL": MODEL}, "GATEWAY_OPENAI_API_KEY"),
        ({"GATEWAY_OPENAI_API_KEY": synthetic_key("openai")}, "GATEWAY_OPENAI_MODEL"),
        (
            {"GATEWAY_OPENAI_API_KEY": synthetic_key("openai"), "GATEWAY_OPENAI_MODEL": "bad id"},
            "GATEWAY_OPENAI_MODEL",
        ),
    ],
)
def test_missing_environment(env: dict[str, str], variable: str) -> None:
    seen: list[httpx.Request] = []
    client = _client(lambda r: httpx.Response(200, json={}), seen)
    code, output = _run(["--provider", "openai", "--confirm-real-call"], env, client)
    assert code == 2
    assert variable in output
    assert synthetic_key("openai") not in output
    assert seen == []


def test_invalid_timeout_setting() -> None:
    seen: list[httpx.Request] = []
    client = _client(lambda r: httpx.Response(200, json={}), seen)
    env = _env("openai", GATEWAY_PROVIDER_TIMEOUT_S="0")
    code, output = _run(["--provider", "openai", "--confirm-real-call"], env, client)
    assert code == 2 and "GATEWAY_PROVIDER_TIMEOUT_S" in output and seen == []


@pytest.mark.parametrize(
    "argv",
    [
        ["--provider", "gemini", "--confirm-real-call"],
        ["--confirm-real-call"],
        ["--provider", "openai", "--api-key", "x", "--confirm-real-call"],
    ],
)
def test_bad_arguments_exit_with_usage_error(argv: list[str]) -> None:
    seen: list[httpx.Request] = []
    client = _client(lambda r: httpx.Response(200, json={}), seen)
    with pytest.raises(SystemExit) as info:
        _run(argv, _env("openai"), client)
    assert info.value.code == 2
    assert seen == []


@pytest.mark.parametrize(
    ("status", "reason"),
    [(401, "upstream_auth_failed"), (429, "upstream_rate_limited"), (500, "upstream_unavailable")],
)
def test_provider_failure_prints_reason_code(status: int, reason: str) -> None:
    seen: list[httpx.Request] = []
    client = _client(
        lambda r: httpx.Response(status, json={"error": {"message": "CANARY-SMOKE-0001"}}), seen
    )
    code, output = _run(
        ["--provider", "anthropic", "--confirm-real-call"], _env("anthropic"), client
    )
    assert code == 1
    assert output.splitlines() == [
        "Anbieter: anthropic",
        "Ergebnis: fehlgeschlagen",
        f"Grundcode: {reason}",
        f"HTTP-Status des Anbieters: {status}",
    ]
    assert "CANARY-SMOKE-0001" not in output
    assert len(seen) == 1  # no retry


def test_thinking_only_answer_fails_with_schema_code() -> None:
    """The thinking phase used up the limit: no text, so no success with an empty answer."""
    seen: list[httpx.Request] = []
    answer = _fixture("anthropic", "thinking_only_max_tokens")
    client = _client(lambda r: httpx.Response(200, json=answer), seen)
    code, output = _run(
        ["--provider", "anthropic", "--confirm-real-call"], _env("anthropic"), client
    )
    assert code == 1
    assert output.splitlines() == [
        "Anbieter: anthropic",
        "Ergebnis: fehlgeschlagen",
        "Grundcode: response_schema",
    ]


def test_unexpected_error_prints_only_a_code() -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        raise RuntimeError("CANARY-SMOKE-0002")

    code, output = _run(
        ["--provider", "openai", "--confirm-real-call"], _env("openai"), _client(handler, seen)
    )
    assert code == 1
    assert "Grundcode: unclassified" in output
    assert "CANARY-SMOKE-0002" not in output


def test_module_docstring_is_german_usage() -> None:
    doc = smoke.__doc__ or ""
    assert "Verwendung" in doc
    assert "--confirm-real-call" in doc
    assert "\u00df" not in SCRIPT.read_text("utf-8")  # Swiss spelling
