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

Egress limits (security review egress-providers-01 and -02): the name is resolved once per
connection and the adapter connects only to an address that is loopback or inside
``allowed_networks``; any other answer of a resolver is refused before text is sent
(``UNAVAILABLE``). Every classify call has one total deadline (``timeout_s``) over pin check
and chat, enforced on each network operation (``gw_inference.transport``). Bodies are read as a
stream with ``Accept-Encoding: identity``: a ``Content-Encoding``, a ``Content-Length`` over
the cap or more than ``_MAX_BODY_BYTES`` read are refused without decompressing or buffering.

Request budget (security review dos-limits-02): the deadline of a call is never later than
``ClassificationContext.deadline_monotonic`` (absolute ``time.monotonic()`` seconds), the time
left in the classifier budget of the request, so every HTTP timeout is capped at it. The
adapter owns the bounded queue in front of the runtime,
whose own wait for a free slot has no limit (``docs/research/inferenz/ollama-dauerbetrieb.md``
section 4): at most ``max_parallel`` calls run at a time, as many again wait, each until its
deadline; any further call is refused at once (``CLASSIFIER_BUSY``).
"""

from __future__ import annotations

import ipaddress
import json
import re
import threading
import time
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Final

import httpx
from gw_privacy.classifier_contract import build_messages, output_json_schema, resolve_model_output
from gw_privacy.types import ClassificationContext, DetectionResult, DetectionStatus

from gw_inference.transport import AddressCheck, DeadlineTransport, IPAddress, deadline_scope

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
_CONNECT_TIMEOUT_S: Final = 5.0
#: Fixed, neutral user agent (no version details).
_USER_AGENT: Final = "gateway-ai"
_LIMITS: Final = httpx.Limits(max_connections=8, max_keepalive_connections=4, keepalive_expiry=30.0)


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
    #: Internal networks (CIDR) besides loopback whose addresses may serve the classifier.
    allowed_networks: tuple[str, ...] = ()
    #: Calls that run at a time, as the runtime's ``OLLAMA_NUM_PARALLEL``; as many may wait.
    max_parallel: int = 1


class _Incomplete(Exception):
    """Internal control flow; carries a reason code only, never content."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class _Gate:
    """At most ``parallel`` calls at a time and as many waiting, each until its deadline. A
    call beyond that is refused at once: no queue without limit (dos-limits-02)."""

    def __init__(self, parallel: int) -> None:
        self._running = threading.BoundedSemaphore(parallel)
        self._admitted = threading.BoundedSemaphore(2 * parallel)

    @contextmanager
    def slot(self, deadline: float) -> Iterator[None]:
        if not self._admitted.acquire(blocking=False):
            raise _Incomplete("CLASSIFIER_BUSY")
        try:
            if not self._running.acquire(timeout=max(0.0, deadline - time.monotonic())):
                raise _Incomplete("TIMEOUT")
            try:
                yield
            finally:
                self._running.release()
        finally:
            self._admitted.release()


class OllamaClassifier:
    """``LocalClassifier`` backed by a local Ollama runtime."""

    def __init__(self, settings: OllamaSettings, client: httpx.Client | None = None) -> None:
        """``client`` exists for tests and is used as given; without it the adapter builds its
        own hardened client (peer address check, deadline, no redirects, no proxies)."""
        self._settings = settings
        self._base_url = _validated_base_url(settings)
        networks = _validated_networks(settings.allowed_networks)
        self._client = client if client is not None else build_client(networks)
        self._gate = _Gate(settings.max_parallel)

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
        """True if the runtime answers from an allowed address within the deadline and the
        pinned model (and digest) is present. Sends no text."""
        deadline = time.monotonic() + self._settings.timeout_s
        try:
            with deadline_scope(deadline):
                self._check_pin(deadline)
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
        # One total deadline for waiting, pin check and chat (INV-LAI-10), never later than
        # the time left in the classifier budget of the request (dos-limits-02).
        deadline = time.monotonic() + settings.timeout_s
        if context.deadline_monotonic is not None:
            deadline = min(deadline, context.deadline_monotonic)
        with self._gate.slot(deadline), deadline_scope(deadline):
            if settings.expected_digest is not None:
                self._check_pin(deadline)
            body = self._request("POST", "/api/chat", payload, deadline)
        content = _chat_content(body, num_predict=num_predict, num_ctx=settings.num_ctx)
        return resolve_model_output(content, text, detector=self.label)

    def _check_pin(self, deadline: float) -> None:
        """Raise unless the configured model is installed (with the expected digest)."""
        body = self._request("GET", "/api/tags", None, deadline)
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
        self, method: str, path: str, payload: Mapping[str, object] | None, deadline: float
    ) -> Mapping[str, object]:
        left = deadline - time.monotonic()
        if left <= 0:
            raise _Incomplete("TIMEOUT")
        try:
            with self._client.stream(
                method,
                self._base_url + path,
                json=payload,
                timeout=httpx.Timeout(left, connect=min(_CONNECT_TIMEOUT_S, left)),
                follow_redirects=False,
            ) as response:
                raw = _read_body(response, deadline)
        except httpx.TimeoutException:
            raise _Incomplete("TIMEOUT") from None
        except httpx.HTTPError:
            raise _Incomplete("UNAVAILABLE") from None
        try:
            body = json.loads(raw)
        except (ValueError, RecursionError):
            raise _Incomplete("RESPONSE_INVALID") from None
        if not isinstance(body, dict):
            raise _Incomplete("RESPONSE_INVALID")
        return body


