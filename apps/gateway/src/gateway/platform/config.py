"""Configuration from environment variables (D1-01).

Start aborts with a clear German message if mandatory values are missing or weak. Secret
values never appear in messages, ``repr`` or logs.
"""

from __future__ import annotations

import ipaddress
import os
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Final, Literal
from urllib.parse import urlsplit

from gateway.platform.hosts import LOOPBACK_HOSTS, canonical_host

MIN_ADMIN_PASSWORD_LENGTH: Final = 12
#: Longest admin password the login accepts (``application.control.login``); a longer
#: configured one could never log in, so the start refuses it.
MAX_ADMIN_PASSWORD_LENGTH: Final = 256
MIN_PEPPER_LENGTH: Final = 32
_MODEL_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}")
_DIGEST = re.compile(r"[a-f0-9]{64}")
DEFAULT_OLLAMA_URL: Final = "http://127.0.0.1:11434"
#: Host names besides loopback addresses that may serve the classifier: the compose service.
OLLAMA_INTERNAL_HOSTS: Final = frozenset({"ollama"})
#: Internal network of the classifier in compose.yaml (network ``classifier``). Besides loopback,
#: which is always allowed, the classifier adapter connects only to addresses in these networks.
DEFAULT_OLLAMA_ALLOWED_CIDRS: Final = ("10.213.89.0/28",)
#: Upper bound of ``GATEWAY_OLLAMA_MAX_PARALLEL``. The classifier gate admits twice as many
#: calls (running plus waiting, so at most 16), and each holds one of the 40 worker threads that
#: Starlette shares with ``/health/live`` and the admin routes (review of PR #47, F2).
MAX_OLLAMA_PARALLEL: Final = 8

ClassifierKind = Literal["heuristic", "ollama"]


class ConfigError(Exception):
    """Invalid configuration. The message is shown to the operator and contains no secrets."""


class Secret:
    """String wrapper that never shows its value in ``repr`` or ``str``."""

    __slots__ = ("_value",)

    def __init__(self, value: str) -> None:
        self._value = value

    def reveal(self) -> str:
        return self._value

    def __repr__(self) -> str:
        return "Secret('***')"

    __str__ = __repr__

    def __eq__(self, other: object) -> bool:
        return NotImplemented

    __hash__ = None  # type: ignore[assignment]


@dataclass(frozen=True, slots=True)
class ProviderEnv:
    """Optional provider key and model from the environment (ADR-023 AB-4, AB-6)."""

    api_key: Secret | None = None
    model: str | None = None


@dataclass(frozen=True, slots=True)
class Settings:
    admin_password: Secret = field(repr=False)
    key_pepper: Secret = field(repr=False)
    bind_host: str = "127.0.0.1"
    port: int = 8080
    database_path: Path = Path("var/gateway-demo.sqlite3")
    #: Directory with the built web UI (``apps/web/dist``). ``None``: API only.
    web_dist: Path | None = None
    #: Real providers stay off unless explicitly allowed (ADR-023 AB-6, Gate 1 A-3).
    allow_real_providers: bool = False
    providers: Mapping[str, ProviderEnv] = field(default_factory=dict, repr=False)
    provider_timeout_s: float = 30.0
    classifier: ClassifierKind = "heuristic"
    ollama_url: str = DEFAULT_OLLAMA_URL
    #: Pinned model name. Never defaulted in code: ``load_settings`` requires it, together with
    #: ``ollama_digest``, when ``classifier`` is ``ollama``; empty otherwise.
    ollama_model: str = ""
    ollama_digest: str | None = None
    ollama_timeout_s: float = 20.0
    #: Networks (CIDR) besides loopback whose addresses may serve the classifier.
    ollama_allowed_cidrs: tuple[str, ...] = DEFAULT_OLLAMA_ALLOWED_CIDRS
    #: Classifier calls at a time (the runtime's ``OLLAMA_NUM_PARALLEL``); as many may wait,
    #: any further call gets 503 at once (security review dos-limits-02). At most
    #: ``MAX_OLLAMA_PARALLEL``.
    ollama_max_parallel: int = 1
    #: Time budget for all classifier calls of one request, waiting included (ADR-003 start
    #: value 10 s, INV-LAI-10, dos-limits-02). Only with ``classifier`` ``ollama``.
    classifier_deadline_s: float = 10.0
    #: ``Secure`` flag on cookies. Off only when bound to a loopback address (ADR-023 AB-2).
    cookie_secure: bool = True
    #: Canonical host names the gateway answers under, each with any port (ADR-023 AB-10).
    #: Other ``Host`` headers get 400 before routing; ``Origin`` must name one of them (CS-05).
    allowed_hosts: frozenset[str] = LOOPBACK_HOSTS
    #: The operator states that a non-loopback bind is published on 127.0.0.1 only (container).
    published_on_loopback_only: bool = False

    @property
    def is_loopback(self) -> bool:
        return _is_loopback(self.bind_host)


