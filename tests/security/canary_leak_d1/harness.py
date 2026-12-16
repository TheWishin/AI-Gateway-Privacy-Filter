"""In-process harness of ``canary_leak_d1``: the real gateway stack and the sink collectors.

D1 deviation from section 12 rule 2 of the suite document: the fake provider does not run as a
separate process. It runs in-process behind a Starlette ``TestClient`` that is injected into the
real ``GatewayProviderRegistry`` (base URL ``https://api.openai.com``), so it records every
request that leaves the gateway's provider adapters (SK-14, ``P-REQ``). The fake's recordings
are evaluated through ``P-REQ`` only and are never collected as a sink themselves (rule 2 of
section 5). No socket is opened and no real provider is ever contacted.
"""

from __future__ import annotations

import asyncio
import hashlib
import io
import json
import logging
import os
import sqlite3
import sys
import tempfile
from collections.abc import Callable, Iterator
from contextlib import contextmanager, suppress
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Final

import httpx
import pytest
from fake_provider.app import create_app as create_fake_provider
from fastapi import FastAPI
from fastapi.testclient import TestClient
from gateway.adapters import detection
from gateway.adapters.persistence import sqlite as sqlite_store
from gateway.adapters.providers.registry import GatewayProviderRegistry
from gateway.adapters.secrets import InMemoryProviderSecrets
from gateway.application.services import Services
from gateway.bootstrap import create_app, seed_env_provider_configs
from gateway.platform.config import Settings
from sqlalchemy import Engine
from starlette.types import Message, Receive, Scope, Send

from tests.security.canary_leak_d1.checker import SinkItem

OPENAI_BASE_URL: Final = "https://api.openai.com"
DB_SUFFIXES: Final = ("", "-wal", "-shm", "-journal")


# --- SK-03: every response seen by the test client --------------------------------------------


@dataclass(frozen=True, slots=True)
class ResponseRecord:
    label: str
    number: int
    status: int
    headers: tuple[tuple[bytes, bytes], ...]
    body: bytes = field(repr=False)


class RecordingClient:
    """Wraps the gateway ``TestClient``; every response is kept for SK-03 (body and headers).

    ``client`` keeps the session cookie like the admin's browser. ``app_client`` on the same app
    never holds a cookie, like an application that sends only its gateway key: a request with
    key and session cookie together is refused (CK-03)."""

    def __init__(self, client: TestClient, app_client: TestClient) -> None:
        self.client = client
        self.app_client = app_client
        self.responses: list[ResponseRecord] = []

    def request(
        self, label: str, method: str, url: str, *, cookies: bool = True, **kwargs: Any
    ) -> httpx.Response:
        sender = self.client if cookies else self.app_client
        response = sender.request(method, url, **kwargs)
        self.responses.append(
            ResponseRecord(
                label=label,
                number=len(self.responses),
                status=response.status_code,
                headers=tuple(response.headers.raw),
                body=response.content,
            )
        )
        return response

    def items(self) -> list[SinkItem]:
        items: list[SinkItem] = []
        for record in self.responses:
            prefix = f"response:{record.label}#{record.number}"
            items.append(SinkItem(f"{prefix}:body", record.body))
            for name, value in record.headers:
                items.append(SinkItem(f"{prefix}:header:{name.decode('latin-1').lower()}", value))
        return items


# --- SK-14: the fake provider, with optional scripted answers --------------------------------


@dataclass
class Script:
    """Replaces the answer of the next provider request after the fake recorded it."""

    status: int = 200
    content: str | None = None
    body: bytes | None = field(default=None, repr=False)
    headers: dict[str, str] = field(default_factory=dict, repr=False)
    delay_before_s: float = 0.0
    delay_during_s: float = 0.0
    error: Callable[[], Exception] | None = None


class ScriptedFake:
    """ASGI wrapper around the fake provider app. The fake always receives and records the
    request; a script only replaces what the gateway gets back (answer text, error, delay,
    connection loss)."""

    def __init__(self, app: FastAPI) -> None:
        self.app = app
        self.script: Script | None = None

    @property
    def received(self) -> list[Any]:
        received: list[Any] = self.app.state.received
        return received

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        script, self.script = self.script, None
        if scope["type"] != "http" or script is None:
            await self.app(scope, receive, send)
            return
        captured: list[Message] = []

        async def capture(message: Message) -> None:
            captured.append(message)

        await self.app(scope, receive, capture)
        if script.error is not None:
            raise script.error()
        if script.delay_before_s:
            await asyncio.sleep(script.delay_before_s)
        body = script.body
        if body is None:
            original = b"".join(
                m.get("body", b"") for m in captured if m["type"] == "http.response.body"
            )
            document = json.loads(original)
            if script.content is not None:
                document["choices"][0]["message"]["content"] = script.content
            body = json.dumps(document, ensure_ascii=False).encode("utf-8")
        headers = [
            (b"content-type", b"application/json"),
            (b"content-length", str(len(body)).encode()),
        ]
        headers += [(k.lower().encode(), v.encode()) for k, v in script.headers.items()]
        await send({"type": "http.response.start", "status": script.status, "headers": headers})
        if script.delay_during_s:
            await asyncio.sleep(script.delay_during_s)
        await send({"type": "http.response.body", "body": body, "more_body": False})


