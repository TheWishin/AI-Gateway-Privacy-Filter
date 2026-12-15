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
#: Password and key assignments, also with a quoted key (JSON), a marker ("Passwort*",
#: "Passwort (neu)"), a connecting word with or without separator ("Das Passwort lautet: ...",
#: "The password is ...") and a value on the next line after a separator at the end of a line;
#: the finding covers the value only. Password and key words may end a compound or camelCase
#: key (``Initialpasswort``, ``dbPassword``, ``openaiApiKey``); the short words must stand alone
#: (``OLDPWD``, ``maxToken``). Which values count depends on the keyword and the layout, see
#: ``_assignment``.
_ASSIGNMENT: Final = re.compile(
    r"(?:(?P<password>passwor[dt]|passwd|kennwort|passphrase)"
    r"|(?P<key>api[_\-]?key|access[_\-]?token|secret[_\-]?key|client[_\-]?secret)"
    r"|(?<![A-Za-z0-9])(?:(?P<pwd>pwd|mot de passe|mdp)|(?P<short>secret|token|pw)))"
    r"[\"']?(?:\*|[ \t]?\([^()\n]{1,24}\))?"
    r"(?:[ \t]{1,3}(?P<connector>lautet|lauten|ist|is|est)(?![A-Za-z0-9]))?"
    r"(?P<before>[ \t]{0,16})"
    r"(?(connector)(?P<optional>:=|=>|[:=])?|(?P<separator>:=|=>|[:=]))"
    r"(?P<after>[ \t]{0,16})(?P<newline>\r?\n[ \t]{0,16})?"
    r"(?P<quote>[\"']?)(?P<value>[^\s\"'<>]{1,128}+)",
    re.IGNORECASE,
)
#: Longest value; a value that reaches it continues and is never a mask or a word.
_MAX_VALUE: Final = 128
#: Shortest value that counts on its own.
_MIN_VALUE: Final = 6
#: Characters of code rather than of a credential (``token = tokens[i]``, ``secret: Dict[``).
_CODE_CHARS: Final = frozenset("()[]{},;`")
_DIGIT: Final = re.compile(r"\d")
#: A character that is no letter, digit, blank, hyphen, dot or apostrophe ("Sommer!26").
_SYMBOL: Final = re.compile(r"[^\w\s.\-'\u2019]")
#: Sentence punctuation after a value ("API-Key: hinterlegt.").
_TRAILING_PUNCTUATION: Final = ".,;:!?"
#: Punctuation that ends a sentence: the look-ahead after a status word stops there.
_SENTENCE_END: Final = ".!?;"
#: Brackets and quotation marks around a value ("(abgelaufen)", "`********`").
_PAIRS: Final = {
    "(": ")",
    "[": "]",
    "{": "}",
    "\u00ab": "\u00bb",
    "\u201e": "\u201c",
    "\u201c": "\u201d",
    "\u2018": "\u2019",
    "`": "`",
}
_CLOSING: Final = ")]}\u00bb\u201c\u201d\u2019`"
#: Characters of a masked value ("********", "xxxx-xxxx", "\u2022\u2022\u2022\u2022").
_MASK_CHARS: Final = frozenset("*\u2022\u25cf\u00b7#xX_-.=~+")
#: A count or a price after ``token`` ("Max. Token: 128000", "pro Token: 0.000015", "$10.00/1M",
#: "1000-2000"). Bounded, so that a long digit string stays a secret.
_NUMBER: Final = (
    r"(?:[0-9]{1,3}(?:[.,'\u2019][0-9]{3})*(?:[.,][0-9]{1,8})?|[0-9]{1,9}(?:[.,][0-9]{1,8})?)"
)
_CURRENCY: Final = r"(?:[$\u20ac\u00a3]|CHF|USD|EUR|Fr\.)"
_UNIT: Final = r"(?:/(?:1?[KkMm]|Mio\.?|[^\W\d_]{1,12}\.?))"
_QUANTITY: Final = r"[~\u2248]?" + _NUMBER + r"[KkMm]?"
_AMOUNT: Final = re.compile(
    _CURRENCY
    + r"?"
    + _QUANTITY
    + r"(?:[\-\u2013/]"
    + _QUANTITY
    + r")?"
    + _CURRENCY
    + r"?"
    + _UNIT
    + r"?"
)
#: A price with a currency ("$2.99/Monat", "36$/Jahr", "CHF 1'234.50"): no credential.
_PRICE: Final = re.compile(
    r"(?:"
    + _CURRENCY
    + r"[ \t]?"
    + _QUANTITY
    + r"|"
    + _QUANTITY
    + r"[ \t]?"
    + _CURRENCY
    + r")"
    + _UNIT
    + r"?"
)
#: Dates and times are no credentials after a status word ("abgelaufen am 01.12.2026").
_DATE_TIME: Final = re.compile(
    r"\d{1,2}[./]\d{1,2}[./]\d{2,4}|\d{4}-\d{2}-\d{2}(?:[T ]\d{1,2}:\d{2}(?::\d{2})?)?"
    r"|\d{1,2}:\d{2}(?::\d{2})?(?:Uhr|h)?"
)
#: Template values and references instead of a credential: "${DB_PASSWORD}", "{{passwort}}",
#: "[Passwort]", "%DB_PASSWORD%", "$DB_PASSWORD", "YOUR_API_KEY", "your-api-key-here",
#: "dein-schluessel", "process.env.OPENAI_API_KEY", "os.environ.get(".
_PLACEHOLDER: Final = re.compile(
    r"\$\{[^{}\s]{1,100}\}"
    r"|\{\{[ \t]?[\w.\-]{1,60}[ \t]?\}\}"
    r"|\{[A-Za-z_][\w.\-]{0,60}\}"
    r"|\[[A-Za-z\u00c0-\u024f _\-]{1,60}\]"
    r"|%[A-Za-z_]\w{0,60}%"
    r"|\$[A-Z_][A-Z0-9_]{0,60}"
    r"|(?:[A-Z0-9]+_)*(?:API_?KEY|KEY|TOKEN|SECRET|PASSWORD|PASSWORT|PASS|PWD|CREDENTIALS?)"
    r"(?:_[A-Z0-9]+)*"
    r"|(?i:(?:your|my|dein|deine|ihr|ihre|mein|meine)[\-_]?(?:api[\-_]?)?"
    r"(?:key|schl(?:ue|\u00fc)ssel|password|passwort|kennwort|token|secret)(?:[\-_](?:here|hier))?)"
    r"|(?i:(?:api[\-_]?key|key|password|passwort|token|secret|schl(?:ue|\u00fc)ssel)"
    r"[\-_](?:here|hier))"
    r"|(?:os\.environ|os\.getenv|process\.env|import\.meta\.env|System\.getenv|getenv\(|ENV\["
    r"|env\(|Rails\.application\.credentials)\S{0,100}"
)
#: Code after a compound key or after "=>"/":=": member access, a call or index, an identifier
#: that ends a statement ("password.length", "form.value.password;", "os.Getenv(").
_CODE: Final = re.compile(
    r"[A-Za-z_$][\w$]*(?:(?:\.|::|->)[A-Za-z_$][\w$]*)+(?:[(\[].*)?[;,]?"
    r"|[A-Za-z_$][\w$]*(?:(?:\.|::|->)[A-Za-z_$][\w$]*)*[(\[].*"
    r"|[A-Za-z_$][\w$.]*[;,]"
)
#: Validation rules in code ("required|string|min:12").
_RULE_STRING: Final = re.compile(r"[a-z_]+(?::[^|\s]+)?(?:\|[a-z_]+(?::[^|\s]+)?)+")
_RULE_WORDS: Final = frozenset(
    {"required", "string", "min", "max", "confirmed", "email", "nullable", "sometimes", "size"}
)
#: Words joined by hyphens, underscores or dots, without digits ("Header-basiert", ".env-Datei").
_JOINED_WORDS: Final = re.compile(r"\.?[^\W\d_]+(?:[\-_.'\u2019][^\W\d_]+)*")
#: Look-ahead after a status word, mask or short first word on the same line.
_LOOKAHEAD_TOKENS: Final = 6
_LOOKAHEAD_CHARS: Final = 160
_TOKEN: Final = re.compile(r"\S{1,128}+")
#: A symbol in a following token; slashes of paths ("infra/db") do not count.
_TOKEN_SYMBOL: Final = re.compile(r"[^\w\s.\-'\u2019/]")
#: Code in a following token or in the value before it ("() => Promise<void>;").
_CODE_TOKEN: Final = re.compile(r"[()\[\]{}<>;=]")
#: A file path after ``pwd`` (print working directory): "pwd: /home/anna/projekte".
_PATH: Final = re.compile(r"(?:~|[A-Za-z]:)?[/\\][\w.\-/\\]*")
_NON_BLANK_RUN: Final = re.compile(r"\S+")
#: Field delimiters of connection and query strings ("Token=...;Database=app").
_DELIMITER: Final = re.compile(r"[;,&]")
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
        "passwort",
        "password",
        "kennwort",
        "passphrase",
        "erfolgreich",
        "unver\u00e4ndert",
        "unveraendert",
        "entspricht",
        "standard",
        "example",
        "beispiel",
        "lieber",
        "aktiv",
        "inaktiv",
        "erneut",
        "nochmals",
        "zur\u00fccksetzung",
        "zuruecksetzung",
        "successfully",
        "successful",
        "reset",
        "expires",
        "expiring",
        "sample",
        "placeholder",
        "stimmt",
        "ung\u00fcltige",
        "ungueltige",
        "falsche",
        "verwenden",
        "aktuelles",
        "keines",
        "automatisch",
        "zuf\u00e4llig",
        "zufaellig",
        "benutzerdefiniert",
        "niemals",
        "bekannt",
        "mehrere",
        "should",
        "cannot",
        "contains",
        "medium",
        "excellent",
        "retype",
        "mismatch",
        "compromised",
        "breached",
        "leaked",
        "never",
        "choisissez",
        "faible",
        "robuste",
        "s\u00e9curis\u00e9",
        "securise",
        "personnel",
        "erron\u00e9",
        "errone",
        "enregistr\u00e9",
        "enregistre",
        "nouveau",
        "jamais",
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
            position = max(assigned.end(), assignment.end)
    return found


