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
    # A body of one repeated character is a placeholder ("sk-xxxx..."), see V4FP-07.
    key = "sk-" + "proj-" + "AbCdEfGhIjKlMnOpQrSt"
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


UUID_VALUE = "7f3a9c2e" + "-41b8-4d2a-9e6f-" + "0c5b8a1d2e3f"
RESET_DE = "zur" + U_UML + "ckgesetzt"
CHANGED_DE = "ge" + A_UML + "ndert"
CHANGED_FR = "a " + E_ACUTE + "t" + E_ACUTE + " chang" + E_ACUTE


@pytest.mark.parametrize(
    ("text", "value"),
    [
        # Brackets and dots in a password are no code (V4MC-01).
        ("DB_" + PW_UP + "=Kq(7vT!m2Zx", "Kq(7vT!m2Zx"),
        ("POSTGRES_" + PW_UP + "=Vb(9#qT2!mWx", "Vb(9#qT2!mWx"),
        ("MYSQL_" + PW_UP + "=Hallo(123)", "Hallo(123)"),
        ("WLAN-" + P_DE + ": Haus(Garten)2026", "Haus(Garten)2026"),
        ("Hier das WLAN-" + P_DE + ": Kaffee(2026) \N{EN DASH} viel Spass!", "Kaffee(2026)"),
        ("ansible_" + PW + ": Kq(7vT!m2Zx", "Kq(7vT!m2Zx"),
        ("docker run -d -e MYSQL_ROOT_" + PW_UP + "=Kq(7vT!m2Zx -p 3306:3306 db", "Kq(7vT!m2Zx"),
        ("spring.datasource." + PW + "=Fussball(1990)", "Fussball(1990)"),
        ("REDIS_" + PW_UP + "=Tr[8wQ!3nLp", "Tr[8wQ!3nLp"),
        (P_DE + " (neu): Sommer(2026)", "Sommer(2026)"),
        ("Mot de " + "passe (WiFi) : Soleil(2026)", "Soleil(2026)"),
        ("Gaeste-WLAN-" + P_DE + ": Kaffee(Pause)", "Kaffee(Pause)"),
        ("spring.datasource." + PW + "=Muster.Mann", "Muster.Mann"),
    ],
)
def test_password_with_brackets_is_no_code(text: str, value: str) -> None:
    only(text, EntityType.SECRET, value)


@pytest.mark.parametrize(
    "text",
    [
        # Calls, indexes and member access after a code key stay code (V4MC-01).
        "'" + PW + "' => Hash::make($request->" + PW + "),",
        "this." + PW + " = form.value." + PW + ";",
        "self." + PW + " = Config." + PW.capitalize(),
        "user." + PW + " = Hash(" + PW.capitalize() + ")",
        "new_" + PW + " = generate_" + PW + "(length=16)",
        "user." + PW + " = make_" + PW + "(form.cleaned_data['" + PW + "'])",
        "admin_" + PW + " = secrets.token_hex(nbytes=16)",
    ],
)
def test_code_with_brackets_stays_code(text: str) -> None:
    assert found(text) == []


@pytest.mark.parametrize(
    ("text", "value"),
    [
        # After "ist"/"is" without separator: adverbs, letters with digits, quotes and an
        # introducing word with a colon (V4MC-02).
        (
            "Hallo Petra, dein " + KW + " ist jetzt Winter#2026, bitte gleich " + A_UML + "ndern.",
            "Winter#2026,",
        ),
        ("Heads-up: the VPN " + PW + " is now Lighthouse#77 until Friday.", "Lighthouse#77"),
        ("fyi prod db " + PW + " is now Tq7#Lm2!Zx9", "Tq7#Lm2!Zx9"),
        ("Das WLAN-" + P_DE + " ist jetzt Kaffee2026!", "Kaffee2026!"),
        ("Das " + P_DE + " ist ab sofort Sommer2026!", "Sommer2026!"),
        ("The root " + PW + " is still Summer2026!", "Summer2026!"),
        (
            "Hi Anna, dein neues "
            + P_DE
            + " ist Start2026 \N{EN DASH} bitte beim ersten Login "
            + A_UML
            + "ndern.",
            "Start2026",
        ),
        ("Your new " + PW + " is Welcome2026", "Welcome2026"),
        ("Votre nouveau mot de " + "passe est Soleil2026", "Soleil2026"),
        ("my " + PW + " is hunter22", "hunter22"),
        ("The " + PW + ' is "Summer2026"', "Summer2026"),
        ("Das neue " + P_DE + " ist folgendes: Sommer2026!", "Sommer2026!"),
        ("Your Wi-Fi " + PW + " is now: Harbour2026", "Harbour2026"),
        (
            "e-mail: 'Your temporary "
            + PW
            + " is Welcome2026 and must be changed at first login.'",
            "Welcome2026",
        ),
        # Hexadecimal and UUID secrets after a short keyword stay findings (V4FP-03).
        ("Das To" + "ken ist " + UUID_VALUE, UUID_VALUE),
        ("Das Sec" + "ret ist " + HEX_VALUE, HEX_VALUE),
    ],
)
def test_password_after_ist_or_is(text: str, value: str) -> None:
    only(text, EntityType.SECRET, value)