def provider_items(fake: ScriptedFake) -> list[SinkItem]:
    """``P-REQ``: per recorded request its API, path, every header and the body."""
    items: list[SinkItem] = []
    for number, request in enumerate(fake.received):
        prefix = f"request#{number}:{request.api}"
        items.append(SinkItem(f"{prefix}:path", request.path.encode("utf-8")))
        for name, value in request.headers.items():
            items.append(SinkItem(f"{prefix}:header:{name}", value.encode("utf-8")))
        body = json.dumps(request.body, ensure_ascii=False).encode("utf-8")
        items.append(SinkItem(f"{prefix}:body", body))
    return items


# --- SK-01: log records at DEBUG and process output --------------------------------------------


class LogCollector(logging.Handler):
    """Root handler at DEBUG. Keeps the formatted record (with traceback, if any) and the full
    ``repr`` of the record attributes, so extra fields and arguments are searched too."""

    def __init__(self) -> None:
        super().__init__(level=logging.DEBUG)
        self.records: list[tuple[str, bytes]] = []
        self.setFormatter(logging.Formatter("%(name)s %(levelname)s %(message)s"))

    def emit(self, record: logging.LogRecord) -> None:
        try:
            text = self.format(record) + "\n" + repr(record.__dict__)
        except Exception as exc:  # noqa: BLE001 - keep the type only; the record is still counted
            text = f"unformattable record {type(exc).__name__}"
        self.records.append((record.name, text.encode("utf-8", "backslashreplace")))

    def items(self) -> list[SinkItem]:
        return [
            SinkItem(f"record:{index}:{name}", data)
            for index, (name, data) in enumerate(self.records)
        ]


@contextmanager
def debug_logging(collector: LogCollector) -> Iterator[None]:
    """Everything at DEBUG for the duration of the run (L-12), restored afterwards."""
    root = logging.getLogger()
    saved_root = root.level
    saved_disable = logging.root.manager.disable
    saved_levels: dict[str, int] = {}
    extra_handlers: list[logging.Logger] = []
    logging.disable(logging.NOTSET)
    root.setLevel(logging.DEBUG)
    root.addHandler(collector)
    for name, item in list(logging.root.manager.loggerDict.items()):
        if isinstance(item, logging.Logger):
            saved_levels[name] = item.level
            item.setLevel(logging.NOTSET)
            if not item.propagate:
                item.addHandler(collector)
                extra_handlers.append(item)
    try:
        yield
    finally:
        root.removeHandler(collector)
        for logger in extra_handlers:
            logger.removeHandler(collector)
        for name, level in saved_levels.items():
            logging.getLogger(name).setLevel(level)
        root.setLevel(saved_root)
        logging.disable(saved_disable)


@contextmanager
def capture_output(target: Path) -> Iterator[None]:
    """Standard output and error on file descriptor and ``sys`` level (what ``capfd`` does for
    one test, here for the whole module-scoped run)."""
    for stream in (sys.stdout, sys.stderr):
        with suppress(Exception):
            stream.flush()
    saved_fds = {fd: os.dup(fd) for fd in (1, 2)}
    saved_streams = (sys.stdout, sys.stderr)
    with target.open("wb") as sink:
        os.dup2(sink.fileno(), 1)
        os.dup2(sink.fileno(), 2)
        out = io.TextIOWrapper(os.fdopen(os.dup(1), "wb"), encoding="utf-8", line_buffering=True)
        err = io.TextIOWrapper(os.fdopen(os.dup(2), "wb"), encoding="utf-8", line_buffering=True)
        sys.stdout, sys.stderr = out, err
        try:
            yield
        finally:
            for stream in (out, err):
                with suppress(Exception):
                    stream.flush()
            sys.stdout, sys.stderr = saved_streams
            out.close()
            err.close()
            for fd, saved in saved_fds.items():
                os.dup2(saved, fd)
                os.close(saved)