def _assignment(match: re.Match[str]) -> Candidate | None:
    """Decide one assignment. A value with a digit or a symbol is CONFIRMED; a plain word is
    HEURISTIC after a password keyword (people choose words, fail closed). Not reported: masks,
    templates and references ("${DB_PASSWORD}"), prose after a key keyword, and a plain word or
    code where prose or code is likely (compound key, "=>", ":=", "ist", aligned blanks). A status
    word, mask or short word that starts the value does not hide a credential that follows on
    the same line ("Password: changed to Summer2026!"). Trailing sentence punctuation does not
    change the decision; the finding keeps it."""
    view = match.string
    start, end = match.span("value")
    value = match.group("value")
    short = match.group("short")
    if short is not None:
        return _short_assignment(view, short, start, value)
    if len(value) >= _MAX_VALUE:
        return _candidate(start, _run_end(view, end))  # continues: neither mask nor word
    trimmed = value.rstrip(_TRAILING_PUNCTUATION)
    if (
        (match.group("newline") and value.endswith(":"))
        or _PLACEHOLDER.fullmatch(trimmed)
        or _bracketed_placeholder(view, start, value)
    ):
        return None  # a template, or an empty form field followed by the next label
    unwrapped = _unwrap(trimmed)
    core = unwrapped.strip("*_").rstrip(_TRAILING_PUNCTUATION)
    quote = match.group("quote")
    if quote and not view.startswith(quote, end):
        phrase = _quoted_phrase(view, start, end, quote)
        if phrase is not None:
            return phrase
    if _MASK_CHARS.issuperset(unwrapped) or len(core) < _MIN_VALUE or _is_prose(core):
        return None if quote else _following(view, end, value)
    return _value_decision(match, unwrapped, core)


