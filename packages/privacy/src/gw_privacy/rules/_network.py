"""IP address recognizer (IPv4 and IPv6, validated with the standard ``ipaddress`` module)."""

from __future__ import annotations

import ipaddress
import re
from typing import Final

from gw_privacy.rules._common import Candidate
from gw_privacy.types import Certainty, EntityType

RECOGNIZER_IP: Final = "rule.ip_address"

_IPV4: Final = re.compile(r"(?<![0-9A-Za-z.])(?:[0-9]{1,3}\.){3}[0-9]{1,3}(?![0-9A-Za-z]|\.[0-9])")
_IPV6: Final = re.compile(
    r"(?<![0-9A-Za-z:.])"
    r"(?=[0-9A-Fa-f]{0,4}:[0-9A-Fa-f]{0,4}:)"
    r"[0-9A-Fa-f:]{2,39}"
    r"(?:(?<=:)(?:[0-9]{1,3}\.){3}[0-9]{1,3})?"
    r"(?![0-9A-Za-z:])"
)
#: Version numbers look like addresses ("Version 1.2.3.4"); a keyword right before wins.
_VERSION_CONTEXT: Final = re.compile(r"(?:version|release|build|v)[ .:]{0,2}$", re.IGNORECASE)


def find_ip_addresses(view: str) -> list[Candidate]:
    found: list[Candidate] = []
    if "." in view:
        for match in _IPV4.finditer(view):
            try:
                address = ipaddress.IPv4Address(match.group())
            except ValueError:
                continue
            if address.is_loopback or address.is_unspecified:
                continue
            window = view[max(0, match.start() - 10) : match.start()]
            if _VERSION_CONTEXT.search(window) is not None:
                continue
            found.append(_candidate(match.start(), match.end()))
    if ":" in view:
        for match in _IPV6.finditer(view):
            try:
                address6 = ipaddress.IPv6Address(match.group())
            except ValueError:
                continue
            if address6.is_loopback or address6.is_unspecified:
                continue
            found.append(_candidate(match.start(), match.end()))
    return found


def _candidate(start: int, end: int) -> Candidate:
    return Candidate(start, end, EntityType.IP_ADDRESS, Certainty.CONFIRMED, RECOGNIZER_IP)