@pytest.mark.parametrize(
    "text",
    [
        # Prose after "ist"/"is" (V4MC-02).
        "Das " + P_DE + " ist falsch.",
        "Das " + P_DE + " ist jetzt " + CHANGED_DE + ".",
        "Das " + P_DE + " ist 12-stellig.",
        "Das " + P_DE + " ist SHA256 gehasht.",
        "The " + PW + " is now required.",
        "The " + PW + " is still valid until 2026.",
        "The " + PW + " is now 2FA protected.",
        "Das Problem mit dem " + P_DE + " ist folgendes: es l" + A_UML + "uft nach 90 Tagen ab.",
        "The " + PW + " is Office365 compatible.",
    ],
)
def test_prose_after_ist_or_is(text: str) -> None:
    assert found(text) == []


@pytest.mark.parametrize(
    "text",
    [
        # Technical adjectives and hash names after a short keyword (V4FP-03).
        "Das Token ist Base64-kodiert. Ist es damit verschl" + U_UML + "sselt?",
        "Das Secret ist 32-stellig und wird nur einmal angezeigt \N{EN DASH} wo speichere ich es?",
        "Erkl" + A_UML + "re: Das ID-Token ist RS256-signiert, das Access-Token ist opak.",
        "The access token is RS256-signed and expires after 15 minutes.",
        "The webhook secret is 32-byte random and must be kept server-side.",
        "The session token is HMAC-SHA256 signed and rotated on every login.",
        "The secret is 256bit long.",
    ],
)
def test_technical_term_after_a_short_keyword(text: str) -> None:
    assert found(text) == []


@pytest.mark.parametrize(
    ("text", "value"),
    [
        # A short verb or particle before the credential starts the look-ahead (V4MC-03).
        (PW.capitalize() + ": was reset to Summer2026! by the service desk", "Summer2026!"),
        (P_DE + ": wurde " + RESET_DE + " auf Sommer2026!", "Sommer2026!"),
        (KW + ": wurde " + CHANGED_DE + " auf Winter#2026", "Winter#2026"),
        (PW.capitalize() + ": set to Summer2026!", "Summer2026!"),
        (PW.capitalize() + ": has been changed to Summer2026!", "Summer2026!"),
        ("Mot de " + "passe : " + CHANGED_FR + " en Soleil2026!", "Soleil2026!"),
        (P_DE + ": ab sofort Sommer2026!", "Sommer2026!"),
        (P_DE + ": " + RESET_DE + " (neu: Sommer2026!)", "Sommer2026!)"),
        (PW.capitalize() + ": reset (temp: Summer2026!)", "Summer2026!)"),
        (PW.capitalize() + ": reset, now Summer2026", "Summer2026"),
        (P_DE + ": ist jetzt Sommer2026!", "Sommer2026!"),
        (P_DE + ": neu gesetzt: Sommer2026!", "Sommer2026!"),
        (KW + ": " + RESET_DE + ", Initial" + KW.lower() + " Start2026", "Start2026"),
        (PW.capitalize() + ": reset \N{EN DASH} temporary " + PW + " Welcome2026", "Welcome2026"),
    ],
)
def test_credential_after_a_short_verb(text: str, value: str) -> None:
    only(text, EntityType.SECRET, value)


@pytest.mark.parametrize(
    ("text", "value"),
    [
        # Another short word before the credential starts the look-ahead too (V4FP-01).
        (P_DE + ": von der IT auf Winter2026! " + RESET_DE, "Winter2026!"),
        (PW.capitalize() + ": was reset to Winter2026 by IT", "Winter2026"),
        (PW.capitalize() + ": has been set to Winter2026", "Winter2026"),
        (P_DE + ": wurde auf Winter2026 " + RESET_DE, "Winter2026"),
        (P_DE + ": von der IT auf Xk7pQ9mZ " + RESET_DE, "Xk7pQ9mZ"),
        ("Mot de " + "passe : par le support chang" + E_ACUTE + " en Hiver2026", "Hiver2026"),
        (PW.capitalize() + ": reset for jdoe to Winter2026", "Winter2026"),
    ],
)
def test_credential_after_a_short_word(text: str, value: str) -> None:
    only(text, EntityType.SECRET, value)


