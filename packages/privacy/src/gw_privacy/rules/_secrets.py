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
#: Password and key assignments, also with a quoted key (JSON) and after a connecting word
#: ("Das Passwort lautet: ..."); the finding covers the value only. Password and key words may
#: end a compound or camelCase key (``Initialpasswort``, ``dbPassword``, ``openaiApiKey``); the
#: short words must stand alone (``OLDPWD``, ``maxToken``). Which values count depends on the
#: keyword, see ``_assignment``.
_ASSIGNMENT: Final = re.compile(
    r"(?:(?P<password>passwor[dt]|passwd|kennwort|passphrase)"
    r"|(?P<key>api[_\-]?key|access[_\-]?token|secret[_\-]?key|client[_\-]?secret)"
    r"|(?<![A-Za-z0-9])(?:(?P<pwd>pwd|mot de passe|mdp)|(?P<short>secret|token|pw)))"
    r"[\"']?(?:[ \t]{1,3}(?:lautet|lauten|ist|is|est))?"
    r"[ \t]{0,16}(?::=|=>|[:=])[ \t]{0,16}"
    r"(?P<quote>[\"']?)(?P<value>[^\s\"'<>]{6,128}+)",
    re.IGNORECASE,
)
#: Characters of code rather than of a credential (``token = tokens[i]``, ``secret: Dict[``).
_CODE_CHARS: Final = frozenset("()[]{},;`")
_DIGIT: Final = re.compile(r"\d")
#: Sentence punctuation after a value ("API-Key: hinterlegt.").
_TRAILING_PUNCTUATION: Final = ".,;:!?"
#: A count or a price after ``token`` ("Max. Token: 128000", "pro Token: 0.000015").
_NUMBER: Final = re.compile(r"[0-9]+(?:[.,'’][0-9]+)*")
#: Status and prose words after a password keyword ("Passwort: zurueckgesetzt", "Password:
#: changed"), lower case as compared after ``casefold``. Every other plain word stays a
#: HEURISTIC finding (people choose words as passwords, fail closed).
_PROSE_WORDS: Final = frozenset(
    {
        # German
        "zur\u00fcckgesetzt",
        "zurueckgesetzt",
        "zur\u00fccksetzen",
        "zuruecksetzen",
        "ge\u00e4ndert",
        "geaendert",
        "\u00e4ndern",
        "aendern",
        "abgelaufen",
        "erhalten",
        "vergessen",
        "aktiviert",
        "deaktiviert",
        "mindestens",
        "gesperrt",
        "entsperrt",
        "g\u00fcltig",
        "gueltig",
        "ung\u00fcltig",
        "ungueltig",
        "falsch",
        "korrekt",
        "richtig",
        "erforderlich",
        "notwendig",
        "ben\u00f6tigt",
        "benoetigt",
        "hinterlegt",
        "vorhanden",
        "gesetzt",
        "versendet",
        "verschickt",
        "gesendet",
        "separat",
        "getrennt",
        "ausstehend",
        "unbekannt",
        "beantragt",
        "angefordert",
        "verschl\u00fcsselt",
        "verschluesselt",
        "gespeichert",
        "generiert",
        "erstellt",
        "vergeben",
        "pers\u00f6nlich",
        "persoenlich",
        "tempor\u00e4r",
        "temporaer",
        "eingeben",
        "festlegen",
        "w\u00e4hlen",
        "waehlen",
        "mindestl\u00e4nge",
        "mindestlaenge",
        "anforderungen",
        "richtlinie",
        "sicher",
        "unsicher",
        "schwach",
        "identisch",
        "abweichend",
        "leider",
        "werden",
        "wurden",
        "m\u00fcssen",
        "muessen",
        "sollte",
        "sollten",
        "bereits",
        "korrigiert",
        "angepasst",
        "aktualisiert",
        "erneuert",
        "rotiert",
        "widerrufen",
        "gel\u00f6scht",
        "geloescht",
        "entfernt",
        "fehlend",
        "fehlerhaft",
        "abgelehnt",
        "akzeptiert",
        "best\u00e4tigt",
        "bestaetigt",
        "zugestellt",
        "mitgeteilt",
        "\u00fcbermittelt",
        "uebermittelt",
        "telefonisch",
        "m\u00fcndlich",
        "muendlich",
        "schriftlich",
        "beiliegend",
        "sp\u00e4ter",
        "spaeter",
        "ausgeblendet",
        "verborgen",
        "maskiert",
        "geschw\u00e4rzt",
        "geschwaerzt",
        "optional",
        "pflichtfeld",
        "folgendes",
        "folgende",
        # English
        "changed",
        "expired",
        "required",
        "forgotten",
        "missing",
        "invalid",
        "incorrect",
        "correct",
        "updated",
        "enabled",
        "disabled",
        "locked",
        "unlocked",
        "hashed",
        "encrypted",
        "stored",
        "generated",
        "created",
        "assigned",
        "pending",
        "unknown",
        "provided",
        "received",
        "string",
        "number",
        "boolean",
        "integer",
        "hidden",
        "masked",
        "redacted",
        "protected",
        "minimum",
        "maximum",
        "length",
        "policy",
        "strength",
        "strong",
        "please",
        "change",
        "choose",
        "separately",
        "separate",
        "mandatory",
        "needed",
        "rotated",
        "revoked",
        "deleted",
        "removed",
        "rejected",
        "accepted",
        "confirmed",
        "verified",
        "unchanged",
        "supplied",
        "emailed",
        "shared",
        "secure",
        "insecure",
        "unique",
        "temporary",
        "default",
        # French
        "modifi\u00e9",
        "modifie",
        "oubli\u00e9",
        "oublie",
        "expir\u00e9",
        "expire",
        "requis",
        "obligatoire",
        "r\u00e9initialis\u00e9",
        "reinitialise",
        "invalide",
        "valide",
        "envoy\u00e9",
        "envoye",
        "inconnu",
        "chang\u00e9",
        "masqu\u00e9",
        "chiffr\u00e9",
        "temporaire",
        "longueur",
        "identique",
        "diff\u00e9rent",
        "different",
    }
)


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
    position = 0
    while (assigned := _ASSIGNMENT.search(view, position)) is not None:
        assignment = _assignment(assigned)
        if assignment is None:
            # Resume inside the rejected value: "token=abc;password=..." must not hide the
            # password behind the short keyword (keyword and separator come first, so the
            # position always advances).
            position = assigned.start("value")
        else:
            found.append(assignment)
            position = assigned.end()
    return found


