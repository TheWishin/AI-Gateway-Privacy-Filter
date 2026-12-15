"""Helpers for the D1-03 tests: synthetic values with computed check digits and vector files.

Every value is synthetic. Key and token formats are assembled at runtime so that no
contiguous key-like string is stored in the repository.
"""

from __future__ import annotations

import base64
import json
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[4]
DEMO_SCENARIOS = REPO_ROOT / "tests" / "fixtures" / "demo" / "scenarios.json"


def iban(country: str, bban: str) -> str:
    """Compact IBAN with valid MOD-97 check digits."""
    digits = "".join(str(int(char, 36)) for char in bban + country + "00")
    return f"{country}{98 - int(digits) % 97:02d}{bban}"


def broken_iban(country: str, bban: str) -> str:
    """Same shape as ``iban`` but with wrong check digits."""
    valid = iban(country, bban)
    wrong = (int(valid[2:4]) + 1 - 2) % 97 + 2
    return f"{country}{wrong:02d}{bban}"


def grouped(value: str, size: int = 4, separator: str = " ") -> str:
    return separator.join(value[i : i + size] for i in range(0, len(value), size))


def ahv(body: str) -> str:
    """AHV13 ``756`` + nine digits + EAN-13 check digit, compact."""
    digits = "756" + body
    total = sum(int(d) * (3 if i % 2 else 1) for i, d in enumerate(digits))
    return digits + str((10 - total % 10) % 10)


def ahv_dotted(compact: str) -> str:
    return f"{compact[:3]}.{compact[3:7]}.{compact[7:11]}.{compact[11:]}"


def luhn(body: str) -> str:
    """``body`` plus its Luhn check digit."""
    total = 0
    for index, char in enumerate(reversed(body)):
        value = int(char) * (2 if index % 2 == 0 else 1)
        total += value - 9 if value > 9 else value
    return body + str((10 - total % 10) % 10)


def flip_last_digit(value: str) -> str:
    return value[:-1] + str((int(value[-1]) + 1) % 10)


def provider_key() -> str:
    return "sk-" + "proj-" + "Ab3x" * 10


def github_token() -> str:
    return "gh" + "p_" + "aB3dE6gH9" * 4


def aws_key_id() -> str:
    return "AK" + "IA" + "Q3VXZ7RWTJ2MBN4E"


def gateway_key() -> str:
    return "gw" + "k_" + "a1B2c3D4" * 4


