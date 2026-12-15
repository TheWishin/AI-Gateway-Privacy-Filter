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


PW_UP = PW.upper()
KW = "Kenn" + "wort"
A_UML = "\N{LATIN SMALL LETTER A WITH DIAERESIS}"
O_UML = "\N{LATIN SMALL LETTER O WITH DIAERESIS}"
E_ACUTE = "\N{LATIN SMALL LETTER E WITH ACUTE}"
RANDOM_VALUE = "Xk7pQ9mZ2aBc" + "DeFgHiJk"
SENDGRID = (
    "S" + "G." + "Xk7pQ9mZ2aBcDeFgHiJkLm" + "." + "Nq4rSt8uVwXyZ1a2B3c4D5e6F7g8H9i0J1k2L3m4N5o"
)
MAPBOX = (
    "sk." + "ey" + "J1IjoiYW5uYW11c3RlciIsImEiOiJjbHgxMjM0NTYifQ" + "." + "Xk7pQ9mZ2aBcDeFgHiJkLm"
)
DISCORD = "MTk4NjIyNDgzNDcxOTI1MjQ4" + "." + "Gx2FMQ" + "." + "ZnCjm1XVW7vRze4b7Cq4se7kKWs"
DJANGO = "k9x2m(7q!w@e#r$t%y^u&i" + "*o-p_a=s+d)f8g"