def build_client(
    networks: tuple[ipaddress.IPv4Network | ipaddress.IPv6Network, ...],
) -> httpx.Client:
    """Hardened client like the provider egress client: connects only to loopback or
    ``networks``, deadline on every network operation, no redirects, no proxy or certificate
    settings from the environment, bounded connection pool, no compressed answers."""
    return httpx.Client(
        transport=DeadlineTransport(limits=_LIMITS, address_allowed=_address_check(networks)),
        follow_redirects=False,
        max_redirects=0,
        trust_env=False,
        headers={
            "Accept": "application/json",
            "Accept-Encoding": "identity",
            "User-Agent": _USER_AGENT,
        },
    )


def _address_check(
    networks: tuple[ipaddress.IPv4Network | ipaddress.IPv6Network, ...],
) -> AddressCheck:
    def allowed(address: IPAddress) -> bool:
        if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped is not None:
            address = address.ipv4_mapped
        return address.is_loopback or any(address in network for network in networks)

    return allowed


def _read_body(response: httpx.Response, deadline: float) -> bytes:
    """Raw body of a 200 answer, read as a stream and never decompressed. Error bodies are
    not read."""
    if response.status_code != httpx.codes.OK:
        raise _Incomplete("HTTP_ERROR")
    encoding = response.headers.get("content-encoding", "identity").strip().lower()
    if encoding not in ("", "identity"):
        raise _Incomplete("RESPONSE_INVALID")
    declared = response.headers.get("content-length", "").strip()
    if declared and (not declared.isdigit() or int(declared) > _MAX_BODY_BYTES):
        raise _Incomplete("RESPONSE_INVALID")
    buffer = bytearray()
    # Identity encoding is checked above, so these are the bytes as sent.
    for chunk in response.iter_bytes():
        buffer += chunk
        if len(buffer) > _MAX_BODY_BYTES:
            raise _Incomplete("RESPONSE_INVALID")
        if time.monotonic() > deadline:
            raise _Incomplete("TIMEOUT")
    return bytes(buffer)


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
    if (
        settings.timeout_s <= 0
        or settings.num_ctx <= 0
        or settings.max_chars <= 0
        or settings.max_parallel <= 0
    ):
        raise ValueError("Ollama-Grenzwerte müssen positiv sein.")
    port = f":{url.port}" if url.port is not None else ""
    host = f"[{url.host}]" if ":" in url.host else url.host
    return f"{url.scheme}://{host}{port}"


def _validated_networks(
    values: tuple[str, ...],
) -> tuple[ipaddress.IPv4Network | ipaddress.IPv6Network, ...]:
    """Internal networks only; ``ValueError`` (without the value) for anything else."""
    networks: list[ipaddress.IPv4Network | ipaddress.IPv6Network] = []
    for value in values:
        try:
            network = ipaddress.ip_network(value.strip(), strict=True)
        except (ValueError, TypeError, AttributeError):
            raise ValueError("Ollama-Netze müssen CIDR-Angaben sein.") from None
        if not is_internal_network(network):
            raise ValueError("Ollama-Netze müssen interne Adressbereiche sein.")
        networks.append(network)
    return tuple(networks)


def is_internal_network(network: ipaddress.IPv4Network | ipaddress.IPv6Network) -> bool:
    """Private or loopback range; never link-local, multicast, unspecified or reserved."""
    return (
        network.is_private
        and not network.is_link_local
        and not network.is_multicast
        and not network.is_unspecified
        and not network.is_reserved
        and not network.network_address.is_unspecified
        and network.prefixlen >= (8 if network.version == 4 else 16)
    )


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