def _short_assignment(view: str, keyword: str, start: int, value: str) -> Candidate | None:
    """Short keywords: the value up to the next field delimiter ("Token=...;Database=app")."""
    head = _DELIMITER.split(value, maxsplit=1)[0]
    core = _unwrap(head.rstrip(_TRAILING_PUNCTUATION)).strip("*_").rstrip(_TRAILING_PUNCTUATION)
    if (
        len(core) < _MIN_VALUE
        or _MASK_CHARS.issuperset(core)
        or _PLACEHOLDER.fullmatch(core)
        or not _short_value_counts(keyword, core)
    ):
        return None
    end = start + len(head)
    return _candidate(start, _run_end(view, end) if len(head) >= _MAX_VALUE else end)


def _value_decision(match: re.Match[str], unwrapped: str, core: str) -> Candidate | None:
    """A value of at least six characters that is no mask, template or status word."""
    view = match.string
    start, end = match.span("value")
    before = view[match.start() - 1] if match.start() > 0 else " "
    compound = before.isalnum() or before in "_.-"
    arrow = (match.group("separator") or match.group("optional")) in (":=", "=>")
    if core.isalpha():
        prose_like = (
            compound
            or arrow
            or (match.group("connector") or "").casefold() in ("ist", "is", "est")
            or len(match.group("before")) > 3
            or len(match.group("after")) > 3
        )
        if match.group("key") is not None or prose_like:
            return None
        return _candidate(start, end, Certainty.HEURISTIC)
    if _not_a_credential(match, unwrapped, core, compound or arrow):
        return None
    return _candidate(start, end)


