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
#: Password and key assignments, also with a quoted key (JSON); the finding covers the value
#: only. Which values count depends on the keyword, see ``_assignment``.
_ASSIGNMENT: Final = re.compile(
    r"(?<![A-Za-z0-9])"
    r"(?:(?P<password>passwor[dt]|passwd|pwd|kennwort|mot de passe|mdp|passphrase)|"
    r"api[_\-]?key|access[_\-]?token|secret[_\-]?key|client[_\-]?secret|"
    r"(?P<short>secret|token|pw))"
    r"[\"']?[ \t]{0,3}[:=][ \t]{0,3}"
    r"(?P<quote>[\"']?)(?P<value>[^\s\"'<>]{6,128}+)",
    re.IGNORECASE,
)
#: Characters of code rather than of a credential (``token = tokens[i]``, ``secret: Dict[``).
_CODE_CHARS: Final = frozenset("()[]{},;`")


def find_secrets(view: str) -> list[Candidate]:
    found: list[Candidate] = []
    for match in _PREFIXED.finditer(view):
        token = match.group()
        certainty = Certainty.CONFIRMED
        if token.startswith("sk-") and not _looks_random(token[3:]):
            certainty = Certainty.HEURISTIC  # fail closed: maybe a hyphenated word
        found.append(_candidate(match.start(), match.end(), certainty))
    found.extend(_candidate(m.start(), m.end()) for m in _AWS.finditer(view))
    for match in _PEM.finditer(view):
        start, end = match.span()
        while view[end - 1].isspace():  # the header itself ends with "-----"
            end -= 1
        found.append(_candidate(start, end))
    for match in _ASSIGNMENT.finditer(view):
        assignment = _assignment(match)
        if assignment is not None:
            found.append(assignment)
    return found


def _assignment(match: re.Match[str]) -> Candidate | None:
    """A value with a digit or a symbol is CONFIRMED. A plain word is HEURISTIC after a password
    keyword (people choose words, fail closed) and prose after a key keyword ("API-Key:
    hinterlegt"). The short keywords are also words and variable names ("PW" is a car in Swiss
    German, ``token = tokens[i]``): their value needs a digit and no code characters."""
    start, end = match.span("value")
    value = match.group("value")
    if match.group("short") is not None:
        core = value.rstrip(".,;:!?")
        if any(char.isdigit() for char in core) and _CODE_CHARS.isdisjoint(core):
            return _candidate(start, end)
        return None
    if not value.isalpha():
        return _candidate(start, end)
    if match.group("password") is not None:
        return _candidate(start, end, Certainty.HEURISTIC)
    return None


def _looks_random(body: str) -> bool:
    """Separate keys from hyphenated words such as ``sk-learn-...``: a digit or a long body
    (random keys without digits are rare but possible). Others are HEURISTIC findings."""
    return any(char.isdigit() for char in body) or len(body) >= 32


def _candidate(start: int, end: int, certainty: Certainty = Certainty.CONFIRMED) -> Candidate:
    return Candidate(start, end, EntityType.SECRET, certainty, RECOGNIZER_SECRET)
