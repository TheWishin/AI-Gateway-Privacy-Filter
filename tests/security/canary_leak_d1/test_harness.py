"""Harness self tests: log capture at DEBUG restores the logging state, the scripted fake
records every request before it replaces the answer, and the collectors name their items."""

from __future__ import annotations

import logging
from pathlib import Path

import httpx
from fake_provider.app import create_app as create_fake_provider
from fastapi.testclient import TestClient

from tests.security.canary_leak_d1.harness import (
    OPENAI_BASE_URL,
    LogCollector,
    Script,
    ScriptedFake,
    changed_files,
    debug_logging,
    provider_items,
    snapshot,
)
from tests.security.canary_leak_d1.run import session_cookie

CHAT = {"model": "fake-ok", "messages": [{"role": "user", "content": "Hallo"}]}


def test_debug_logging_captures_everything_and_restores_state() -> None:
    quiet = logging.getLogger("canary_leak_d1.selftest.quiet")
    quiet.setLevel(logging.WARNING)
    quiet.propagate = False
    collector = LogCollector()
    try:
        with debug_logging(collector):
            quiet.debug("probe %s", "debug-arg")
            logging.getLogger("canary_leak_d1.selftest.other").info("probe info")
        assert quiet.level == logging.WARNING
        assert collector not in quiet.handlers
        assert collector not in logging.getLogger().handlers
        quiet.warning("after the run")
    finally:
        quiet.propagate = True
        quiet.setLevel(logging.NOTSET)
    data = b"".join(item.data for item in collector.items())
    assert b"debug-arg" in data and b"probe info" in data
    assert b"after the run" not in data
    assert all(item.locator.startswith("record:") for item in collector.items())


def test_scripted_fake_records_request_and_replaces_answer() -> None:
    fake = ScriptedFake(create_fake_provider())
    client = TestClient(fake, base_url=OPENAI_BASE_URL)
    plain = client.post("/v1/chat/completions", json=CHAT, headers={"authorization": "Bearer x"})
    assert plain.status_code == 200
    fake.script = Script(content="Ersetzt durch das Skript")
    scripted = client.post("/v1/chat/completions", json=CHAT, headers={"authorization": "Bearer x"})
    assert scripted.json()["choices"][0]["message"]["content"] == "Ersetzt durch das Skript"
    fake.script = Script(status=503, body=b'{"error":{"message":"weg"}}')
    failed = client.post("/v1/chat/completions", json=CHAT, headers={"authorization": "Bearer x"})
    assert failed.status_code == 503
    assert fake.script is None  # a script applies to exactly one request
    assert len(fake.received) == 3
    locators = {item.locator for item in provider_items(fake)}
    assert {"request#0:openai:path", "request#2:openai:body"} <= locators
    assert "request#1:openai:header:authorization" in locators


def test_session_cookie_is_read_from_either_cookie_name() -> None:
    token = "".join(("Ab", "_" * 20, "-9"))
    for name in ("gw_session", "__Host-gw_session"):
        header = f"{name}={token}; HttpOnly; Path=/; SameSite=strict"
        assert session_cookie(httpx.Response(200, headers=[("set-cookie", header)])) == token
    cleared = 'gw_session=""; expires=Thu, 01 Jan 1970 00:00:00 GMT; Path=/'
    assert session_cookie(httpx.Response(204, headers=[("set-cookie", cleared)])) == ""
    assert session_cookie(httpx.Response(200)) == ""


def test_filesystem_difference_reports_new_and_changed_files(tmp_path: Path) -> None:
    (tmp_path / "same.txt").write_text("a")
    (tmp_path / "changed.txt").write_text("a")
    before = snapshot(tmp_path)
    (tmp_path / "changed.txt").write_text("b")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "new.bin").write_bytes(b"\0")
    assert changed_files(tmp_path, before) == ["changed.txt", "sub/new.bin"]
