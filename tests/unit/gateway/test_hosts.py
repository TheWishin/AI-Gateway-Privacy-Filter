"""Host and origin parsing of the inbound checks (auth-web-02, auth-web-04)."""

from __future__ import annotations

import pytest
from gateway.platform.hosts import (
    LOOPBACK_HOSTS,
    Authority,
    canonical_host,
    host_allowed,
    is_request_origin,
    origin_allowed,
    parse_authority,
)

ALLOWED = LOOPBACK_HOSTS | {"gateway.localhost"}


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("127.0.0.1:8080", Authority("127.0.0.1", 8080)),
        ("127.0.0.1", Authority("127.0.0.1", None)),
        ("LOCALHOST:5173", Authority("localhost", 5173)),
        ("localhost.:8080", Authority("localhost", 8080)),
        ("[::1]:8080", Authority("::1", 8080)),
        ("[::1]", Authority("::1", None)),
        ("[0:0:0:0:0:0:0:1]:8080", Authority("::1", 8080)),
        ("Gateway.Localhost:65535", Authority("gateway.localhost", 65535)),
    ],
)
def test_parse_authority_canonical_form(value: str, expected: Authority) -> None:
    assert parse_authority(value) == expected


@pytest.mark.parametrize(
    "value",
    [
        "",
        ":8080",
        "::1",  # IPv6 only in brackets
        "[::1",
        "[::1]x",
        "[::1]:",
        "127.0.0.1:",
        "127.0.0.1:0",
        "127.0.0.1:65536",
        "127.0.0.1:99999",
        "127.0.0.1:8080:8080",
        "127.0.0.1:80a",
        "user@127.0.0.1",
        "127.0.0.1/admin",
        "localhost..",
        " localhost",
        "[fe80::1%25eth0]:8080",
        "a" * 254,
    ],
)
def test_parse_authority_rejects_malformed_values(value: str) -> None:
    assert parse_authority(value) is None


@pytest.mark.parametrize(
    "host",
    [
        "127.0.0.1:8080",
        "127.0.0.1",
        "localhost:5173",
        "LocalHost:8080",
        "localhost.:8080",
        "[::1]:8080",
        "[::1]",
        "gateway.localhost:8080",
    ],
)
def test_allowed_hosts_with_any_port(host: str) -> None:
    assert host_allowed(host, ALLOWED)


@pytest.mark.parametrize(
    "host",
    [
        "rebind.attacker.example:8080",
        "127.0.0.1.attacker.example",
        "localhost.attacker.example:8080",
        "evil.example",
        "169.254.169.254",
        "127.0.0.2:8080",
        "[::2]:8080",
        "[::ffff:127.0.0.1]:8080",
        "0.0.0.0:8080",
        "testserver",
        "",
        "::1",
        "x" * 200,
    ],
)
def test_foreign_hosts_are_refused(host: str) -> None:
    assert not host_allowed(host, ALLOWED)


@pytest.mark.parametrize(
    "origin",
    [
        "http://127.0.0.1:8080",
        "http://127.0.0.1:5173",  # Vite dev server proxying to the gateway
        "http://localhost:8080",
        "http://[::1]:8080",
        "https://gateway.localhost",
        "http://127.0.0.1",
    ],
)
def test_allowed_origins(origin: str) -> None:
    assert origin_allowed(origin, ALLOWED)


@pytest.mark.parametrize(
    "origin",
    [
        "null",
        "",
        "https://evil.example",
        "http://rebind.attacker.example:8080",
        "http://127.0.0.1.attacker.example",
        "file://",
        "ftp://127.0.0.1",
        "HTTP://127.0.0.1:8080",
        "http://127.0.0.1:8080/",
        "http://user@127.0.0.1:8080",
        "http://127.0.0.1:8080?x=1",
        "chrome-extension://abcdefghijklmnop",
        "http:/127.0.0.1",
    ],
)
def test_foreign_or_malformed_origins_are_refused(origin: str) -> None:
    assert not origin_allowed(origin, ALLOWED)


@pytest.mark.parametrize(
    ("origin", "host", "scheme"),
    [
        ("http://127.0.0.1:8080", "127.0.0.1:8080", "http"),
        ("http://localhost:8080", "LOCALHOST:8080", "http"),
        ("http://localhost.:8080", "localhost:8080", "http"),
        ("http://[::1]:8080", "[0:0:0:0:0:0:0:1]:8080", "http"),
        ("http://127.0.0.1:9090", "127.0.0.1:9090", "http"),  # container port published as 9090
        ("http://testserver", "testserver", "http"),
        ("http://127.0.0.1", "127.0.0.1:80", "http"),  # default port written out or not
        ("https://gateway.localhost", "gateway.localhost:443", "https"),
    ],
)
def test_request_origin_is_exactly_the_own_origin(origin: str, host: str, scheme: str) -> None:
    assert is_request_origin(origin, host, scheme)


@pytest.mark.parametrize(
    ("origin", "host", "scheme"),
    [
        ("http://127.0.0.1:3000", "127.0.0.1:8080", "http"),  # page of another local service
        ("http://127.0.0.1:5173", "127.0.0.1:8080", "http"),  # Vite proxy, no Fetch Metadata
        ("http://127.0.0.1", "127.0.0.1:8080", "http"),
        ("http://localhost:8080", "127.0.0.1:8080", "http"),  # another name is another origin
        ("https://127.0.0.1:8080", "127.0.0.1:8080", "http"),  # another scheme
        ("https://127.0.0.1", "127.0.0.1", "http"),  # page on 443, gateway on 80
        ("http://rebind.attacker.example:8080", "127.0.0.1:8080", "http"),
        ("null", "127.0.0.1:8080", "http"),
        ("http://127.0.0.1:8080/", "127.0.0.1:8080", "http"),
        ("http://user@127.0.0.1:8080", "127.0.0.1:8080", "http"),
        ("http://127.0.0.1:8080", "", "http"),
        ("http://127.0.0.1:8080", "127.0.0.1:8080, evil.example", "http"),
        ("ws://127.0.0.1:8080", "127.0.0.1:8080", "ws"),
    ],
)
def test_other_origins_are_not_the_request_origin(origin: str, host: str, scheme: str) -> None:
    assert not is_request_origin(origin, host, scheme)


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("Gateway.Localhost.", "gateway.localhost"),
        ("[FD00::1]", "fd00::1"),
        ("fd00:0:0:0:0:0:0:1", "fd00::1"),
        ("192.0.2.10", "192.0.2.10"),
        ("demo_box", "demo_box"),
        ("*", None),
        ("gateway.localhost:8080", None),
        ("http://gateway.localhost", None),
        ("", None),
        (".", None),
    ],
)
def test_canonical_host(name: str, expected: str | None) -> None:
    assert canonical_host(name) == expected