REAL_PROVIDERS: Final = ("openai", "anthropic", "gemini")


def _is_loopback(host: str) -> bool:
    if host.lower() == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def _bool(environ: Mapping[str, str], name: str, default: bool) -> bool:
    raw = environ.get(name)
    if raw is None or raw == "":
        return default
    value = raw.strip().lower()
    if value in {"1", "true", "yes", "on"}:
        return True
    if value in {"0", "false", "no", "off"}:
        return False
    raise ConfigError(f"{name} muss true oder false sein.")


def _float(environ: Mapping[str, str], name: str, default: float, low: float, high: float) -> float:
    raw = environ.get(name)
    if raw is None or raw == "":
        return default
    try:
        value = float(raw)
    except ValueError as exc:
        raise ConfigError(f"{name} muss eine Zahl sein.") from exc
    if not low <= value <= high:
        raise ConfigError(f"{name} muss zwischen {low:g} und {high:g} liegen.")
    return value


_MAX_INT_DIGITS: Final = 9


def _int(
    environ: Mapping[str, str], name: str, default: int, low: int, high: int, *, why: str = ""
) -> int:
    raw = environ.get(name)
    if raw is None or raw == "":
        return default
    value = raw.strip()
    # At most 9 digits: int() of a very long digit string raises a plain ValueError (Python's
    # limit on int-string conversion) instead of the refusal below.
    if (
        not (value.isascii() and value.isdigit())
        or len(value) > _MAX_INT_DIGITS
        or not low <= int(value) <= high
    ):
        raise ConfigError(f"{name} muss eine ganze Zahl zwischen {low} und {high} sein.{why}")
    return int(value)


def _allowed_hosts(environ: Mapping[str, str], bind_host: str) -> frozenset[str]:
    """Loopback names, a loopback bind address and the names from ``GATEWAY_ALLOWED_HOSTS``
    (comma separated, without port, scheme or wildcard)."""
    names = set(LOOPBACK_HOSTS)
    bind_name = canonical_host(bind_host)
    if bind_name is not None and _is_loopback(bind_host):
        names.add(bind_name)
    for entry in environ.get("GATEWAY_ALLOWED_HOSTS", "").split(","):
        if not entry.strip():
            continue
        name = canonical_host(entry.strip())
        if name is None:
            raise ConfigError(
                "GATEWAY_ALLOWED_HOSTS enthält einen ungültigen Eintrag. Erlaubt sind Hostnamen "
                "und IP-Adressen ohne Port, Schema und Platzhalter, durch Kommas getrennt."
            )
        names.add(name)
    return frozenset(names)


def _ollama_url(raw: str) -> str:
    """Only an internal classifier runtime (INV-07, INV-11): http(s), a loopback address or the
    compose service ``ollama``, no credentials, path, query or fragment. Returns the base URL
    without a trailing slash."""
    message = (
        "GATEWAY_OLLAMA_URL muss auf den internen Klassifizierer zeigen, zum Beispiel "
        f"{DEFAULT_OLLAMA_URL} oder http://ollama:11434 (ohne Zugangsdaten, Pfad und Parameter)."
    )
    try:
        parts = urlsplit(raw)
        _ = parts.port  # raises ValueError for an invalid port
    except ValueError:
        raise ConfigError(message) from None
    host = parts.hostname or ""
    if (
        parts.scheme not in ("http", "https")
        or "@" in parts.netloc
        or parts.path not in ("", "/")
        or parts.query
        or parts.fragment
        or not (host in OLLAMA_INTERNAL_HOSTS or _is_loopback(host))
    ):
        raise ConfigError(message)
    return f"{parts.scheme}://{parts.netloc}"


