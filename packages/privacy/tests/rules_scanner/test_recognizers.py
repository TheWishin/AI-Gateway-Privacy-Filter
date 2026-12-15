"""Positive, negative and boundary cases per recognizer. Synthetic values only."""

from __future__ import annotations

import pytest
from gw_privacy.rules import scan
from gw_privacy.types import Certainty, EntityType, Source

from ._support import (
    ahv,
    ahv_dotted,
    aws_key_id,
    broken_iban,
    flip_last_digit,
    gateway_key,
    github_token,
    grouped,
    iban,
    jwt,
    luhn,
    pem_block,
    provider_key,
)

CONFIRMED = Certainty.CONFIRMED
HEURISTIC = Certainty.HEURISTIC

CH_IBAN = iban("CH", "00762011623852957")
DE_IBAN = iban("DE", "370400440532013000")
AHV = ahv("123456789")
VISA = luhn("411111111111111")
MASTERCARD = luhn("555555555555444")
AMEX = luhn("37828224631000")


def found(text: str, *, custom_terms: tuple[str, ...] = ()) -> list[tuple[str, str, str]]:
    """(entity, matched original text, certainty) of all findings."""
    findings = scan(text, custom_terms=custom_terms)
    assert all(f.source is Source.RULE for f in findings)
    return [(f.entity.value, text[f.start : f.end], f.certainty.value) for f in findings]


def only(text: str, entity: EntityType, value: str, certainty: Certainty = CONFIRMED) -> None:
    assert found(text) == [(entity.value, value, certainty.value)]


# --------------------------------------------------------------------------------------
# E-mail
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "address",
    ["anna.muster@example.com", "info+test@sub.example.org", "a_b-c@example.net", "x@mail.test"],
)
def test_email(address: str) -> None:
    only(f"Bitte an {address} senden.", EntityType.EMAIL, address)


@pytest.mark.parametrize("text", ["anna@", "@example.com", "foo@bar", "a@b.c", "user@localhost"])
def test_email_negative(text: str) -> None:
    assert found(text) == []


# --------------------------------------------------------------------------------------
# Phone
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "number",
    [
        "+41 79 123 45 67",
        "079 123 45 67",
        "0041 79 123 45 67",
        "+41 (0)79 123 45 67",
        "044 123 45 67",
        "0791234567",
        "+41\N{NO-BREAK SPACE}79\N{NO-BREAK SPACE}123\N{NO-BREAK SPACE}45\N{NO-BREAK SPACE}67",
        "+49 30 1234567",
        "+33 1 23 45 67 89",
    ],
)
def test_phone(number: str) -> None:
    only(f"Tel. {number} bitte.", EntityType.PHONE, number)


@pytest.mark.parametrize("text", ["Bestellnummer 12345", "Am 2024-01-15", "079 123", "Seite 12"])
def test_phone_negative(text: str) -> None:
    assert found(text) == []


# --------------------------------------------------------------------------------------
# IBAN
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize("value", [CH_IBAN, grouped(CH_IBAN), DE_IBAN, grouped(DE_IBAN)])
def test_iban_valid_is_confirmed(value: str) -> None:
    only(f"IBAN {value} bitte.", EntityType.IBAN, value)


def test_iban_wrong_check_digits_is_heuristic() -> None:
    value = grouped(broken_iban("CH", "00762011623852957"))
    only(f"IBAN {value} bitte.", EntityType.IBAN, value, HEURISTIC)


def test_iban_lower_case_near_miss_without_context_is_ignored() -> None:
    assert found(broken_iban("CH", "00762011623852957").lower()) == []


@pytest.mark.parametrize("text", ["CHAPTER 12", "Version DE12", "CH-8000 Zuerich"])
def test_iban_negative(text: str) -> None:
    assert found(text) == []


def test_iban_with_hidden_character_maps_back_to_the_whole_original() -> None:
    value = "C\N{ZERO WIDTH SPACE}" + grouped(CH_IBAN)[1:]
    only(f"IBAN {value}", EntityType.IBAN, value)


