"""Contact recognizers: e-mail and phone numbers (Swiss formats and international ``+CC``).

Swiss grammar after docs/design/recognizers/contact/phone-ch.md (rules E1 to E7). All
patterns have bounded quantifiers only; the scan loop advances by at least one position.
"""

from __future__ import annotations

import re
from typing import Final

from gw_privacy.rules._common import Candidate
from gw_privacy.types import Certainty, EntityType

RECOGNIZER_EMAIL: Final = "rule.email"
RECOGNIZER_PHONE: Final = "rule.phone"

# --------------------------------------------------------------------------------------
# E-mail
# --------------------------------------------------------------------------------------

#: Local part up to 64 characters (no left anchor: an over-long run still yields its last 64
#: characters), domain with up to 8 labels and an alphabetic or punycode top-level domain.
_EMAIL: Final = re.compile(
    r"[\w%+\-][\w.%+\-]{0,63}"
    r"@"
    r"(?:[^\W_][\w\-]{0,62}\.){1,8}"
    r"(?:[^\W\d_]{2,63}|xn--[a-z0-9\-]{1,59})",
    re.IGNORECASE,
)


def find_emails(view: str) -> list[Candidate]:
    if "@" not in view:
        return []
    return [
        Candidate(m.start(), m.end(), EntityType.EMAIL, Certainty.CONFIRMED, RECOGNIZER_EMAIL)
        for m in _EMAIL.finditer(view)
    ]


# --------------------------------------------------------------------------------------
# Phone numbers, Switzerland
# --------------------------------------------------------------------------------------

_D: Final = "[0-9]"
_AREA_SEP: Final = r"(?: ?[/\-] ?|[ .])"
_NAT: Final = r"(?:\(0" + _D + _D + r"\) ?|0" + _D + _D + _AREA_SEP + ")"
_NAT_SPECIAL: Final = "0[89]" + _D + _D + _AREA_SEP
_INTL: Final = r"(?:\+|00)41(?:[ .\-]?\(0\) ?|[ .\-]?0?)"


def _group(index: int) -> tuple[str, str]:
    """A group separator that must repeat identically (named group plus back reference)."""
    return f"(?P<s{index}>[ .\\-])", f"(?P=s{index})"


def _ch_phone_pattern() -> re.Pattern[str]:
    s1, t1 = _group(1)
    s2, t2 = _group(2)
    s3, _ = _group(3)
    s4, t4 = _group(4)
    s5, _ = _group(5)
    s6, t6 = _group(6)
    d = _D
    alternatives = [
        _INTL + d * 2 + _AREA_SEP + d * 3 + s1 + d * 2 + t1 + d * 2,
        _INTL + "[89]" + d * 2 + _AREA_SEP + d * 2 + s2 + d * 2 + t2 + d * 2,
        _INTL + "[89]" + d * 2 + _AREA_SEP + d * 3 + s3 + d * 3,
        _INTL + d * 2 + _AREA_SEP + d * 3 + r"[ .\-]" + d * 4,
        _INTL + d * 2 + _AREA_SEP + d * 7,
        _INTL + "[89]" + d * 2 + _AREA_SEP + d * 6,
        _INTL + d * 9,
        _NAT + d * 3 + s4 + d * 2 + t4 + d * 2,
        _NAT_SPECIAL + d * 2 + s6 + d * 2 + t6 + d * 2,
        _NAT_SPECIAL + d * 3 + s5 + d * 3,
        _NAT + d * 3 + r"[ .\-]" + d * 4,
        _NAT + d * 7,
        _NAT_SPECIAL + d * 6,
        "0" + d * 9,
    ]
    # Left boundary: no word character, "+" or "@"; no "x-", "x/", "x=" glue; no "1." or
    # "1'" (amounts, dates, version numbers).
    left = r"(?<![\w+@])(?<![^\W_][\-_/=])(?<![0-9][,'\N{RIGHT SINGLE QUOTATION MARK}.])"
    return re.compile(left + "(?:" + "|".join(alternatives) + ")")


_CH_PHONE: Final = _ch_phone_pattern()
#: What may follow a number inside a list of numbers: "/", end of sentence, another number.
_RESIDUAL_OK: Final = re.compile(r" ?/|\. | \(?[0-9]{3}")
#: Short trailing group or extension: reported, but as heuristic (rule E7).
_EXTENSION_TAIL: Final = re.compile(r"(?: [0-9]{1,2}|-[0-9]{1,4})(?![0-9])")