def _ollama_allowed_cidrs(raw: str) -> tuple[str, ...]:
    """Internal networks only (egress-providers-01): private, not link-local, multicast,
    unspecified or reserved, IPv4 prefix at least /8, IPv6 at least /16, no host bits."""
    message = (
        "GATEWAY_OLLAMA_ALLOWED_CIDRS muss interne Netze in CIDR-Form enthalten, durch Kommas "
        f"getrennt, zum Beispiel {DEFAULT_OLLAMA_ALLOWED_CIDRS[0]} (Loopback ist immer erlaubt)."
    )
    values = tuple(part.strip() for part in raw.split(",") if part.strip())
    if not values:
        raise ConfigError(message)
    for value in values:
        try:
            network = ipaddress.ip_network(value, strict=True)
        except ValueError:
            raise ConfigError(message) from None
        if not (
            network.is_private
            and not network.is_link_local
            and not network.is_multicast
            and not network.is_unspecified
            and not network.is_reserved
            and not network.network_address.is_unspecified
            and network.prefixlen >= (8 if network.version == 4 else 16)
        ):
            raise ConfigError(message)
    return values


def _admin_password(environ: Mapping[str, str]) -> str:
    """``GATEWAY_ADMIN_PASSWORD`` with 12 to 256 characters. The login accepts at most 256, so a
    longer configured password could never log in. The messages never contain the value."""
    password = environ.get("GATEWAY_ADMIN_PASSWORD", "")
    if not password:
        raise ConfigError(
            "GATEWAY_ADMIN_PASSWORD fehlt. Setzen Sie ein Passwort mit mindestens "
            f"{MIN_ADMIN_PASSWORD_LENGTH} Zeichen (scripts/demo.sh erzeugt eines)."
        )
    if len(password) < MIN_ADMIN_PASSWORD_LENGTH:
        raise ConfigError(
            f"GATEWAY_ADMIN_PASSWORD ist zu kurz: mindestens {MIN_ADMIN_PASSWORD_LENGTH} Zeichen."
        )
    if len(password) > MAX_ADMIN_PASSWORD_LENGTH:
        raise ConfigError(
            f"GATEWAY_ADMIN_PASSWORD ist länger als {MAX_ADMIN_PASSWORD_LENGTH} Zeichen. Die "
            f"Anmeldung nimmt höchstens {MAX_ADMIN_PASSWORD_LENGTH} Zeichen an. Setzen Sie ein "
            "kürzeres Passwort."
        )
    return password