# --------------------------------------------------------------------------------------
# AHV13
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize("value", [ahv_dotted(AHV), AHV, ahv_dotted(AHV).replace(".", " ")])
def test_ahv_valid_is_confirmed(value: str) -> None:
    only(f"AHV-Nr. {value}.", EntityType.CH_AHV, value)


def test_ahv_wrong_check_digit_is_heuristic() -> None:
    value = ahv_dotted(flip_last_digit(AHV))
    only(f"AHV-Nr. {value}.", EntityType.CH_AHV, value, HEURISTIC)


@pytest.mark.parametrize(
    "text",
    [
        "757.1234.5678.97",  # wrong country prefix
        "Ref 1" + ahv_dotted(AHV),  # part of a longer digit chain
        ahv_dotted(AHV) + ".12",
    ],
)
def test_ahv_negative(text: str) -> None:
    assert [entity for entity, _, _ in found(text)] == []


def test_ahv_with_soft_hyphen_is_found() -> None:
    dotted = ahv_dotted(AHV)
    value = dotted[:6] + "\N{SOFT HYPHEN}" + dotted[6:]
    only(f"AHV {value}", EntityType.CH_AHV, value)


def test_ahv_inside_a_valid_iban_is_not_a_second_finding() -> None:
    value = iban("CH", "0000" + AHV)
    assert found(f"IBAN {value}") == [("IBAN", value, "confirmed")]


# --------------------------------------------------------------------------------------
# Payment cards
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize("value", [VISA, grouped(VISA), MASTERCARD, AMEX, grouped(VISA, 4, "-")])
def test_card_luhn_valid_is_confirmed(value: str) -> None:
    only(f"Karte {value} belasten.", EntityType.PAYMENT_CARD, value)


def test_card_luhn_invalid_with_card_shape_is_heuristic() -> None:
    value = grouped(flip_last_digit(VISA))
    only(f"Karte {value} belasten.", EntityType.PAYMENT_CARD, value, HEURISTIC)


@pytest.mark.parametrize("text", ["Auftrag 1234567890", "Menge 4111", "Datum 2024 01 15"])
def test_card_negative(text: str) -> None:
    assert found(text) == []


# --------------------------------------------------------------------------------------
# Secrets
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "value",
    [provider_key(), github_token(), aws_key_id(), gateway_key(), jwt(), pem_block()],
    ids=["provider-key", "github", "aws", "gateway-key", "jwt", "pem"],
)
def test_secret_formats(value: str) -> None:
    only(f"Schluessel:\n{value}\nEnde", EntityType.SECRET, value)


def test_password_assignment_covers_the_value_only() -> None:
    value = "Hunter2!xyz"
    only("pass" + "word=" + value, EntityType.SECRET, value)


@pytest.mark.parametrize(
    ("text", "value", "certainty"),
    [
        # A plain word after a password keyword is still reported (fail closed).
        ("Pass" + "wort=abcdef", "abcdef", HEURISTIC),
        ("pass" + "word: correcthorse", "correcthorse", HEURISTIC),
        ("Kenn" + "wort: geheimnis", "geheimnis", HEURISTIC),
        ("mot de " + "passe : soleil", "soleil", HEURISTIC),
        ("p" + "wd=hunter", "hunter", HEURISTIC),
        # Short keywords that are also words: a value with a digit and no code characters.
        ("sec" + "ret=abcdef12", "abcdef12", CONFIRMED),
        ("to" + "ken: abc123def", "abc123def", CONFIRMED),
        ("PW: " + "Xy7!qwe", "Xy7!qwe", CONFIRMED),
        # Quoted key as in JSON or YAML.
        ('{"pass' + 'word": "Hunter2!xyz"}', "Hunter2!xyz", CONFIRMED),
    ],
)
def test_password_assignment_variants(text: str, value: str, certainty: Certainty) -> None:
    only(text, EntityType.SECRET, value, certainty)


PW = "pass" + "word"
P_DE = "Pass" + "wort"


