"""Rauchtest für einen echten KI-Anbieter (Ticket D1-07).

Sendet genau eine Anfrage mit dem festen synthetischen Text «Antworte nur mit dem Wort OK.»
über denselben Adapter, den das Gateway verwendet (fester Endpunkt, keine Weiterleitungen,
keine Wiederholung). Nur auf dem Vorführrechner und nur mit synthetischen Daten verwenden.

Verwendung:

    export GATEWAY_OPENAI_API_KEY=...      # Schlüssel nur in der Umgebung, nie in einer Datei
    export GATEWAY_OPENAI_MODEL=...        # Modellkennung aus der eigenen Anbieterkonfiguration
    uv run --locked python scripts/provider_smoke.py --provider openai --confirm-real-call

Für Anthropic gelten GATEWAY_ANTHROPIC_API_KEY und GATEWAY_ANTHROPIC_MODEL mit
``--provider anthropic``. Optional: GATEWAY_PROVIDER_TIMEOUT_S (Sekunden, Standard 30).

Schlüssel und Modellkennung werden nur aus der Umgebung gelesen (nie als Argument) und nie
ausgegeben. Die Ausgabe nennt nur Anbieter, Ergebnis, Abschlussgrund, Token-Nutzung,
Antwortlänge und ob die Antwort «OK» lautet. Ohne ``--confirm-real-call`` wird nichts
gesendet. Exit-Code: 0 Erfolg, 1 Anbieterfehler (mit Grundcode), 2 Bedienfehler.
"""

from __future__ import annotations

import argparse
import math
import os
import sys
from collections.abc import Mapping, Sequence
from typing import TextIO

import httpx
from gateway.adapters.providers.anthropic import AnthropicAdapter
from gateway.adapters.providers.http import (
    MAX_OUTPUT_TOKENS,
    build_http_client,
    is_valid_model_id,
)
from gateway.adapters.providers.openai import OpenAIAdapter
from gateway.adapters.secrets import InMemoryProviderSecrets
from gateway.domain.providers import (
    CanonicalMessage,
    CanonicalRequest,
    ProviderError,
    ProviderPort,
    ProviderReason,
)

PROVIDERS = ("openai", "anthropic")
SMOKE_PROMPT = "Antworte nur mit dem Wort OK."
#: The data plane maximum: providers may count internal reasoning against this limit, and a
#: small limit can then end in an empty answer, which the adapters reject.
SMOKE_MAX_TOKENS = MAX_OUTPUT_TOKENS
DEFAULT_TIMEOUT_S = 30.0
EXIT_OK = 0
EXIT_PROVIDER_FAILED = 1
EXIT_USAGE = 2


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="provider_smoke.py",
        description="Rauchtest mit einem echten KI-Anbieter (nur synthetische Daten).",
    )
    parser.add_argument("--provider", required=True, choices=PROVIDERS, help="Anbieter")
    parser.add_argument(
        "--confirm-real-call",
        action="store_true",
        help="bestätigt, dass eine echte, kostenpflichtige Anfrage gesendet werden darf",
    )
    return parser


def _timeout(environ: Mapping[str, str]) -> float | None:
    raw = environ.get("GATEWAY_PROVIDER_TIMEOUT_S", "")
    if not raw:
        return DEFAULT_TIMEOUT_S
    try:
        value = float(raw)
    except ValueError:
        return None
    return value if math.isfinite(value) and 1.0 <= value <= 120.0 else None


def _adapter(provider: str, client: httpx.Client, key: str) -> ProviderPort:
    secrets = InMemoryProviderSecrets()
    secrets.set(provider, key)
    if provider == "openai":
        return OpenAIAdapter(client=client, secrets=secrets)
    return AnthropicAdapter(client=client, secrets=secrets)


def main(
    argv: Sequence[str] | None = None,
    *,
    environ: Mapping[str, str] | None = None,
    client: httpx.Client | None = None,
    stdout: TextIO | None = None,
) -> int:
    """Run the smoke test; ``environ`` and ``client`` are injectable for tests."""
    out = stdout if stdout is not None else sys.stdout
    env = os.environ if environ is None else environ
    args = _parser().parse_args(argv)
    provider: str = args.provider

    if not args.confirm_real_call:
        print(
            "Abgebrochen: Es wurde nichts gesendet. Eine echte Anfrage braucht "
            "--confirm-real-call (nur synthetische Daten verwenden).",
            file=out,
        )
        return EXIT_USAGE
    prefix = f"GATEWAY_{provider.upper()}"
    key = env.get(f"{prefix}_API_KEY", "")
    model = env.get(f"{prefix}_MODEL", "")
    if not key:
        print(f"Abgebrochen: Umgebungsvariable {prefix}_API_KEY fehlt.", file=out)
        return EXIT_USAGE
    if not is_valid_model_id(model):
        print(f"Abgebrochen: Umgebungsvariable {prefix}_MODEL fehlt oder ist ungültig.", file=out)
        return EXIT_USAGE
    timeout_s = _timeout(env)
    if timeout_s is None:
        print("Abgebrochen: GATEWAY_PROVIDER_TIMEOUT_S muss zwischen 1 und 120 liegen.", file=out)
        return EXIT_USAGE

    http_client = client if client is not None else build_http_client(timeout_s=timeout_s)
    request = CanonicalRequest(
        request_id="req_smoke",
        provider_model=model,
        messages=(CanonicalMessage(role="user", content=SMOKE_PROMPT),),
        max_tokens=SMOKE_MAX_TOKENS,
    )
    print(f"Anbieter: {provider}", file=out)
    try:
        response = _adapter(provider, http_client, key).complete(request, timeout_s=timeout_s)
    except ProviderError as exc:
        reason, status = exc.reason, exc.upstream_status
    except Exception:  # noqa: BLE001 - never print exception text, only a code
        reason, status = ProviderReason.UNCLASSIFIED, None
    else:
        is_ok = response.text.strip() in ("OK", "OK.")
        print("Ergebnis: erfolgreich", file=out)
        print(f"Abschlussgrund: {response.finish_reason}", file=out)
        print(
            f"Token-Nutzung: Eingabe {response.usage.input_tokens}, "
            f"Ausgabe {response.usage.output_tokens}",
            file=out,
        )
        print(f"Antwortlänge: {len(response.text)} Zeichen", file=out)
        print(f"Antwort gleich OK: {'ja' if is_ok else 'nein'}", file=out)
        return EXIT_OK
    finally:
        if client is None:
            http_client.close()
    print("Ergebnis: fehlgeschlagen", file=out)
    print(f"Grundcode: {reason.value}", file=out)
    if status is not None:
        print(f"HTTP-Status des Anbieters: {status}", file=out)
    return EXIT_PROVIDER_FAILED


if __name__ == "__main__":
    sys.exit(main())