def load_settings(environ: Mapping[str, str] | None = None) -> Settings:
    """Read settings from ``environ`` (default ``os.environ``). Raises ``ConfigError``."""
    env = os.environ if environ is None else environ

    password = _admin_password(env)
    pepper = env.get("GATEWAY_KEY_PEPPER", "")
    if len(pepper) < MIN_PEPPER_LENGTH:
        raise ConfigError(
            "GATEWAY_KEY_PEPPER fehlt oder ist zu kurz: mindestens "
            f"{MIN_PEPPER_LENGTH} zufällige Zeichen (scripts/demo.sh erzeugt einen)."
        )
    if pepper == password:
        raise ConfigError("GATEWAY_KEY_PEPPER darf nicht gleich dem Admin-Passwort sein.")

    bind_host = env.get("GATEWAY_BIND_HOST", "127.0.0.1").strip() or "127.0.0.1"
    port_raw = env.get("GATEWAY_PORT", "8080")
    # ASCII digits only and at most 5 of them: str.isdigit() also accepts superscripts and
    # other scripts, and int() of a very long digit string raises a plain ValueError.
    if (
        not (port_raw.isascii() and port_raw.isdigit())
        or len(port_raw) > 5
        or not 1 <= int(port_raw) <= 65535
    ):
        raise ConfigError("GATEWAY_PORT muss eine Portnummer zwischen 1 und 65535 sein.")

    classifier = env.get("GATEWAY_CLASSIFIER", "heuristic").strip() or "heuristic"
    if classifier not in ("heuristic", "ollama"):
        raise ConfigError("GATEWAY_CLASSIFIER muss heuristic oder ollama sein.")
    ollama_digest = env.get("GATEWAY_OLLAMA_DIGEST") or None
    if ollama_digest is not None and _DIGEST.fullmatch(ollama_digest) is None:
        raise ConfigError("GATEWAY_OLLAMA_DIGEST muss ein SHA-256-Wert (64 Hex-Zeichen) sein.")
    ollama_model = env.get("GATEWAY_OLLAMA_MODEL", "").strip()
    if ollama_model and _MODEL_ID.fullmatch(ollama_model) is None:
        raise ConfigError("GATEWAY_OLLAMA_MODEL hat ein ungültiges Format.")
    if classifier == "ollama" and not (ollama_model and ollama_digest):
        # The model is pinned by name and digest (ADR-003); no model id is defaulted in code.
        raise ConfigError(
            "GATEWAY_CLASSIFIER=ollama braucht den gepinnten Modellnamen in "
            "GATEWAY_OLLAMA_MODEL und dessen SHA-256-Digest in GATEWAY_OLLAMA_DIGEST."
        )
    ollama_url = _ollama_url(env.get("GATEWAY_OLLAMA_URL", "").strip() or DEFAULT_OLLAMA_URL)
    cidrs_raw = env.get("GATEWAY_OLLAMA_ALLOWED_CIDRS", "").strip()
    ollama_allowed_cidrs = (
        _ollama_allowed_cidrs(cidrs_raw) if cidrs_raw else DEFAULT_OLLAMA_ALLOWED_CIDRS
    )

    providers: dict[str, ProviderEnv] = {}
    for provider in REAL_PROVIDERS:
        prefix = f"GATEWAY_{provider.upper()}"
        key = env.get(f"{prefix}_API_KEY") or None
        model = env.get(f"{prefix}_MODEL") or None
        if model is not None and _MODEL_ID.fullmatch(model) is None:
            raise ConfigError(f"{prefix}_MODEL hat ein ungültiges Format.")
        providers[provider] = ProviderEnv(api_key=Secret(key) if key else None, model=model)

    web_dist_raw = env.get("GATEWAY_WEB_DIST")
    web_dist = Path(web_dist_raw) if web_dist_raw else None

    # D1 runs on the local machine only (ADR-023 AB-10): plain HTTP, no TLS. A bind beyond
    # loopback would put the admin password, gateway keys and raw text on the network. In a
    # container the gateway binds 0.0.0.0 while the port is published on 127.0.0.1 only; the
    # operator states that explicitly (compose.yaml), and the start logs a warning.
    loopback_published = _bool(env, "GATEWAY_PUBLISHED_ON_LOOPBACK_ONLY", default=False)
    if not (_is_loopback(bind_host) or loopback_published):
        raise ConfigError(
            "GATEWAY_BIND_HOST muss 127.0.0.1, ::1 oder localhost sein. Eine andere Adresse ist "
            "nur im Container erlaubt, wenn der Port ausschliesslich auf 127.0.0.1 "
            "veröffentlicht ist (zum Beispiel 127.0.0.1:8080:8080) und "
            "GATEWAY_PUBLISHED_ON_LOOPBACK_ONLY=true gesetzt ist."
        )
    cookie_secure = _bool(env, "GATEWAY_COOKIE_SECURE", default=not _is_loopback(bind_host))

    return Settings(
        admin_password=Secret(password),
        key_pepper=Secret(pepper),
        bind_host=bind_host,
        port=int(port_raw),
        database_path=Path(env.get("GATEWAY_DATABASE_PATH", "var/gateway-demo.sqlite3")),
        web_dist=web_dist,
        allow_real_providers=_bool(env, "GATEWAY_ALLOW_REAL_PROVIDERS", default=False),
        providers=providers,
        provider_timeout_s=_float(env, "GATEWAY_PROVIDER_TIMEOUT_S", 30.0, 1.0, 120.0),
        classifier=classifier,  # type: ignore[arg-type]
        ollama_url=ollama_url,
        ollama_model=ollama_model,
        ollama_digest=ollama_digest,
        ollama_timeout_s=_float(env, "GATEWAY_OLLAMA_TIMEOUT_S", 20.0, 1.0, 120.0),
        ollama_allowed_cidrs=ollama_allowed_cidrs,
        ollama_max_parallel=_int(
            env,
            "GATEWAY_OLLAMA_MAX_PARALLEL",
            1,
            1,
            MAX_OLLAMA_PARALLEL,
            why=(
                " Laufende und wartende Klassifiziereraufrufe (zusammen bis doppelt so viele) "
                "belegen je einen Worker-Thread, den auch /health/live und die Konsole brauchen."
            ),
        ),
        classifier_deadline_s=_float(env, "GATEWAY_CLASSIFIER_DEADLINE_S", 10.0, 1.0, 120.0),
        cookie_secure=cookie_secure,
        allowed_hosts=_allowed_hosts(env, bind_host),
        published_on_loopback_only=loopback_published,
    )