@pytest.mark.parametrize(
    ("text", "value"),
    [
        # A rejected short keyword must not swallow the assignment after it (review SEC-1).
        ("login({to" + "ken:null," + PW + ':"S3cr3t!Pass"})', "S3cr3t!Pass"),
        ("connect(to" + "ken=None," + PW + "=S3cr3t!Pass)", "S3cr3t!Pass)"),
        ("to" + "ken=abc;" + PW + "=S3cr3t!Pass", "S3cr3t!Pass"),
        ("Server=db;to" + "ken=;P" + "wd=S3cr3t!Pass;", "S3cr3t!Pass;"),
        ("sec" + "ret=(none),Kenn" + "wort=S3cr3t!Pass", "S3cr3t!Pass"),
        ("pw=[]," + P_DE + "=S3cr3t!Pass", "S3cr3t!Pass"),
        ("to" + "ken=x;api_" + "key=S3cr3t!Pass", "S3cr3t!Pass"),
        ("pw=(),client_" + "secret=S3cr3t!Pass", "S3cr3t!Pass"),
    ],
)
def test_assignment_after_a_rejected_short_keyword_is_found(text: str, value: str) -> None:
    only(text, EntityType.SECRET, value)


@pytest.mark.parametrize(
    ("text", "value", "certainty"),
    [
        # Compound and camelCase keys ending in a password or key word (review SEC-4, FN-1).
        ("Initial" + PW[:4].lower() + "wort: Start2026!", "Start2026!", CONFIRMED),
        ("Standardkenn" + "wort: Willkommen2026", "Willkommen2026", CONFIRMED),
        ('{"db' + PW.capitalize() + '": "S3cr3t!Pass"}', "S3cr3t!Pass", CONFIRMED),
        ("user" + PW.capitalize() + "=S3cr3t!Pass", "S3cr3t!Pass", CONFIRMED),
        ("openaiApi" + "Key: abc123def456", "abc123def456", CONFIRMED),
        # A connecting word before the colon (review FN-2).
        ("Das " + P_DE + " lautet: Sommer2026!", "Sommer2026!", CONFIRMED),
        ("The " + PW + " is: Summer2026!", "Summer2026!", CONFIRMED),
        # Further separators and aligned blanks (review SEC-5).
        (PW + " := S3cr3t!Pass", "S3cr3t!Pass", CONFIRMED),
        ("'" + PW + "' => 'S3cr3t!Pass'", "S3cr3t!Pass", CONFIRMED),
        (PW + " " * 12 + "= S3cr3t!Pass", "S3cr3t!Pass", CONFIRMED),
        # Trailing punctuation does not turn a word into a symbol value (review FP-3).
        (P_DE + ": Sonnenblume.", "Sonnenblume.", HEURISTIC),
        ("to" + "ken: abc123def.", "abc123def.", CONFIRMED),
    ],
)
def test_password_assignment_layouts(text: str, value: str, certainty: Certainty) -> None:
    only(text, EntityType.SECRET, value, certainty)


@pytest.mark.parametrize(
    "text",
    [
        # Status and prose words after a password keyword (review FP-1).
        P_DE + ": zur\N{LATIN SMALL LETTER U WITH DIAERESIS}ckgesetzt",
        PW.capitalize() + ": changed",
        P_DE + ": mindestens 12 Zeichen",
        P_DE + ": erhalten Sie separat",
        "Mot de " + "passe : modifi\N{LATIN SMALL LETTER E WITH ACUTE}",
        "Status " + P_DE + ": abgelaufen.",
        '{"' + PW + '": {"type": "string", "minLength": 12}}',
        # Masked values.
        P_DE + ": ********",
        P_DE + ": xxxxxxxx",
        # Counts and prices after "Token" (review FP-2).
        "Max. To" + "ken: 128000",
        "Kosten pro To" + "ken: 0.000015 USD",
        "Input-To" + "ken: 1500, Output-To" + "ken: 200000",
        "To" + "ken = 128'000",
        # Short words inside identifiers.
        "maxTo" + "ken: 2048",
        "OLDP" + "WD=/home/user/projekt",
        # Prose after a key keyword, also with a full stop (review FP-3).
        "API-" + "Key: hinterlegt.",
        "Client-" + "Secret: rotiert.",
        "Status Access-" + "Token: abgelaufen!",
    ],
)
def test_password_assignment_negative(text: str) -> None:
    assert found(text) == []