@pytest.mark.parametrize(
    "text",
    [
        # A short word before prose, code or a date stays prose (V4MC-03, V4FP-01).
        P_DE + ": wurde " + RESET_DE + ", bitte neu anmelden.",
        PW.capitalize() + ": was reset by the service desk (ticket INC0012345).",
        P_DE + ": von Anna am 03.12.2026 per Telefon mitgeteilt",
        PW.capitalize() + ": per f(x)=a2b+c3",
    ],
)
def test_short_word_before_prose(text: str) -> None:
    assert found(text) == []


@pytest.mark.parametrize(
    "text",
    [
        # A word before the arguments of a command and in aligned files (V4MC-04).
        "PG" + PW_UP + "=Kaffeetasse psql -h db.internal -U shop shop_prod",
        "docker run -d --name shop-db -e POSTGRES_" + PW_UP + "=Kaffeetasse postgres:16",
        "MYSQL_PWD=Kaffeetasse mysqldump -u root shop > shop.sql",
        "mysql -h db.internal -u root --" + PW + "=Kaffeetasse shop",
        "wget --user=deploy --" + PW + "=Kaffeetasse https://files.example.com/release.tar.gz",
        "env DB_" + PW_UP + "=Kaffeetasse python manage.py migrate",
        "REDIS_" + PW_UP + "=Kaffeetasse redis-cli -h cache.internal ping",
        "db_" + PW + '         = "Kaffeetasse"',
        "db_" + PW + ":     Kaffeetasse",
        "Das WLAN-" + P_DE + " ist: Kaffeetasse",
    ],
)
def test_password_word_before_command_arguments(text: str) -> None:
    only(text, EntityType.SECRET, "Kaffeetasse", HEURISTIC)


@pytest.mark.parametrize(
    "text",
    [
        # A description that ends with a password word and a connecting word before more words
        # stay prose (V4MC-04).
        "DB_" + PW_UP + "     = Datenbank" + P_DE.lower() + " (Pflicht)",
        "Ein gutes " + P_DE + " ist: einzigartig, lang und zuf" + A_UML + "llig.",
        "A good " + PW + " is: unpredictable. Length matters more than complexity.",
    ],
)
def test_password_word_in_a_description(text: str) -> None:
    assert found(text) == []


@pytest.mark.parametrize(
    "text",
    [
        # An empty value in a template whose next line is the next field (V4FP-02).
        "DB_HOST=localhost\nDB_USER=app\nDB_" + PW_UP + "=\nDB_PORT=5432",
        "APP_API_" + "KEY=\nAPP_MODEL=small",
        "[smtp]\nhost = smtp.example.com\n" + PW + " =\nusername = noreply",
        "app.admin." + PW + "=\napp.admin.user=admin",
    ],
)
def test_empty_template_value_before_the_next_field(text: str) -> None:
    assert found(text) == []


def test_credential_on_the_line_after_an_empty_value_stays_a_finding() -> None:
    only("DB_" + PW_UP + "=\nSommer2026!", EntityType.SECRET, "Sommer2026!")


@pytest.mark.parametrize(
    "text",
    [
        # Users, hosts, paths, times, tickets, devices and lengths after a status word
        # (V4FP-04).
        PW.capitalize() + ": reset for CONTOSO\\jsmith2 after lockout, see INC0044321.",
        P_DE + ": " + RESET_DE + " f" + U_UML + "r CORP\\amuster2 \N{EN DASH} bitte Mail.",
        P_DE + ": " + CHANGED_DE + ", Dienst auf srv-app07:8443 neu gestartet",
        PW.capitalize() + ": expired at 2026-12-01T08:00:00Z, user notified",
        PW.capitalize() + ": reset per ticket #SR-20261215-0042, user notified.",
        "WLAN-" + P_DE + ": " + CHANGED_DE + ", MAC 3C:22:FB:1A:9E:07 freigegeben",
        PW.capitalize() + ": now 14-character minimum, no forced expiry.",
        PW.capitalize() + ": reset by helpdesk, target=CORP\\jdoe2",
        P_DE + ": " + RESET_DE + ", Ticket INC0109876 #prio2",
    ],
)
def test_identifier_after_a_status_word(text: str) -> None:
    assert found(text) == []


