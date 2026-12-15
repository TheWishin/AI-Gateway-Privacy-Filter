"""Ollama classifier adapter (ticket D1-06, owner: team C). Frozen signatures (D1-02).

Runtime rules (ADR-003, spikes/local-ai/SETUP.md): ``OLLAMA_NO_CLOUD=1`` on the runtime,
``think=false``, ``truncate=false``, ``shift=false``, JSON schema format, temperature 0,
``keep_alive`` bounded, no model pull at runtime, model pinned by name and digest.

Fail closed: every problem (timeout, connection error, HTTP status, invalid envelope, output
limit, digest mismatch, invalid model output) returns ``DetectionResult.incomplete(<code>)``,
which the gateway turns into BLOCK or 503. Nothing here logs; text, prompt and model output
never appear in results, exceptions or reason codes. The ``thinking`` field is never read.

Requests go only to the configured base URL (loopback, private address or a single-label
service name such as ``ollama``), without redirects and without proxy settings from the
environment. Only ``GET /api/tags`` and ``POST /api/chat`` are used; nothing is ever pulled.
"""

from __future__ import annotations

import ipaddress
import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final

import httpx
from gw_privacy.classifier_contract import build_messages, output_json_schema, resolve_model_output
from gw_privacy.types import ClassificationContext, DetectionResult, DetectionStatus

_SEED: Final = 1337
_KEEP_ALIVE: Final = "10m"
#: Tokens reserved for the chat template around the messages.
_TEMPLATE_TOKENS: Final = 64
_MIN_PREDICT: Final = 256
_MAX_PREDICT: Final = 2048
#: Upper bound for a response body; larger bodies are not parsed.
_MAX_BODY_BYTES: Final = 1_048_576
_DIGEST: Final = re.compile(r"[0-9a-f]{64}")
_SINGLE_LABEL_HOST: Final = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")


@dataclass(frozen=True, slots=True)
class OllamaSettings:
    #: Internal base URL, e.g. ``http://127.0.0.1:11434``. Fixed at startup, never from a request.
    base_url: str
    model: str
    #: Expected model digest (sha256 hex). ``None`` skips the digest check (development only).
    expected_digest: str | None = None
    timeout_s: float = 20.0
    num_ctx: int = 8192
    #: Upper bound for the text length sent to the model, in code points.
    max_chars: int = 12_000