# --- SK-09: filesystem difference ----------------------------------------------------------------


def snapshot(root: Path) -> dict[str, tuple[int, str]]:
    state: dict[str, tuple[int, str]] = {}
    for path in sorted(root.rglob("*")):
        if path.is_file():
            data = path.read_bytes()
            state[path.relative_to(root).as_posix()] = (len(data), hashlib.sha256(data).hexdigest())
    return state


def changed_files(root: Path, before: dict[str, tuple[int, str]]) -> list[str]:
    after = snapshot(root)
    return sorted(name for name, state in after.items() if before.get(name) != state)


@contextmanager
def _environ(name: str, value: str) -> Iterator[None]:
    saved = os.environ.get(name)
    os.environ[name] = value
    try:
        yield
    finally:
        if saved is None:
            os.environ.pop(name, None)
        else:
            os.environ[name] = saved


@contextmanager
def redirected_tempdir(path: Path) -> Iterator[None]:
    """The process temp directory of the run (``tempfile`` and ``TMPDIR``), so the difference
    is not disturbed by other processes on the machine."""
    saved_tempdir = tempfile.tempdir
    tempfile.tempdir = str(path)
    try:
        with _environ("TMPDIR", str(path)):
            yield
    finally:
        tempfile.tempdir = saved_tempdir


@contextmanager
def redirected_home(path: Path) -> Iterator[None]:
    """The home directory of the run (``HOME``, read by ``Path.home`` and ``expanduser``), so
    files a component writes below ``~`` land in a directory the SK-09 difference covers."""
    with _environ("HOME", str(path)):
        yield


# --- SK-04 and SK-05: SQLite ----------------------------------------------------------------------


def _table_of(statement: str) -> str:
    for keyword in ('INSERT INTO "', "INSERT INTO ", 'CREATE TABLE "', "CREATE TABLE "):
        if statement.startswith(keyword):
            rest = statement[len(keyword) :]
            return rest.split('"', 1)[0] if keyword.endswith('"') else rest.split(" ", 1)[0]
    return "schema"


def logical_dump(path: Path) -> list[SinkItem]:
    """SK-04: ``iterdump`` of all tables, one item per statement with its table name."""
    connection = sqlite3.connect(path)
    try:
        statements = list(connection.iterdump())
    finally:
        connection.close()
    return [
        SinkItem(f"table:{_table_of(statement)}:stmt{index}", statement.encode("utf-8"))
        for index, statement in enumerate(statements)
    ]


def physical_files(path: Path, phase: str) -> list[SinkItem]:
    """SK-05: raw bytes of the database file with ``-wal``, ``-shm`` and ``-journal``."""
    items: list[SinkItem] = []
    for suffix in DB_SUFFIXES:
        candidate = path.with_name(path.name + suffix)
        if candidate.is_file():
            items.append(SinkItem(f"file:{candidate.name}@{phase}", candidate.read_bytes()))
    return items


# --- Stack ---------------------------------------------------------------------------------------


@dataclass
class Stack:
    settings: Settings
    services: Services
    app: FastAPI
    client: RecordingClient
    fake: ScriptedFake
    provider_http: TestClient
    engines: list[Engine]

    @property
    def database(self) -> Path:
        return self.settings.database_path

    def dispose(self) -> None:
        for engine in self.engines:
            engine.dispose()


def build_stack(settings: Settings) -> Stack:
    """Services like ``bootstrap.build_services``, with the fake provider injected as the HTTP
    client of the real provider registry. Real stores, detector and privacy core."""
    engines: list[Engine] = []
    original_open = sqlite_store.open_engine

    def recording_open(path: Path) -> Engine:
        engine = original_open(path)
        engines.append(engine)
        return engine

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(sqlite_store, "open_engine", recording_open)
        stores = sqlite_store.build_stores(settings)
    secrets = InMemoryProviderSecrets.from_env(settings.providers)
    seed_env_provider_configs(settings, stores)
    fake = ScriptedFake(create_fake_provider())
    provider_http = TestClient(fake, base_url=OPENAI_BASE_URL)
    providers = GatewayProviderRegistry(
        settings, stores.provider_configs, secrets, http_client=provider_http
    )
    services = Services(
        settings=settings,
        secrets=secrets,
        stores=stores,
        providers=providers,
        detector=detection.build_detector(settings),
    )
    app = create_app(settings, services)
    client = RecordingClient(
        TestClient(app, raise_server_exceptions=False),
        TestClient(app, raise_server_exceptions=False),
    )
    return Stack(settings, services, app, client, fake, provider_http, engines)