def test_provider_key_without_digit_is_heuristic() -> None:
    key = "sk-" + "proj-" + "A" * 20
    assert found(f"{key} {'B' * 20}") == [("SECRET", key, "heuristic")]


@pytest.mark.parametrize(
    "text",
    [
        "PW: Toyota Corolla, Jahrgang 2019",  # "PW" is also a car (Personenwagen)
        "Das To" + "ken: Eintrittskarte",
        "To" + "ken = maximale Folge von Buchstaben",
        "API-" + "Key: hinterlegt",
        "to" + "ken = tokens[0]",
        "sec" + "ret: Annotated[str, Field(min_length=8)]",
        "to" + "ken = match.group()",
        "TO" + 'KEN = "TOKEN"',
        "sk-learn ist eine Bibliothek",
        "Die Taste sk-1 und die Variable gwk_x",
    ],
)
def test_secret_negative(text: str) -> None:
    assert found(text) == []


HEX_VALUE = "a8f5f167" + "f44f4964e6c998dee827110c"
U_UML = "\N{LATIN SMALL LETTER U WITH DIAERESIS}"
GUILLEMET_OPEN = "\N{LEFT-POINTING DOUBLE ANGLE QUOTATION MARK}"
GUILLEMET_CLOSE = "\N{RIGHT-POINTING DOUBLE ANGLE QUOTATION MARK}"


@pytest.mark.parametrize(
    ("text", "value"),
    [
        # A status word, mask or short word does not hide the credential after it (SEC-D103-01).
        (PW.capitalize() + ": changed to Summer2026!", "Summer2026!"),
        (P_DE + ": zur" + U_UML + "ckgesetzt auf Start2026!", "Start2026!"),
        (P_DE + ": folgendes: Sommer2026!", "Sommer2026!"),
        (
            "Mot de " + "passe : modifi\N{LATIN SMALL LETTER E WITH ACUTE} en Soleil2026!",
            "Soleil2026!",
        ),
        (P_DE + ": xxxxxxxx Sommer2026!", "Sommer2026!"),
        (P_DE + ": neu Sommer2026!", "Sommer2026!"),
        (PW.capitalize() + ": please use Summer2026!", "Summer2026!"),
    ],
)
def test_credential_after_a_status_word_is_found(text: str, value: str) -> None:
    only(text, EntityType.SECRET, value)


@pytest.mark.parametrize(
    ("text", "value", "certainty"),
    [
        # A quoted value with blanks is one value (SEC-D103-01, SEC-D103-06).
        (
            '{"' + PW + '": "Correct Horse Battery Staple"}',
            "Correct Horse Battery Staple",
            HEURISTIC,
        ),
        ('{"' + PW + '": "my pass 2026!"}', "my pass 2026!", CONFIRMED),
        (P_DE + ': "Ich bin 42!"', "Ich bin 42!", CONFIRMED),
        # Only mask characters make a mask (SEC-D103-02).
        (P_DE + ": 111111", "111111", CONFIRMED),
        (P_DE + ": aaaaaa", "aaaaaa", HEURISTIC),
        (P_DE + ": " + "x" * 128 + "Sommer2026!", "x" * 128 + "Sommer2026!", CONFIRMED),
        # A long digit string after "token" is no count (SEC-D103-03).
        ("to" + "ken: 84726193847561938475", "84726193847561938475", CONFIRMED),
        ("X-Auth-To" + "ken: 4815162342481516234248", "4815162342481516234248", CONFIRMED),
        # Without a colon, with a marker, on the next line (SEC-D103-04).
        ("Das " + P_DE + " lautet Sommer2026!", "Sommer2026!", CONFIRMED),
        ("The " + PW + " is Summer2026!", "Summer2026!", CONFIRMED),
        (
            "Dein neues Kenn"
            + "wort ist Start2026! Bitte sofort "
            + "\N{LATIN SMALL LETTER A WITH DIAERESIS}ndern.",
            "Start2026!",
            CONFIRMED,
        ),
        (P_DE + " (neu): Sommer2026!", "Sommer2026!", CONFIRMED),
        (P_DE + "*: Sommer2026!", "Sommer2026!", CONFIRMED),
        ("Benutzer: anna\n" + P_DE + ":\nSommer2026!", "Sommer2026!", CONFIRMED),
        ("Das " + P_DE + " lautet Sonnenblume", "Sonnenblume", HEURISTIC),
        # Short keywords in connection strings end at the field delimiter (SEC-D103-05).
        ("Server=db;To" + "ken=" + HEX_VALUE + ";Database=app", HEX_VALUE, CONFIRMED),
        ("Server=db;Sec" + "ret=S3cr3t!Pass;Database=app", "S3cr3t!Pass", CONFIRMED),
        ("to" + "ken=" + HEX_VALUE + ",user=anna", HEX_VALUE, CONFIRMED),
    ],
)
def test_password_assignment_recheck_layouts(text: str, value: str, certainty: Certainty) -> None:
    only(text, EntityType.SECRET, value, certainty)