def _assignment(match: re.Match[str]) -> Candidate | None:
    """A value with a digit or a symbol is CONFIRMED. A plain word is HEURISTIC after a password
    keyword (people choose words, fail closed) unless it is a status or prose word, and prose
    after a key keyword ("API-Key: hinterlegt"). Masked values ("********") are no secret.
    Trailing sentence punctuation does not change the decision; the finding keeps it."""
    start, end = match.span("value")
    core = match.group("value").rstrip(_TRAILING_PUNCTUATION)
    if len(set(core.casefold())) <= 1:
        return None  # empty after the punctuation, or masked: "********", "xxxxxxxx"
    short = match.group("short")
    if short is not None:
        return _candidate(start, end) if _short_value_counts(short, core) else None
    if not core.isalpha():
        return _candidate(start, end)
    if match.group("key") is not None or core.casefold() in _PROSE_WORDS:
        return None
    return _candidate(start, end, Certainty.HEURISTIC)


def _short_value_counts(keyword: str, core: str) -> bool:
    """The short keywords are also words and variable names ("PW" is a car in Swiss German,
    ``token = tokens[i]``): their value needs a digit and no code characters, and a number
    after ``token`` is a count or a price ("Max. Token: 128000")."""
    if _DIGIT.search(core) is None or not _CODE_CHARS.isdisjoint(core):
        return False
    return not (keyword.casefold() == "token" and _NUMBER.fullmatch(core))


def _looks_random(body: str) -> bool:
    """Separate keys from hyphenated words such as ``sk-learn-...``: a digit or a long body
    (random keys without digits are rare but possible). Others are HEURISTIC findings."""
    return any(char.isdigit() for char in body) or len(body) >= 32


def _candidate(start: int, end: int, certainty: Certainty = Certainty.CONFIRMED) -> Candidate:
    return Candidate(start, end, EntityType.SECRET, certainty, RECOGNIZER_SECRET)
