"""Scripted Ollama runtime for the D1-06 adapter tests (httpx.MockTransport, no network)."""

from __future__ import annotations

import json
import threading
from dataclasses import dataclass, field

import httpx
import pytest

BASE_URL = "http://127.0.0.1:11434"
MODEL = "classifier-test:1"
DIGEST = "ab" * 32


def model_output(
    entities: list[tuple[str, str]] | None = None,
    *,
    flags: list[str] | None = None,
    status: str = "complete",
) -> str:
    return json.dumps(
        {
            "schema_version": 1,
            "status": status,
            "risk_flags": flags or [],
            "entities": [{"type": kind, "quote": quote} for kind, quote in entities or []],
        }
    )


def chat_envelope(content: str, **overrides: object) -> dict[str, object]:
    envelope: dict[str, object] = {
        "model": MODEL,
        "message": {"role": "assistant", "content": content},
        "done": True,
        "done_reason": "stop",
        "prompt_eval_count": 120,
        "eval_count": 24,
    }
    envelope.update(overrides)
    return envelope


def tags_body(name: str = MODEL, digest: str = DIGEST) -> dict[str, object]:
    return {"models": [{"name": name, "model": name, "digest": digest, "size": 1}]}


@dataclass
class FakeOllama:
    """Answers ``GET /api/tags`` and ``POST /api/chat`` from scripted values."""

    chat_body: object = field(default_factory=lambda: chat_envelope(model_output()))
    chat_status: int = 200
    chat_headers: dict[str, str] = field(default_factory=dict)
    tags: object = field(default_factory=tags_body)
    tags_status: int = 200
    fail: type[httpx.TransportError] | None = None
    requests: list[httpx.Request] = field(default_factory=list)

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if self.fail is not None:
            raise self.fail("simulated", request=request)
        if request.method == "GET" and request.url.path == "/api/tags":
            return httpx.Response(self.tags_status, json=self.tags)
        if request.method == "POST" and request.url.path == "/api/chat":
            if isinstance(self.chat_body, str):
                return httpx.Response(
                    self.chat_status, text=self.chat_body, headers=self.chat_headers
                )
            return httpx.Response(self.chat_status, json=self.chat_body, headers=self.chat_headers)
        return httpx.Response(404)

    def client(self) -> httpx.Client:
        return httpx.Client(transport=httpx.MockTransport(self.handler))

    def chat_payload(self) -> dict[str, object]:
        (chat,) = [r for r in self.requests if r.url.path == "/api/chat"]
        payload: dict[str, object] = json.loads(chat.content)
        return payload


class BlockingRuntime(FakeOllama):
    """``POST /api/chat`` waits until ``release`` is set (a runtime busy with one call)."""

    def __init__(self) -> None:
        super().__init__()
        self.release = threading.Event()
        self.chat_started = threading.Event()
        self.chat_entries = 0

    def handler(self, request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/chat":
            self.chat_entries += 1
            self.chat_started.set()
            assert self.release.wait(10.0)
        return super().handler(request)

    def chat_calls(self) -> int:
        """Chat calls that reached the runtime, finished or not."""
        return self.chat_entries


@pytest.fixture
def fake() -> FakeOllama:
    return FakeOllama()