@pytest.mark.parametrize(
    "text",
    [
        # Compound keys before prose or code (FP-1).
        "1" + PW.capitalize() + ": Benutzerfreundlich, gute Teamverwaltung",
        "Master" + P_DE.lower() + ": Zentrales " + P_DE + ", das den Tresor sch" + U_UML + "tzt.",
        "Initial"
        + P_DE.lower()
        + ": \N{LATIN CAPITAL LETTER U WITH DIAERESIS}bergabe am ersten Arbeitstag",
        "Einmal" + P_DE.lower() + ": SMS-TAN oder Authenticator-App",
        "admin" + PW.capitalize() + ": generated-on-first-start",
        "const isValid" + PW.capitalize() + " = " + PW + ".length >= 8;",
        "this.user" + PW.capitalize() + " = form.value." + PW + ";",
        "const openaiApi" + "Key = process.env.OPENAI_API_" + "KEY;",
        "root" + PW.capitalize() + ": siehe Vault-Eintrag infra/db",
        "refreshAccess" + "Token: () => Promise<void>;",
        "1" + PW.capitalize() + ": $2.99/Monat",
        # A plain word after "ist" or aligned blanks is prose (FP-2).
        "Ein starkes " + P_DE + " ist: einzigartig und lang",
        "Ein starkes "
        + P_DE
        + " ist: **lang**, **einzigartig** und **zuf\N{LATIN SMALL LETTER A WITH DIAERESIS}llig**.",
        "Initial" + P_DE.lower() + "     :     Personalnummer",
        # Code after "=>" and ":=" (FP-3).
        "'" + PW + "' => 'required|string|min:12|confirmed',",
        PW + " => " + PW + ".length",
        PW + ' := os.Getenv("DB_' + 'PASS")',
        "'" + PW + "' => Hash::make($request->" + PW + "),",
        # Masks inside delimiters (FP-4).
        P_DE + ": `********`",
        P_DE + ": [********]",
        P_DE + ": " + GUILLEMET_OPEN + "********" + GUILLEMET_CLOSE,
        "API-" + "Key: ****-****-****",
        "Kenn" + "wort: ======",
        # Templates and references instead of a value (FP-6).
        P_DE + ": [" + P_DE + "]",
        P_DE + ": {{" + P_DE.lower() + "}}",
        PW + ": ${DB_" + "PASSWORD}",
        "OPENAI_API_" + "KEY=your-api-" + "key-here",
        "api_" + 'key = "YOUR_API_' + 'KEY"',
        "export ANTHROPIC_API_" + 'KEY="dein-schluessel"',
        "SECRET_" + "KEY = os.environ.get('DJANGO_SECRET_" + "KEY')",
        # Counts, prices and ranges after "token" (FP-7).
        "Output-To" + "ken: $10.00/1M",
        "To" + "ken: 128k/200k",
        "Pro To" + "ken: ~0.002 Rappen",
        # The look-ahead stops at dates, the end of the sentence and the end of the line.
        P_DE + ": abgelaufen am 01.12.2026",
        P_DE + ": zur" + U_UML + "ckgesetzt. Ticket INC0012345 ist erledigt.",
        P_DE + ": ge\N{LATIN SMALL LETTER A WITH DIAERESIS}ndert\nINC0012345",
        "PW: VW Golf 2019er",
        # A connecting word without separator before prose.
        "Das " + P_DE + " ist abgelaufen",
        "The " + PW + " is case-sensitive",
        "Das " + P_DE + " ist mindestens 12 Zeichen lang",
        # An empty form field, a path after pwd.
        "Benutzername:\n" + P_DE + ":\nE-Mail:",
        "p" + "wd: /home/anna/projekte",
        # A quoted phrase with a short first word stays prose.
        '{"' + PW + '": "Bitte geben Sie es erneut ein"}',
    ],
)
def test_password_assignment_recheck_negative(text: str) -> None:
    assert found(text) == []