@pytest.mark.parametrize(
    ("text", "value", "certainty"),
    [
        # Compound, dotted and camelCase keys keep values with a digit or symbol (R3-MC-01).
        ("SENDGRID_API_" + "KEY=" + SENDGRID, SENDGRID, CONFIRMED),
        ("spring.datasource." + PW + "=Max.Muster2026", "Max.Muster2026", CONFIRMED),
        ("MYSQL_ROOT_" + PW_UP + "=Xk7(pQ9!mZ", "Xk7(pQ9!mZ", CONFIRMED),
        ("db_" + PW + ": Max.Muster2026", "Max.Muster2026", CONFIRMED),
        ("Neues Root-" + P_DE + ": Max.Muster2026", "Max.Muster2026", CONFIRMED),
        ("admin-" + PW + ": Ab3$dE(fG!xY", "Ab3$dE(fG!xY", CONFIRMED),
        ("DJANGO_SECRET_" + "KEY=" + DJANGO, DJANGO, CONFIRMED),
        ("MAPBOX_SECRET_" + "KEY=" + MAPBOX, MAPBOX, CONFIRMED),
        ("DISCORD_API_" + "KEY=" + DISCORD, DISCORD, CONFIRMED),
        ("db" + PW.capitalize() + "=Winter.Sonne2026", "Winter.Sonne2026", CONFIRMED),
        # One word or joined words as the only value of a compound key (R3-MC-02).
        ("MAIL_" + PW_UP + "=qwertzuiopasdfgh", "qwertzuiopasdfgh", HEURISTIC),
        ("App-" + P_DE + ": abcd-efgh-ijkl-mnop", "abcd-efgh-ijkl-mnop", CONFIRMED),
        ("APP_" + PW_UP + "=abcd-efgh-ijkl-mnop", "abcd-efgh-ijkl-mnop", CONFIRMED),
        ("DB_" + PW_UP + "=Sonnenblume", "Sonnenblume", HEURISTIC),
        ("POSTGRES_" + PW_UP + ": Sonnenblume", "Sonnenblume", HEURISTIC),
        ('{"db_' + PW + '": "Sonnenblume"}', "Sonnenblume", HEURISTIC),
        ("WLAN-" + P_DE + ": Sonnenblume", "Sonnenblume", HEURISTIC),
        ("E-Mail-" + P_DE + ": Sonnenblume", "Sonnenblume", HEURISTIC),
        ("db." + PW + " = Sonnenblume", "Sonnenblume", HEURISTIC),
        ("WLAN-" + P_DE + ": Kaffee-Pause-Montag", "Kaffee-Pause-Montag", CONFIRMED),
        ("smtp" + PW.capitalize() + "=qwertzuiopasdfgh", "qwertzuiopasdfgh", HEURISTIC),
        ("Initial" + P_DE.lower() + ": Willkommen", "Willkommen", HEURISTIC),
        (
            "wifi" + PW.capitalize() + ": correct-horse-battery-staple",
            "correct-horse-battery-staple",
            CONFIRMED,
        ),
        # "&" belongs to the value unless another field follows (R3-MC-03).
        ("PW: Haus&Garten2026", "Haus&Garten2026", CONFIRMED),
        ("sec" + "ret: Ab3&xY9!kLm", "Ab3&xY9!kLm", CONFIRMED),
        ("to" + "ken=Xk7&pQ9mZ2", "Xk7&pQ9mZ2", CONFIRMED),
        ("client sec" + "ret: Ab3&xY9!kL", "Ab3&xY9!kL", CONFIRMED),
        ("WLAN PW: Sommer&Winter2026", "Sommer&Winter2026", CONFIRMED),
        # Short values with a digit or symbol; decoration counts (R3-MC-05).
        (P_DE + ": Hund1!", "Hund1!", CONFIRMED),
        ("pw: Hund1!", "Hund1!", CONFIRMED),
        ("Das " + P_DE + " lautet: Rot12!", "Rot12!", CONFIRMED),
        (P_DE + ": **4711**", "**4711**", CONFIRMED),
        (P_DE + ": `Haus1!`", "`Haus1!`", CONFIRMED),
        (P_DE + ": 12345!", "12345!", CONFIRMED),
        # One layout signal alone does not make a single word prose (R3-MC-06).
        ("Das " + P_DE + " ist: Sonnenblume", "Sonnenblume", HEURISTIC),
        ("Benutzer:       anna.muster\n" + P_DE + ":       Sonnenblume", "Sonnenblume", HEURISTIC),
        (P_DE + "       : Sonnenblume", "Sonnenblume", HEURISTIC),
        ("Le mot de " + "passe est : soleillevant", "soleillevant", HEURISTIC),
        ("The " + PW + " is: sunflower", "sunflower", HEURISTIC),
        # The default of a shell or compose template is decided as a value (R3-MC-07).
        (
            "POSTGRES_" + PW_UP + ": ${PG_PASS:-Sommer2026!}",
            "${PG_PASS:-Sommer2026!}",
            CONFIRMED,
        ),
        (
            "DB_" + PW_UP + "=${DB_" + PW_UP + "-Xk7pQ9mZ2}",
            "${DB_" + PW_UP + "-Xk7pQ9mZ2}",
            CONFIRMED,
        ),
        # Names with a digit are no template, a price needs a separator or unit (R3-MC-08).
        (P_DE + ": {Sommer2026}", "{Sommer2026}", CONFIRMED),
        (P_DE + ": %Sommer2026%", "%Sommer2026%", CONFIRMED),
        (P_DE + ": {{Sommer2026}}", "{{Sommer2026}}", CONFIRMED),
        (P_DE + ": $ADMIN2026", "$ADMIN2026", CONFIRMED),
        (P_DE + ": ADMIN_PASS_2026", "ADMIN_PASS_2026", CONFIRMED),
        (KW + ": Mein" + P_DE, "Mein" + P_DE, HEURISTIC),
        (P_DE + ": my" + "secret", "my" + "secret", HEURISTIC),
        ("Login: admin, " + P_DE + ": " + PW, PW, HEURISTIC),
        ("api_" + "key: KEY_8F3A9C2D7E1B4A6C", "KEY_8F3A9C2D7E1B4A6C", CONFIRMED),
        ("API-" + "Key: abcd-efgh-ijkl-mnop", "abcd-efgh-ijkl-mnop", CONFIRMED),
        (P_DE + ": 2026CHF", "2026CHF", CONFIRMED),
        (P_DE + ": $1234567", "$1234567", CONFIRMED),
        ("p" + "wd: /Xk7pQ9-2026", "/Xk7pQ9-2026", CONFIRMED),
        (P_DE + ": +=+=+=+= Sommer2026!", "Sommer2026!", CONFIRMED),
        ("to" + "ken: 48151623", "48151623", CONFIRMED),
    ],
)
def test_password_assignment_round3_values(text: str, value: str, certainty: Certainty) -> None:
    only(text, EntityType.SECRET, value, certainty)


def test_password_assignment_in_an_env_file_finds_every_value() -> None:
    text = (
        "APP_ENV=production\nDB_HOST=db.internal\nDB_USER=app\n"
        + ("DB_" + PW_UP + "=Hq8(zT3!vW\n")
        + ("MAIL_" + PW_UP + "=qwertzuiopasdfgh\n")
        + ("SENDGRID_API_" + "KEY=" + SENDGRID + "\n")
    )
    secret = EntityType.SECRET.value
    assert found(text) == [
        (secret, "Hq8(zT3!vW", CONFIRMED.value),
        (secret, "qwertzuiopasdfgh", HEURISTIC.value),
        (secret, SENDGRID, CONFIRMED.value),
    ]


