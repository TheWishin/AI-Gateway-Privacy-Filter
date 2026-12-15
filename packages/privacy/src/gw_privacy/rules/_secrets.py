"""Secret and token formats with known prefixes, PEM private key blocks and password
assignments. Every value part has a bounded or possessive quantifier."""

from __future__ import annotations

import re
from typing import Final

from gw_privacy.rules._common import Candidate
from gw_privacy.types import Certainty, EntityType

RECOGNIZER_SECRET: Final = "rule.secret"  # noqa: S105 - recognizer id, not a secret

_TOKEN_CHAR: Final = r"[A-Za-z0-9_\-]"  # noqa: S105 - character class, not a token
#: Left boundary for prefixed tokens: not inside a longer identifier.
_LEFT: Final = r"(?<![A-Za-z0-9_\-])"
_RIGHT: Final = r"(?![A-Za-z0-9_\-])"

_PREFIXED: Final = re.compile(
    _LEFT
    + "(?:"
    # Provider API keys (sk-, sk-proj-, sk-ant-..., sk-svcacct-, sk-admin-).
    + r"sk-"
    + _TOKEN_CHAR
    + r"{20,1024}+"
    # GitHub tokens.
    + r"|gh[pousr]_[A-Za-z0-9]{30,255}+"
    + r"|github_pat_[A-Za-z0-9_]{22,255}+"
    # Google API keys.
    + r"|AIza[0-9A-Za-z_\-]{35}"
    # Slack tokens.
    + r"|xox[abprs]-[A-Za-z0-9\-]{10,255}+"
    # Stripe secret and restricted keys.
    + r"|(?:sk|rk)_(?:live|test)_[A-Za-z0-9]{16,255}+"
    # Gateway API keys of this product (gwk_<id>_<random>, also with environment).
    + r"|gwk_[A-Za-z0-9_\-]{30,200}+"
    # JSON Web Tokens: header and payload are base64url JSON objects.
    + r"|eyJ[A-Za-z0-9_\-]{5,4096}+\.eyJ[A-Za-z0-9_\-]{5,8192}+\.[A-Za-z0-9_\-]{0,4096}+"
    + ")"
    + _RIGHT
)
#: AWS access key ids (exact length, upper case).
_AWS: Final = re.compile(r"(?<![A-Za-z0-9])(?:AKIA|ASIA)[A-Z0-9]{16}(?![A-Za-z0-9])")
#: PEM private key blocks: header, body (base64 and header lines such as ``DEK-Info``) and the
#: END line if present. Without an END line the finding still covers the body.
_PEM_LABEL: Final = r"(?:[A-Z0-9]{1,20} ){0,3}PRIVATE KEY(?: BLOCK)?"
_PEM: Final = re.compile(
    r"-----BEGIN " + _PEM_LABEL + r"-----"
    r"(?:[A-Za-z0-9+/=:,\s]|-(?!----)){0,16384}+"
    r"(?:-----END " + _PEM_LABEL + r"-----)?"
)
#: Password and key assignments; the finding covers the value only.
_ASSIGNMENT: Final = re.compile(
    r"(?<![A-Za-z0-9])"
    r"(?:passwor[dt]|passwd|pwd|kennwort|mot de passe|mdp|"
    r"api[_\-]?key|access[_\-]?token|secret[_\-]?key|client[_\-]?secret)"
    r"[ \t]{0,3}[:=][ \t]{0,3}"
    r"(?P<quote>[\"']?)(?P<value>[^\s\"'<>]{6,128}+)",
    re.IGNORECASE,
)


def _strong_value(value: str) -> bool:
    """A value counts when it is not a plain word: it holds a digit or a symbol."""
    return not value.isalpha()


def find_secrets(view: str) -> list[Candidate]:
    found: list[Candidate] = []
    for match in _PREFIXED.finditer(view):
        token = match.group()
        if token.startswith("sk-") and not _looks_random(token[3:]):
            continue
        found.append(_candidate(match.start(), match.end()))
    found.extend(_candidate(m.start(), m.end()) for m in _AWS.finditer(view))
    for match in _PEM.finditer(view):
        start, end = match.span()
        while view[end - 1].isspace():  # the header itself ends with "-----"
            end -= 1
        found.append(_candidate(start, end))
    for match in _ASSIGNMENT.finditer(view):
        value = match.group("value")
        if _strong_value(value):
            found.append(_candidate(match.start("value"), match.end("value")))
    return found


def _looks_random(body: str) -> bool:
    """Separate keys from hyphenated words such as ``sk-learn-...``: a digit is required,
    except for long bodies (random keys without digits are rare but possible)."""
    return any(char.isdigit() for char in body) or len(body) >= 32


def _candidate(start: int, end: int) -> Candidate:
    return Candidate(start, end, EntityType.SECRET, Certainty.CONFIRMED, RECOGNIZER_SECRET)