# --------------------------------------------------------------------------------------
# IP addresses
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize("value", ["192.0.2.17", "10.0.0.1", "2001:db8::1", "2001:db8:0:0:0:0:2:1"])
def test_ip_address(value: str) -> None:
    only(f"Server {value} antwortet nicht.", EntityType.IP_ADDRESS, value)


@pytest.mark.parametrize(
    "text",
    [
        "198.51.100.300",
        "version 1.2.3.4",
        "v1.2.3.4",
        "127.0.0.1",
        "::1",
        "12:30:45",
        "0.0.0.0",  # noqa: S104 - scanner input, not a bind address
    ],
)
def test_ip_address_negative(text: str) -> None:
    assert found(text) == []


# --------------------------------------------------------------------------------------
# Confidentiality markers and tenant terms
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("STRENG VERTRAULICH: Entwurf", "STRENG VERTRAULICH"),
        ("[VERTRAULICH] Entwurf", "VERTRAULICH"),
        ("Betreff: Vertraulich - Budget", "Vertraulich"),
        ("CONFIDENTIAL", "CONFIDENTIAL"),
        ("Nur für den internen Gebrauch", "Nur für den internen Gebrauch"),
        # Homoglyph (Cyrillic IE) and fullwidth letters are folded before matching.
        (
            "V\N{CYRILLIC CAPITAL LETTER IE}RTRAULICH: Entwurf",
            "V\N{CYRILLIC CAPITAL LETTER IE}RTRAULICH",
        ),
        (
            "".join(chr(0xFF21 + ord(c) - ord("A")) for c in "VERTRAULICH") + ": x",
            "".join(chr(0xFF21 + ord(c) - ord("A")) for c in "VERTRAULICH"),
        ),
    ],
)
def test_confidentiality_marker(text: str, value: str) -> None:
    only(text, EntityType.CONFIDENTIAL, value)
    assert scan(text)[0].recognizer == "rule.confidential_marker"


@pytest.mark.parametrize(
    "text", ["Wir haben Vertrauen in das Team.", "Das ist vertraulich zu behandeln."]
)
def test_confidentiality_marker_negative(text: str) -> None:
    assert found(text) == []


@pytest.mark.parametrize(
    ("text", "terms", "value"),
    [
        ("Projekt Kolibri Nord startet", ("kolibri nord",), "Kolibri Nord"),
        ("Projekt Kolibri-Nord startet", ("Kolibri Nord",), "Kolibri-Nord"),
        ("Hashtag #KolibriNord", ("Kolibri Nord",), "KolibriNord"),  # separators optional (M3)
        ("Die Baerenklau Logistik AG", ("Bärenklau Logistik",), "Baerenklau Logistik"),
        ("Kolibri Nord", ("Kolibri", "Kolibri Nord"), "Kolibri Nord"),  # longest wins (M6)
    ],
)
def test_custom_terms(text: str, terms: tuple[str, ...], value: str) -> None:
    findings = scan(text, custom_terms=terms)
    assert [(f.entity, text[f.start : f.end], f.recognizer) for f in findings] == [
        (EntityType.CONFIDENTIAL, value, "rule.custom_term")
    ]


@pytest.mark.parametrize(
    ("text", "terms"),
    [
        ("Die Kolibris fliegen", ("Kolibri",)),  # word bounded
        ("Silberdistelfeld", ("Silberdistel",)),
        ("leer", ("", "  ", "-")),  # empty keys are ignored
    ],
)
def test_custom_terms_negative(text: str, terms: tuple[str, ...]) -> None:
    assert scan(text, custom_terms=terms) == []