@pytest.mark.parametrize(
    ("text", "value"),
    [
        # A status word does not hide the credential after it (R3-MC-04).
        (P_DE + ": erfolgreich ge" + A_UML + "ndert auf P@ssw0rd2026", "P@ssw0rd2026"),
        (PW.capitalize() + ": successfully changed to Summer@2026", "Summer@2026"),
        (PW.capitalize() + ": reset. New one: Summer2026!", "Summer2026!"),
        (P_DE + ": aktiv, Sommer@2026", "Sommer@2026"),
        (PW.capitalize() + ": reset, temporary one is Xk7=pQ9!", "Xk7=pQ9!"),
        (PW.capitalize() + ": changed to P@ssw0rd2026", "P@ssw0rd2026"),
        (P_DE + ": zur" + U_UML + "ckgesetzt auf Willkommen@2026", "Willkommen@2026"),
        (P_DE + ": zur" + U_UML + "ckgesetzt auf 482913", "482913"),
        (P_DE + ": zur" + U_UML + "ckgesetzt auf 15.03.1985", "15.03.1985"),
        (P_DE + ": zur" + U_UML + "ckgesetzt. Neu: Sommer2026!", "Sommer2026!"),
        (PW.capitalize() + ": temporary P@ss2026!", "P@ss2026!"),
        ("Mot de " + "passe : modifi" + E_ACUTE + " en Soleil@2026", "Soleil@2026"),
        (
            PW.capitalize() + ": changed by the helpdesk team this morning to Summer2026!",
            "Summer2026!",
        ),
        (P_DE + ": ge" + A_UML + "ndert\nSommer2026!", "Sommer2026!"),
        # A credential in brackets, a leet word, a list bullet on the next line.
        (P_DE + ": zur" + U_UML + "ckgesetzt (Sommer2026!)", "(Sommer2026!)"),
        (P_DE + ": ge" + A_UML + "ndert, S3cr3t", "S3cr3t"),
        (P_DE + ":\n- Sommer2026!", "Sommer2026!"),
        (P_DE + ": \N{EN DASH} Sommer2026!", "Sommer2026!"),
    ],
)
def test_credential_after_a_status_word_round3(text: str, value: str) -> None:
    only(text, EntityType.SECRET, value)


@pytest.mark.parametrize(
    ("text", "value"),
    [
        # Bold labels, angle brackets, inline tags (R3-MC-09).
        ("**" + P_DE + "**: Sommer2026!", "Sommer2026!"),
        ("**" + P_DE + ":** Winter2026", "Winter2026"),
        (P_DE + ": <Sommer2026!>", "Sommer2026!"),
        (P_DE + ": <code>Sommer2026!</code>", "Sommer2026!"),
        # App passwords with blanks, plural keywords, camelCase short keywords (R3-MC-09).
        ("Gmail App-" + P_DE + ": abcd efgh ijkl mnop", "abcd efgh ijkl mnop"),
        (PW.capitalize() + "s: Summer2026!, Winter2026!", "Summer2026!,"),
        ("Passw" + O_UML + "rter: Sommer2026!", "Sommer2026!"),
        ("api" + "Token=" + RANDOM_VALUE, RANDOM_VALUE),
        ("jwt" + "Secret: '" + RANDOM_VALUE + "'", RANDOM_VALUE),
        # Line and unit separators that the normalizer keeps (R3-MC-10).
        (P_DE + ":\x1fSommer2026!", "Sommer2026!"),
        (P_DE + ":\x0bSommer2026!", "Sommer2026!"),
        (P_DE + ":\x85Sommer2026!", "Sommer2026!"),
        (P_DE + ":\N{LINE SEPARATOR}Sommer2026!", "Sommer2026!"),
        # A quoted UI text with a credential in it.
        ('"' + PW + '": "Bitte Sommer2026! verwenden"', "Bitte Sommer2026! verwenden"),
    ],
)
def test_password_assignment_round4_layouts(text: str, value: str) -> None:
    only(text, EntityType.SECRET, value)


@pytest.mark.parametrize(
    "value",
    ["gl" + "pat-" + RANDOM_VALUE, "h" + "f_" + "XkpQmZaBcDeFgHiJkLmNoPqRsTuVwXyZaB"],
)
def test_more_token_prefixes(value: str) -> None:
    only("Authorization: Bearer " + value, EntityType.SECRET, value)