def _bracketed_placeholder(view: str, start: int, value: str) -> bool:
    """A placeholder with blanks: "[temporaeres Passwort]", "{{ neues Passwort }}"."""
    if value[0] not in "[{" or value.endswith(("]", "}")):
        return False
    stop = view.find("\n", start)
    segment = view[start : min(len(view) if stop == -1 else stop, start + 64)]
    closing = segment.find("]" if value[0] == "[" else "}")
    if closing == -1:
        return False
    return _PLACEHOLDER.fullmatch(segment[: closing + 1]) is not None or (
        segment.startswith("{{") and segment[closing : closing + 2] == "}}"
    )


def _run_end(view: str, position: int) -> int:
    """End of the unbroken run of non-blank characters at ``position``."""
    run = _NON_BLANK_RUN.match(view, position)
    return position if run is None else run.end()


def _not_a_credential(match: re.Match[str], unwrapped: str, core: str, code_context: bool) -> bool:
    """Values with a digit or a symbol that are code, rules, prices, paths or joined words."""
    if code_context and not match.group("quote") and _CODE.fullmatch(unwrapped) is not None:
        return True  # "password.length", "form.value.password;", "os.Getenv("
    if _RULE_STRING.fullmatch(core) is not None and any(
        part.split(":")[0] in _RULE_WORDS for part in core.split("|")
    ):
        return True  # "required|string|min:12"
    if _PRICE.fullmatch(core) is not None:
        return True  # "1Password: $2.99/Monat"
    if match.group("pwd") is not None and _PATH.fullmatch(core) is not None:
        return True  # "pwd: /home/anna/projekte"
    if _DIGIT.search(core) is not None or _JOINED_WORDS.fullmatch(core) is None:
        return False
    # Words joined by hyphens: prose after a key keyword ("Header-basiert"), a compound key
    # ("Einmalpasswort: SMS-TAN") or a connecting word without separator ("Das Passwort ist
    # case-sensitive").
    without_separator = not (match.group("separator") or match.group("optional"))
    return match.group("key") is not None or code_context or without_separator


