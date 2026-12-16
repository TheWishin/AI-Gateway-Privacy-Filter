"""Inbound host and origin checks (ADR-023 AB-2 and AB-10, CSRF rule CS-05).

The gateway answers only under the host names it is meant to be reached by: the loopback names
``127.0.0.1``, ``localhost`` and ``[::1]`` with any port, plus the names configured in
``GATEWAY_ALLOWED_HOSTS``. A request for any other ``Host`` never reaches a route, which stops
DNS rebinding from turning a foreign web page into a same-origin client of the gateway.

Names are compared in canonical form: lower case, without a trailing dot, IPv6 without brackets
in compressed notation. Header values never appear in errors or logs.
"""

from __future__ import annotations

import ipaddress
import re
from typing import Final, NamedTuple

#: Served by default, each with any port.
LOOPBACK_HOSTS: Final = frozenset({"127.0.0.1", "localhost", "::1"})

_PORT: Final = re.compile(r"[0-9]{1,5}")
#: One DNS label; ``_`` is tolerated because container service names may contain it.
_LABEL: Final = re.compile(r"[a-z0-9_](?:[a-z0-9_-]{0,61}[a-z0-9_])?")
_MAX_NAME_LENGTH: Final = 253
_WEB_SCHEMES: Final = frozenset({"http", "https"})


class Authority(NamedTuple):
    """Canonical host and optional port of a ``Host`` header or an origin."""

    host: str
    port: int | None


def _ipv6(literal: str) -> str | None:
    if "%" in literal:  # zone ids name an interface, never a served host
        return None
    try:
        return ipaddress.IPv6Address(literal).compressed
    except ValueError:
        return None


def _name(name: str) -> str | None:
    """Canonical IPv4 address or DNS name; ``None`` for anything else, IPv6 included."""
    lowered = name.lower()
    if lowered.endswith("."):
        lowered = lowered[:-1]
    if not lowered or len(lowered) > _MAX_NAME_LENGTH:
        return None
    try:
        return str(ipaddress.IPv4Address(lowered))
    except ValueError:
        pass
    if all(_LABEL.fullmatch(label) for label in lowered.split(".")):
        return lowered
    return None


def canonical_host(name: str) -> str | None:
    """Canonical form of a configured host name or IP address without port, IPv6 with or
    without brackets. ``None`` if the value is none of these (wildcard, port, scheme, path)."""
    if name.startswith("[") and name.endswith("]"):
        return _ipv6(name[1:-1])
    if ":" in name:
        return _ipv6(name)
    return _name(name)


def parse_authority(value: str) -> Authority | None:
    """``host[:port]`` as sent in a ``Host`` header or an origin; IPv6 only in brackets.
    ``None`` if the value is malformed."""
    if value.startswith("["):
        end = value.find("]")
        if end < 0:
            return None
        host = _ipv6(value[1:end])
        rest = value[end + 1 :]
    else:
        name, colon, port = value.partition(":")
        host = _name(name)
        rest = colon + port
    if host is None:
        return None
    if not rest:
        return Authority(host, None)
    digits = rest[1:]
    if rest[0] != ":" or _PORT.fullmatch(digits) is None or not 0 < int(digits) <= 65535:
        return None
    return Authority(host, int(digits))


def host_allowed(host_header: str, allowed: frozenset[str]) -> bool:
    """Is ``host_header`` (any port) one of the ``allowed`` canonical names?"""
    authority = parse_authority(host_header)
    return authority is not None and authority.host in allowed


def origin_allowed(origin: str, allowed: frozenset[str]) -> bool:
    """Is ``origin`` an origin the gateway serves: ``http`` or ``https``, an allowed host, any
    port? ``null`` and anything with credentials, path, query or fragment are not.

    Any port, as for the ``Host`` header: the Vite dev server (another port) proxies to the
    gateway, and a container port can be published under another number. Pages on other local
    ports are kept out by ``Sec-Fetch-Site`` and the CSRF token, not by this check (ADR-023
    AB-2)."""
    scheme, separator, authority = origin.partition("://")
    if separator != "://" or scheme not in _WEB_SCHEMES:
        return False
    parsed = parse_authority(authority)
    return parsed is not None and parsed.host in allowed