#: Numbering plan classes by the first digits of the national significant number.
_GEOGRAPHIC: Final = frozenset(
    {"21", "22", "24", "26", "27", "31", "32", "33", "34", "41", "43", "44", "52", "55", "56"}
    | {"61", "62", "71", "81", "91"}
)
_CORPORATE: Final = frozenset({"51", "58"})
_MOBILE: Final = frozenset({"74", "75", "76", "77", "78", "79"})
_SPECIAL: Final = frozenset({"800", "840", "842", "844", "848", "878", "900", "901", "906"})
_CONTEXT_WINDOW: Final = 32
_LETTERS: Final = "a-zà-ÿ"
_POSITIVE_CONTEXT: Final = re.compile(
    f"(?<![{_LETTERS}])(?:tel|tél|telefon(?:nummer|nr)?|téléphone|telefono|"
    "telephone|phone|natel|handy(?:nummer)?|mobile|mobil(?:nummer|telefon)?|"
    "portable|cellulare|cell|fax|direktwahl|hotline|whatsapp|chiamare|"
    f"anrufen|call)(?![{_LETTERS}])"
)
_NEGATIVE_CONTEXT: Final = re.compile(
    "rechnung|facture|fattura|invoice|artikel|article|articolo|art\\.|item|sku|"
    "bestell|commande|ordine|order|referenz|référence|riferimento|reference|"
    "kunden|client|customer|konto|compte|conto|account|iban|ahv|avs|"
    "dossier|police|vertrag|contrat|contratto|contract|beleg|ticket"
)


def _right_ok(view: str, position: int) -> bool:
    if position >= len(view):
        return True
    following = view[position]
    if following.isalnum() or following in "_@":
        return False
    after = view[position + 1] if position + 1 < len(view) else ""
    if following in "-_/=" and after.isalnum():
        return False
    return not (following in ",'\N{RIGHT SINGLE QUOTATION MARK}" and after.isdigit())


def _national_number(matched: str) -> str | None:
    """The 9-digit national significant number, or None."""
    digits = "".join(char for char in matched if char.isdigit())
    if matched.startswith(("+", "00")):
        digits = digits[4:] if digits.startswith("0041") else digits[2:]
        if len(digits) == 10 and digits[0] == "0":
            digits = digits[1:]
    else:
        digits = digits[1:]
    if len(digits) != 9 or digits[0] == "0":
        return None
    return digits


def _number_class(national: str) -> str:
    if national[:3] in _SPECIAL:
        return "special"
    prefix = national[:2]
    if prefix in _MOBILE or prefix in _GEOGRAPHIC or prefix in _CORPORATE:
        return "known"
    return "unknown"


def _ch_certainty(view: str, start: int, matched: str, tail: bool) -> Certainty | None:
    national = _national_number(matched)
    if national is None:
        return None
    international = matched.startswith(("+", "00"))
    grouped = not matched.lstrip("+").isdigit()
    window = view[max(0, start - _CONTEXT_WINDOW) : start].lower()
    positive = _POSITIVE_CONTEXT.search(window) is not None
    certainty = Certainty.HEURISTIC if tail else Certainty.CONFIRMED
    if _number_class(national) == "unknown":
        if not (international or grouped or positive):
            return None  # E2: ungrouped number with an unknown prefix
        return Certainty.HEURISTIC  # E4
    if not international and not grouped:
        negative = _NEGATIVE_CONTEXT.search(window) is not None
        if negative and not positive:
            return None  # E3: bare ten digits after an invoice, order or account word
    return certainty


def find_ch_phones(view: str) -> list[Candidate]:
    found: list[Candidate] = []
    position = 0
    while True:
        match = _CH_PHONE.search(view, position)
        if match is None:
            return found
        start, end = match.start(), match.end()
        tail = False
        if end < len(view) and _RESIDUAL_OK.match(view, end) is None:
            extension = _EXTENSION_TAIL.match(view, end)
            if extension is not None and _right_ok(view, extension.end()):
                tail = True
            elif not _right_ok(view, end):
                position = start + 1
                continue
        certainty = _ch_certainty(view, start, match.group(), tail)
        if certainty is None:
            position = start + 1
            continue
        found.append(Candidate(start, end, EntityType.PHONE, certainty, RECOGNIZER_PHONE))
        position = end


# --------------------------------------------------------------------------------------
# Phone numbers, international (+CC other than +41)
# --------------------------------------------------------------------------------------

_INTL_PHONE: Final = re.compile(
    r"(?<![\w+@])\+(?!41)[1-9][0-9]{0,2}(?:[ .\-]?\(0\))?"
    r"(?:[ .\-/]?(?:\([0-9]{1,5}\)|[0-9]{1,5})){1,8}+"
)
_INTL_GROUP_END: Final = re.compile(r"[0-9)](?=[ .\-/]|$)")
_E164_MIN_DIGITS: Final = 8
_E164_MAX_DIGITS: Final = 15


def find_international_phones(view: str) -> list[Candidate]:
    """``+CC`` numbers with 8 to 15 digits. A longer run is cut after the last whole group
    that fits; such a cut number is only a heuristic finding."""
    if "+" not in view:
        return []
    found: list[Candidate] = []
    for match in _INTL_PHONE.finditer(view):
        text = match.group()
        end: int | None = None
        digits = 0
        counted = 0
        for group_end in _INTL_GROUP_END.finditer(text):
            digits += sum(char.isdigit() for char in text[counted : group_end.end()])
            counted = group_end.end()
            if digits > _E164_MAX_DIGITS:
                break
            if digits >= _E164_MIN_DIGITS:
                end = match.start() + group_end.end()
        if end is None:
            continue
        cut = end < match.end()
        if not cut and not _right_ok(view, end):
            continue
        certainty = Certainty.HEURISTIC if cut else Certainty.CONFIRMED
        found.append(Candidate(match.start(), end, EntityType.PHONE, certainty, RECOGNIZER_PHONE))
    return found
