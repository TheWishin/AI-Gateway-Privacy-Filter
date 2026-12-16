"""Fake provider application (ticket D1-07). Frozen signature (D1-02).

Imitates the wire formats of the OpenAI Chat Completions API, the Anthropic Messages API and
the Gemini ``generateContent`` API. The scenario is chosen by the request's model value (for
Gemini: the model path segment); unknown values behave like ``fake-ok``. All bodies are
synthetic and nothing is written to disk. Received requests are kept in memory only
(``app.state.received``) so tests can assert which fields and headers left the gateway.

Scenarios: ``fake-ok``, ``fake-length``, ``fake-thinking`` (Anthropic), ``fake-timeout``
(answers after ``app.state.timeout_delay_s`` seconds), ``fake-400``, ``fake-401``,
``fake-429``, ``fake-500``, ``fake-503``, ``fake-redirect``, ``fake-invalid-json``,
``fake-html``, ``fake-gzip``, ``fake-tool-call``, ``fake-multi-choice``, ``fake-refusal``,
``fake-content-filter``, ``fake-too-large``, ``fake-empty``, ``fake-schema``.
"""

from __future__ import annotations

import asyncio
import json
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Final, Literal

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response

#: Marker in error bodies, headers and redirect targets. It must never reach a gateway sink.
CANARY: Final = "FAKE-PROVIDER-CANARY-7F3A"
DEFAULT_TIMEOUT_DELAY_S: Final = 0.5
#: Larger than the gateway's response cap of 1 MiB.
TOO_LARGE_CHARS: Final = 1_200_000
#: Only the most recent requests are kept (bounded memory for a long-running process).
MAX_RECORDED: Final = 1000

Api = Literal["openai", "anthropic", "gemini", "other"]

_PLACEHOLDER: Final = re.compile(r"\[(?:[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)*_[0-9]{1,4}|REDACTED)\]")
_ERROR_STATUS: Final = {
    "fake-400": 400,
    "fake-401": 401,
    "fake-429": 429,
    "fake-500": 500,
    "fake-503": 503,
}


@dataclass(frozen=True, slots=True)
class ReceivedRequest:
    """What arrived at the fake provider (in memory only)."""

    api: Api
    path: str
    headers: dict[str, str] = field(repr=False)
    body: Any = field(repr=False)


def _parse(raw: bytes) -> Any:
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return None


def _echo(text: str) -> str:
    tokens = list(dict.fromkeys(_PLACEHOLDER.findall(text)))
    listed = ", ".join(tokens) if tokens else "keine"
    return f"Synthetische Antwort der Fake-API. Empfangene Platzhalter: {listed}."


def _last_user_text(messages: Any) -> str:
    if not isinstance(messages, list):
        return ""
    for message in reversed(messages):
        if isinstance(message, dict) and message.get("role") == "user":
            content = message.get("content")
            return content if isinstance(content, str) else ""
    return ""


def _error(status: int) -> Response:
    body = {"error": {"type": "fake_error", "message": f"Synthetischer Fehler {CANARY}"}}
    headers = {"x-fake-canary": CANARY}
    if status == 429:
        headers["retry-after"] = "7"
    return JSONResponse(body, status_code=status, headers=headers)


def _redirect() -> Response:
    return Response(
        status_code=307,
        headers={"location": f"https://redirect.invalid/{CANARY}", "x-fake-canary": CANARY},
    )


def _invalid_json() -> Response:
    return Response(b'{"object": "chat.completion", "choices": [', media_type="application/json")


def _html() -> Response:
    return Response(f"<html>{CANARY}</html>", media_type="text/html")


def _gzip() -> Response:
    headers = {"content-encoding": "gzip"}
    return Response(b"\x1f\x8b\x08\x00", media_type="application/json", headers=headers)


_STATIC: Final[dict[str, Callable[[], Response]]] = {
    "fake-redirect": _redirect,
    "fake-invalid-json": _invalid_json,
    "fake-html": _html,
    "fake-gzip": _gzip,
}


async def _common(app: FastAPI, scenario: object) -> Response | None:
    """Scenarios that look the same for every wire format."""
    if scenario == "fake-timeout":
        await asyncio.sleep(float(app.state.timeout_delay_s))
        return None
    if not isinstance(scenario, str):
        return None
    if scenario in _ERROR_STATUS:
        return _error(_ERROR_STATUS[scenario])
    factory = _STATIC.get(scenario)
    return factory() if factory is not None else None


def _openai_body(scenario: object, text: str) -> dict[str, Any]:
    message: dict[str, Any] = {"role": "assistant", "content": text, "refusal": None}
    choice: dict[str, Any] = {"index": 0, "message": message, "finish_reason": "stop"}
    body: dict[str, Any] = {
        "id": "chatcmpl-fake-0001",
        "object": "chat.completion",
        "created": 1797249600,
        "model": "fake-model",
        "choices": [choice],
        "usage": {"prompt_tokens": 21, "completion_tokens": 9, "total_tokens": 30},
    }
    if scenario == "fake-length":
        choice["finish_reason"] = "length"
    elif scenario == "fake-tool-call":
        message["content"] = None
        message["tool_calls"] = [
            {"id": "call_fake", "type": "function", "function": {"name": "f", "arguments": "{}"}}
        ]
        choice["finish_reason"] = "tool_calls"
    elif scenario == "fake-multi-choice":
        body["choices"] = [choice, {**choice, "index": 1}]
    elif scenario == "fake-refusal":
        message["content"] = None
        message["refusal"] = "Synthetische Ablehnung."
    elif scenario == "fake-content-filter":
        choice["finish_reason"] = "content_filter"
    elif scenario == "fake-too-large":
        message["content"] = "A" * TOO_LARGE_CHARS
    elif scenario == "fake-empty":
        message["content"] = ""
    elif scenario == "fake-schema":
        del body["choices"]
    return body