def jwt() -> str:
    def part(data: bytes) -> str:
        return base64.urlsafe_b64encode(data).decode().rstrip("=")

    header = part(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    payload = part(json.dumps({"sub": "anna.muster", "iat": 1700000000}).encode())
    return f"{header}.{payload}.{part(bytes(range(32)))}"


def pem_block() -> str:
    label = "PRIVATE" + " KEY"
    return (
        f"-----BEGIN {label}-----\nMIIBVQIBADANBgkqhkiG9w0BAQEFAASC\nAbc+/=\n-----END {label}-----"
    )


def load_scenarios() -> list[dict[str, Any]]:
    data: list[dict[str, Any]] = json.loads(DEMO_SCENARIOS.read_text(encoding="utf-8"))
    return data


def scenario_text(scenario: dict[str, Any]) -> str:
    if "input_parts" in scenario:
        return "".join(scenario["input_parts"])
    text: str = scenario["input"]
    return text


#: Recognizer fixture files with D1 rule types (backlog section 9: no ADDRESS in D1).
VECTOR_FILES = (
    "tests/fixtures/recognizers/ch/ahv-nummer.jsonl",
    "tests/fixtures/recognizers/contact/phone-ch.jsonl",
    "tests/fixtures/recognizers/finance/iban-ch-li.jsonl",
    "tests/fixtures/recognizers/finance/iban-neighbours.jsonl",
    "tests/fixtures/recognizers/finance/luhn-lookalikes.jsonl",
    "tests/fixtures/recognizers/evasion/trennzeichen-leerraum.jsonl",
    "tests/fixtures/recognizers/evasion/vollbreite-kompatibilitaetsformen.jsonl",
    "tests/fixtures/recognizers/evasion/zero-width-unsichtbare-zeichen.jsonl",
    "tests/fixtures/recognizers/business/confidentiality-markings.jsonl",
    "tests/fixtures/recognizers/business/tenant-term-lists.jsonl",
    "docs/quality/testfaelle/t01-kategorien-de-en-fr.fixtures.jsonl",
    "docs/quality/testfaelle/t02-unicode-spans-ueberlappungen.fixtures.jsonl",
)

#: Entity types the rule scanner owns in D1, with the aliases used by the fixture files.
D1_RULE_TYPES = frozenset(
    {"EMAIL", "PHONE", "IBAN", "CH_AHV", "PAYMENT_CARD", "SECRET", "IP_ADDRESS", "CONFIDENTIAL"}
)
TYPE_ALIASES = {
    "CARD": "PAYMENT_CARD",
    "CREDIT_CARD": "PAYMENT_CARD",
    "AHV": "CH_AHV",
    "IP": "IP_ADDRESS",
    "IPV4": "IP_ADDRESS",
    "IPV6": "IP_ADDRESS",
    "API_KEY": "SECRET",
    "TOKEN": "SECRET",
}

#: Synthetic tenant term lists of the tenant-term reference (document section 2.1).
TENANT_TERMS = {
    "A": (
        "Silberdistel",
        "Projekt Kolibri Nord",
        "Kolibri Nord",
        "Nord Delta 9",
        "Bärenklau Logistik",
        "Café Lindenblüte",
        "ZQV-8842",
        "48213907",
        "Zedernhain",
    ),
    "B": ("Wolkenbruch Consulting", "Eisvogel 3000"),
    "C": ("Kolibri Nord", "Nord Delta 9", "Delta 9"),
}


def canonical_type(name: str) -> str:
    return TYPE_ALIASES.get(name, name)


@dataclass(frozen=True)
class Vector:
    """One fixture vector, restricted to the D1 rule types its file is about."""

    file: str
    id: str
    text: str
    expected: frozenset[tuple[str, int, int]]
    owned: frozenset[str]
    custom_terms: tuple[str, ...]
    candidates: frozenset[tuple[str, int, int]] | None


def _text(raw: dict[str, Any]) -> str:
    if "text" in raw:
        text: str = raw["text"]
        return text
    return "".join(raw.get("text_parts") or raw.get("input_parts") or [])


def _spans(entries: list[dict[str, Any]], owned: frozenset[str]) -> frozenset[tuple[str, int, int]]:
    return frozenset(
        (canonical_type(entry["type"]), entry["start"], entry["end"])
        for entry in entries
        if canonical_type(entry["type"]) in owned
    )


def load_vectors() -> Iterator[Vector]:
    for name in VECTOR_FILES:
        lines = [
            json.loads(line)
            for line in (REPO_ROOT / name).read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        owned = frozenset(
            canonical_type(entry["type"])
            for raw in lines
            for entry in raw.get("expect", [])
            if canonical_type(entry["type"]) in D1_RULE_TYPES
        )
        for raw in lines:
            terms: tuple[str, ...] = ()
            if "tenant-term" in name:
                tenant = next(
                    (tag.split(":", 1)[1] for tag in raw["tags"] if tag.startswith("tenant:")),
                    "A",
                )
                terms = TENANT_TERMS[tenant]
            candidates = None
            if "candidates" in raw:
                rule_candidates = [c for c in raw["candidates"] if c.get("source") == "rule"]
                candidates = _spans(rule_candidates, owned)
            yield Vector(
                file=name,
                id=raw["id"],
                text=_text(raw),
                expected=_spans(raw.get("expect", []), owned),
                owned=owned,
                custom_terms=terms,
                candidates=candidates,
            )