@pytest.mark.parametrize(
    "text",
    [
        # The look-ahead: identifiers only after a linking word or label (FP-LOOKAHEAD).
        PW.capitalize() + ": in 1" + PW.capitalize() + " (ask Sarah for access).",
        "Login: ok | " + P_DE + ": ok | Server: web01-prod | Status: gr" + U_UML + "n",
        P_DE + ": zur" + U_UML + "ckgesetzt, Ticket INC0012345",
        PW.capitalize() + ": changed by admin01 on 2026-12-01",
        # "ist" or "is" without separator before prose (FP-CONNECTOR-NO-SEPARATOR).
        "Das " + P_DE + " ist 12-stellig und muss ein Sonderzeichen enthalten.",
        "The " + PW + " is hashed with PBKDF2 and a per-user salt.",
        "The " + PW + " is SHA-256 hashed before it is stored.",
        "Das " + P_DE + " ist in 1" + PW.capitalize() + " gespeichert.",
        "Die PIN ist 6-stellig, das " + P_DE + " ist 12-stellig.",
        "Le mot de "
        + "passe est hach"
        + E_ACUTE
        + " avec SHA-256 avant d'"
        + E_ACUTE
        + "tre enregistr"
        + E_ACUTE
        + ".",
        # A label at the end of a line before prose (FP-NEXTLINE).
        PW.capitalize() + ":\nAvailable from the IT service desk.",
        P_DE + ":\nMitteilung erfolgt telefonisch.",
        P_DE + ":\nAnforderungen siehe Richtlinie IT-SEC-04.",
        PW.capitalize() + ":\nContact the administrator.",
        P_DE + ":\nDasselbe wie f" + U_UML + "r das Intranet.",
        "Mot de "
        + "passe :\nCommuniqu"
        + E_ACUTE
        + " s"
        + E_ACUTE
        + "par"
        + E_ACUTE
        + "ment par SMS.",
        # A marker before a description (FP-MARKER).
        P_DE + " (mind. 12 Zeichen): Buchstaben, Ziffern und Sonderzeichen",
        PW.capitalize() + " (8+ characters): Letters and numbers",
        P_DE + "*: Zeichenfolge aus Buchstaben und Ziffern",
        "Mot de "
        + "passe (confirmation) : Saisissez-le \N{LATIN SMALL LETTER A WITH GRAVE} nouveau",
        P_DE + " (Wiederholung): Eingabe zur Kontrolle",
        P_DE + "*: Gross- und Kleinbuchstaben",
        # Quoted UI texts and validation messages (FP-QUOTED-PHRASE).
        '{"' + PW + '": "Must be at least 12 characters"}',
        "'" + PW + "' => 'The :attribute must be at least 8 characters.',",
        '{"api' + 'Key": "Your API key (starts with s' + 'k-)"}',
        '{"email": "Email address", "' + PW + '": "Please enter your ' + PW + '"}',
        "if (!values." + PW + ") errors." + PW + ' = "Please enter a ' + PW + '";',
        '{"' + PW + '": "Required field"}',
        '"' + PW + '": "Choose a strong ' + PW + '"',
        # Templates in angle brackets, plural keywords before a policy, camelCase code.
        P_DE + ": <" + PW + ">",
        P_DE + ": <hier-einsetzen>",
        "<label>" + P_DE + ': <input type="' + PW + '"></label>',
        PW.capitalize() + "s: hashed with bcrypt",
        "Passw" + O_UML + "rter: 12-stellig, mit Sonderzeichen",
        "max" + "Token: 4096",
        "const csrf" + "Token = getCsrf" + "Token();",
        "jwt" + "Secret: process.env.JWT_" + "SECRET",
        "App " + PW + ": will work only when two-step verification is on",
        # A remark in brackets, a hash, a policy list and a bold glossary label.
        PW.capitalize() + ": reset (see KB#12345)",
        P_DE + ": zur" + U_UML + "ckgesetzt (INC0012345)",
        P_DE + ": ge" + A_UML + "ndert, Commit 3f2a9b7c",
        P_DE + ":\n- 12-stellig\n- mit Sonderzeichen",
        "- **" + P_DE + ":** Geheime Zeichenfolge zur Anmeldung.",
        # Templates in brackets (the pipeline also checks the view without brackets).
        P_DE + ": [tempor" + A_UML + "res " + P_DE + "]",
        KW + ": [Initial" + KW.lower() + "]",
    ],
)
def test_password_assignment_round3_negative(text: str) -> None:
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