@pytest.mark.parametrize(
    "text",
    [
        # A rule or request later in a quoted UI text (V4FP-05).
        "errors." + PW + " = 'Zu kurz \N{EN DASH} mindestens 12 Zeichen';",
        '{"' + PW + '": "Too short (min. 12 characters)"}',
        "errors." + PW + " = 'Needs 12+ characters';",
        '{"' + PW + '": "Nur 8 bis 64 Zeichen erlaubt"}',
        "errors." + PW + " = 'Requires 1 uppercase letter and 1 number';",
    ],
)
def test_validation_message_with_a_later_rule_word(text: str) -> None:
    assert found(text) == []


def test_quoted_passphrase_with_common_words_stays_a_finding() -> None:
    # Common words of a passphrase are no UI words (V4FP-05).
    only(
        '{"' + PW + '": "Meet me at the station 2026"}',
        EntityType.SECRET,
        "Meet me at the station 2026",
    )


@pytest.mark.parametrize(
    "text",
    [
        # Pagination cursors and secret object names before camelCase Token/Secret (V4FP-06).
        '{\n  "kind": "example#listResponse",\n  "nextPage' + 'Token": "CA8QAA",\n  "items": []\n}',
        '{"Next' + 'Token": "ey' + 'J2ZXJzaW9uIjoyLCJ0b2tlbiI6IkFRSUNBSGg5OXEifQ"}',
        '"nextSync' + 'Token": "CPDAlvWDx70CEPDAlvWDx70CGAU="',
        '{"continuation' + 'Token": "4:1:2:3"}',
        "existing" + "Secret: app-db-secret-v2",
    ],
)
def test_pagination_cursor_and_secret_name(text: str) -> None:
    assert found(text) == []


def test_camel_case_token_after_a_cursor_stays_a_finding() -> None:
    text = '{"nextPage' + 'Token": "x", "access' + 'Token": "' + RANDOM_VALUE + '"}'
    only(text, EntityType.SECRET, RANDOM_VALUE)


@pytest.mark.parametrize(
    "text",
    [
        # Placeholders of setup guides: one repeated character after the prefix (V4FP-07).
        "export GITLAB_" + "TOKEN=" + "gl" + "pat-" + "x" * 20 + "   # durch dein eigenes Token",
        "huggingface-cli login --token " + "h" + "f_" + "x" * 34,
        'curl -H "PRIVATE-TOKEN: ' + "gl" + "pat-" + "X" * 20 + '" https://gitlab.example.com',
        "APP_API_" + "KEY=" + "s" + "k-" + "x" * 24,
        "s" + "k-" + "proj-" + "x" * 40,
    ],
)
def test_sample_token_of_a_setup_guide(text: str) -> None:
    assert found(text) == []


def test_prefixed_token_with_different_characters_stays_a_finding() -> None:
    value = "gl" + "pat-" + "abcdefghijklmnopqrst"
    only("Tokens look like " + value, EntityType.SECRET, value)


@pytest.mark.parametrize(
    "text",
    [
        # A password word as the translation of a key in a language file (V4FP-08).
        "login.username=Benutzername\nlogin." + PW + "=" + P_DE,
        "de:\n  helpers:\n    label:\n      user:\n        " + PW + ": " + KW,
        "en:\n  sessions:\n    " + PW + ": " + PW.capitalize() + "\n    remember_me: Remember me",
        "en:\n  login:\n    username: Username\n    " + PW + ": " + PW.capitalize(),
    ],
)
def test_label_in_a_language_file(text: str) -> None:
    assert found(text) == []


@pytest.mark.parametrize(
    "text",
    [
        # A weak password next to a user name, or after other text, stays a finding (V4FP-08).
        "user: admin\n" + PW + ": " + PW.capitalize(),
        PW + ": " + PW.capitalize() + "\nusername: root",
        "Login: admin, " + P_DE + ": " + PW.capitalize(),
    ],
)
def test_password_word_in_a_credential_block(text: str) -> None:
    only(text, EntityType.SECRET, PW.capitalize(), HEURISTIC)


@pytest.mark.parametrize(
    "text",
    [
        # A quoted command substitution is no value (V4FP-09).
        "DB_" + PW_UP + '="$(cat /run/secrets/db_' + PW + ')"',
        "export PG" + PW_UP + '="$(vault kv get -field=' + PW + ' secret/db)"',
    ],
)
def test_command_substitution_in_quotes(text: str) -> None:
    assert found(text) == []


def test_backticks_are_no_command_substitution() -> None:
    only(P_DE + ": `Haus1!`", EntityType.SECRET, "`Haus1!`")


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
        # Latin small capitals are folded like homoglyphs
        (
            "Projekt \u1d0b\u1d0f\u029f\u026a\u0299\u0280\u026a startet",
            ("Kolibri",),
            "\u1d0b\u1d0f\u029f\u026a\u0299\u0280\u026a",
        ),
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