class _Incomplete(Exception):
    """Internal control flow; carries a reason code only, never content."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class OllamaClassifier:
    """``LocalClassifier`` backed by a local Ollama runtime."""

    def __init__(self, settings: OllamaSettings, client: httpx.Client | None = None) -> None:
        self._settings = settings
        self._client = client
        self._base_url = _validated_base_url(settings)

    @property
    def label(self) -> str:
        return f"ollama:{self._settings.model}"

    def classify(self, text: str, context: ClassificationContext) -> DetectionResult:
        try:
            return self._classify(text, context)
        except _Incomplete as exc:
            return DetectionResult.incomplete(exc.code, detector=self.label)
        except Exception:  # noqa: BLE001 - port contract: never raise, fail closed
            return DetectionResult.incomplete("ADAPTER_FAULT", detector=self.label)

    def check_ready(self) -> bool:
        """True if the runtime answers and the pinned model (and digest) is present."""
        try:
            with self._session() as client:
                self._check_pin(client)
        except Exception:  # noqa: BLE001 - readiness is a yes/no answer
            return False
        return True

    def _classify(self, text: str, context: ClassificationContext) -> DetectionResult:
        settings = self._settings
        if not text.strip():
            return DetectionResult(status=DetectionStatus.COMPLETE, detector=self.label)
        if len(text) > settings.max_chars:
            raise _Incomplete("INPUT_TOO_LONG")
        try:
            text_bytes = len(text.encode("utf-8"))
        except UnicodeEncodeError:
            raise _Incomplete("INPUT_NOT_ANALYZABLE") from None
        num_predict = _output_budget(text_bytes)
        messages = build_messages(text, context)
        # Upper bound of one token per byte: block without a model call if the whole text,
        # the prompt and the output cannot fit into the context window (ADR-003).
        prompt_bytes = sum(len(message["content"].encode("utf-8")) for message in messages)
        if prompt_bytes + _TEMPLATE_TOKENS + num_predict > settings.num_ctx:
            raise _Incomplete("INPUT_TOO_LONG")
        payload = {
            "model": settings.model,
            "messages": messages,
            "format": output_json_schema(),
            "stream": False,
            "think": False,
            "truncate": False,
            "shift": False,
            "keep_alive": _KEEP_ALIVE,
            "options": {
                "temperature": 0,
                "seed": _SEED,
                "num_ctx": settings.num_ctx,
                "num_predict": num_predict,
            },
        }
        with self._session() as client:
            if settings.expected_digest is not None:
                self._check_pin(client)
            body = self._request(client, "POST", "/api/chat", payload)
        content = _chat_content(body, num_predict=num_predict, num_ctx=settings.num_ctx)
        return resolve_model_output(content, text, detector=self.label)

    def _session(self) -> _Session:
        return _Session(self._client, self._settings.timeout_s)

    def _check_pin(self, client: httpx.Client) -> None:
        """Raise unless the configured model is installed (with the expected digest)."""
        body = self._request(client, "GET", "/api/tags", None)
        models = body.get("models")
        if not isinstance(models, list):
            raise _Incomplete("RESPONSE_INVALID")
        entry = _find_model(models, self._settings.model)
        if entry is None:
            raise _Incomplete("MODEL_MISSING")
        expected = self._settings.expected_digest
        if expected is None:
            return
        digest = entry.get("digest")
        if not isinstance(digest, str):
            raise _Incomplete("MODEL_PIN_MISMATCH")
        digest = digest.strip().lower().removeprefix("sha256:")
        if digest != expected.strip().lower():
            raise _Incomplete("MODEL_PIN_MISMATCH")

    def _request(
        self, client: httpx.Client, method: str, path: str, payload: Mapping[str, object] | None
    ) -> Mapping[str, object]:
        try:
            response = client.request(
                method,
                self._base_url + path,
                json=payload,
                timeout=self._settings.timeout_s,
                follow_redirects=False,
            )
        except httpx.TimeoutException:
            raise _Incomplete("TIMEOUT") from None
        except httpx.HTTPError:
            raise _Incomplete("UNAVAILABLE") from None
        if response.status_code != httpx.codes.OK:
            raise _Incomplete("HTTP_ERROR")
        if len(response.content) > _MAX_BODY_BYTES:
            raise _Incomplete("RESPONSE_INVALID")
        try:
            body = response.json()
        except ValueError:
            raise _Incomplete("RESPONSE_INVALID") from None
        if not isinstance(body, dict):
            raise _Incomplete("RESPONSE_INVALID")
        return body


class _Session:
    """Uses the injected client, or a short-lived client without redirects and proxies."""

    def __init__(self, client: httpx.Client | None, timeout_s: float) -> None:
        self._injected = client
        self._timeout_s = timeout_s
        self._owned: httpx.Client | None = None

    def __enter__(self) -> httpx.Client:
        if self._injected is not None:
            return self._injected
        self._owned = httpx.Client(timeout=self._timeout_s, follow_redirects=False, trust_env=False)
        return self._owned

    def __exit__(self, *_exc: object) -> None:
        if self._owned is not None:
            self._owned.close()
            self._owned = None


def _chat_content(body: Mapping[str, object], *, num_predict: int, num_ctx: int) -> str:
    """Model output from a complete, non-truncated ``/api/chat`` envelope."""
    message = body.get("message")
    if not isinstance(message, dict):
        raise _Incomplete("RESPONSE_INVALID")
    content = message.get("content")
    if not isinstance(content, str):
        raise _Incomplete("RESPONSE_INVALID")
    if body.get("done") is not True:
        raise _Incomplete("ENVELOPE_INCOMPLETE")
    done_reason = body.get("done_reason")
    if done_reason == "length":
        raise _Incomplete("OUTPUT_LIMIT_REACHED")
    if done_reason != "stop" or message.get("tool_calls"):
        raise _Incomplete("FINISH_REASON_UNKNOWN")
    eval_count = body.get("eval_count")
    if type(eval_count) is not int:
        raise _Incomplete("ENVELOPE_INCOMPLETE")
    if eval_count >= num_predict:
        raise _Incomplete("OUTPUT_LIMIT_REACHED")
    prompt_eval_count = body.get("prompt_eval_count")
    if type(prompt_eval_count) is int and prompt_eval_count + eval_count >= num_ctx:
        raise _Incomplete("CONTEXT_EXHAUSTED")
    return content


def _find_model(models: list[object], model: str) -> Mapping[str, object] | None:
    names = {model} if ":" in model else {model, model + ":latest"}
    for entry in models:
        if isinstance(entry, dict) and (entry.get("name") in names or entry.get("model") in names):
            return entry
    return None


def _output_budget(text_bytes: int) -> int:
    """``num_predict`` derived from the input length (quotes cannot exceed the text by much)."""
    return max(_MIN_PREDICT, min(_MAX_PREDICT, 128 + text_bytes))


def _validated_base_url(settings: OllamaSettings) -> str:
    """Normalized base URL; ``ValueError`` (without the URL) for anything but an internal host."""
    try:
        url = httpx.URL(settings.base_url)
    except (httpx.InvalidURL, TypeError):
        raise ValueError("Ollama-Adresse ist keine gültige URL.") from None
    if url.scheme not in ("http", "https") or url.userinfo or url.query or url.fragment:
        raise ValueError("Ollama-Adresse muss http(s) ohne Zugangsdaten und Parameter sein.")
    if url.path not in ("", "/") or not _is_internal_host(url.host):
        raise ValueError("Ollama-Adresse muss eine interne Adresse ohne Pfad sein.")
    if not settings.model.strip():
        raise ValueError("Ollama-Modell fehlt.")
    if settings.expected_digest is not None and not _DIGEST.fullmatch(
        settings.expected_digest.strip().lower()
    ):
        raise ValueError("Ollama-Digest muss ein sha256-Hexwert sein.")
    if settings.timeout_s <= 0 or settings.num_ctx <= 0 or settings.max_chars <= 0:
        raise ValueError("Ollama-Grenzwerte müssen positiv sein.")
    port = f":{url.port}" if url.port is not None else ""
    host = f"[{url.host}]" if ":" in url.host else url.host
    return f"{url.scheme}://{host}{port}"


def _is_internal_host(host: str) -> bool:
    if host == "localhost":
        return True
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        # Single-label service names (compose, cluster-internal); dotted names may be public.
        return _SINGLE_LABEL_HOST.fullmatch(host) is not None
    if address.is_link_local or address.is_unspecified or address.is_multicast:
        return False
    return address.is_loopback or address.is_private