def _anthropic_body(scenario: object, text: str) -> dict[str, Any]:
    content: list[dict[str, Any]] = [{"type": "text", "text": text}]
    body: dict[str, Any] = {
        "id": "msg_fake_0001",
        "type": "message",
        "role": "assistant",
        "model": "fake-model",
        "content": content,
        "stop_reason": "end_turn",
        "stop_sequence": None,
        "usage": {"input_tokens": 21, "output_tokens": 9},
    }
    if scenario == "fake-length":
        body["stop_reason"] = "max_tokens"
    elif scenario == "fake-thinking":
        content.insert(0, {"type": "thinking", "thinking": "", "signature": "sig-fake"})
    elif scenario == "fake-tool-call":
        content.append({"type": "tool_use", "id": "toolu_fake", "name": "f", "input": {}})
        body["stop_reason"] = "tool_use"
    elif scenario == "fake-multi-choice":
        content.append({"type": "image", "source": {"type": "base64", "data": ""}})
    elif scenario in ("fake-refusal", "fake-content-filter"):
        body["stop_reason"] = "refusal"
    elif scenario == "fake-too-large":
        content[0]["text"] = "A" * TOO_LARGE_CHARS
    elif scenario == "fake-empty":
        content.clear()
    elif scenario == "fake-schema":
        body["content"] = "kein Array"
    return body


def _gemini_body(scenario: object, text: str) -> dict[str, Any]:
    finish = "MAX_TOKENS" if scenario == "fake-length" else "STOP"
    return {
        "candidates": [
            {"content": {"role": "model", "parts": [{"text": text}]}, "finishReason": finish}
        ],
        "usageMetadata": {"promptTokenCount": 21, "candidatesTokenCount": 9},
    }


def create_app() -> FastAPI:
    """App serving ``/v1/chat/completions`` (OpenAI), ``/v1/messages`` (Anthropic) and
    ``/v1beta/models/{model}:generateContent`` (Gemini) with scriptable behaviour."""
    app = FastAPI(title="Fake Provider", docs_url=None, redoc_url=None, openapi_url=None)
    received: list[ReceivedRequest] = []
    app.state.received = received
    app.state.timeout_delay_s = DEFAULT_TIMEOUT_DELAY_S

    async def record(request: Request, api: Api) -> Any:
        body = _parse(await request.body())
        headers = {key.lower(): value for key, value in request.headers.items()}
        if len(received) >= MAX_RECORDED:
            del received[0]
        received.append(ReceivedRequest(api=api, path=request.url.path, headers=headers, body=body))
        return body

    @app.post("/v1/chat/completions")
    async def openai_chat(request: Request) -> Response:
        body = await record(request, "openai")
        if not isinstance(body, dict):
            return _error(400)
        auth = request.headers.get("authorization", "")
        if not auth.startswith("Bearer ") or len(auth) <= len("Bearer "):
            return _error(401)
        scenario = body.get("model")
        early = await _common(app, scenario)
        if early is not None:
            return early
        text = _echo(_last_user_text(body.get("messages")))
        return JSONResponse(_openai_body(scenario, text))

    @app.post("/v1/messages")
    async def anthropic_messages(request: Request) -> Response:
        body = await record(request, "anthropic")
        if not isinstance(body, dict) or not request.headers.get("anthropic-version"):
            return _error(400)
        if not request.headers.get("x-api-key"):
            return _error(401)
        scenario = body.get("model")
        early = await _common(app, scenario)
        if early is not None:
            return early
        text = _echo(_last_user_text(body.get("messages")))
        return JSONResponse(_anthropic_body(scenario, text))

    @app.post("/v1beta/models/{model}:generateContent")
    async def gemini_generate(model: str, request: Request) -> Response:
        body = await record(request, "gemini")
        if not isinstance(body, dict):
            return _error(400)
        if not request.headers.get("x-goog-api-key"):
            return _error(401)
        early = await _common(app, model)
        if early is not None:
            return early
        contents = body.get("contents")
        text = ""
        if isinstance(contents, list) and contents and isinstance(contents[-1], dict):
            parts = contents[-1].get("parts")
            if isinstance(parts, list) and parts and isinstance(parts[0], dict):
                value = parts[0].get("text")
                text = value if isinstance(value, str) else ""
        return JSONResponse(_gemini_body(model, _echo(text)))

    @app.api_route("/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
    async def anything_else(path: str, request: Request) -> Response:
        # Records followed redirects or wrong paths, so tests can prove they never happen.
        await record(request, "other")
        return _error(404)

    return app