def _quoted_phrase(view: str, start: int, end: int, quote: str) -> Candidate | None:
    """A quoted value with blanks ('"password": "Correct Horse Battery Staple"'): the whole
    phrase up to the closing quote on the same line. With a digit or a symbol it is CONFIRMED;
    plain words are HEURISTIC if the first word alone would count (at least six letters)."""
    limit = min(len(view), start + _MAX_VALUE)
    close = view.find(quote, end, limit)
    newline = view.find("\n", end, limit)
    if close == -1 or (newline != -1 and newline < close):
        return None
    phrase = view[start:close].rstrip()
    if _PLACEHOLDER.fullmatch(phrase) or _MASK_CHARS.issuperset(phrase.replace(" ", "")):
        return None
    if _DIGIT.search(phrase) is not None or _SYMBOL.search(phrase.rstrip(_TRAILING_PUNCTUATION)):
        return _candidate(start, start + len(phrase))
    if len(view[start:end].rstrip(_TRAILING_PUNCTUATION)) >= _MIN_VALUE:
        return _candidate(start, start + len(phrase), Certainty.HEURISTIC)
    return None


def _following(view: str, position: int, value: str) -> Candidate | None:
    """A credential after a status word, mask or short word on the same line, within a few
    tokens and before the sentence ends ("Passwort: zurueckgesetzt auf Start2026!")."""
    if value[-1] in _SENTENCE_END or _CODE_TOKEN.search(value):
        return None
    stop = view.find("\n", position)
    stop = min(len(view) if stop == -1 else stop, position + _LOOKAHEAD_CHARS)
    for index, token in enumerate(_TOKEN.finditer(view, position, stop)):
        if index == _LOOKAHEAD_TOKENS:
            break
        text = token.group()
        if _credential_like(text):
            return _candidate(token.start(), token.end())
        if text[-1] in _SENTENCE_END:
            break
    return None


def _credential_like(token: str) -> bool:
    """A token with a digit or a symbol that is no date, amount, address, path or template."""
    core = _unwrap(token.strip("\"'").rstrip(_TRAILING_PUNCTUATION)).strip("\"'*_")
    if len(core) < _MIN_VALUE or "@" in core or "://" in core or _CODE_TOKEN.search(core):
        return False
    if _DATE_TIME.fullmatch(core) or _AMOUNT.fullmatch(core) or _PRICE.fullmatch(core):
        return False
    if _PLACEHOLDER.fullmatch(core):
        return False
    return _DIGIT.search(core) is not None or _TOKEN_SYMBOL.search(core) is not None


def _unwrap(value: str) -> str:
    """Remove one pair of brackets or quotation marks around the value, or an unmatched
    closing or opening one ("(abgelaufen)", "`********`", "abgelaufen)")."""
    if len(value) >= 2 and _PAIRS.get(value[0]) == value[-1]:
        return value[1:-1]
    if value and value[-1] in _CLOSING:
        value = value[:-1]
    if value and value[0] in _PAIRS:
        value = value[1:]
    return value


def _is_prose(word: str) -> bool:
    return word.isalpha() and word.casefold() in _PROSE_WORDS


def _short_value_counts(keyword: str, core: str) -> bool:
    """The short keywords are also words and variable names ("PW" is a car in Swiss German,
    ``token = tokens[i]``): their value needs a digit and no code characters, and a count, price
    or range after ``token`` is no secret ("Max. Token: 128000", "$10.00/1M")."""
    if _DIGIT.search(core) is None or not _CODE_CHARS.isdisjoint(core):
        return False
    return not (keyword.casefold() == "token" and _AMOUNT.fullmatch(core))


def _looks_random(body: str) -> bool:
    """Separate keys from hyphenated words such as ``sk-learn-...``: a digit or a long body
    (random keys without digits are rare but possible). Others are HEURISTIC findings."""
    return any(char.isdigit() for char in body) or len(body) >= 32


def _candidate(start: int, end: int, certainty: Certainty = Certainty.CONFIRMED) -> Candidate:
    return Candidate(start, end, EntityType.SECRET, certainty, RECOGNIZER_SECRET)
