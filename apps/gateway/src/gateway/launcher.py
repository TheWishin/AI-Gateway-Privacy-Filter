"""Start of the beta package: console script ``gateway-start`` (``starten.sh``, ``starten.cmd``).

The start scripts change into the package folder, install the locked dependencies with uv and
run ``gateway-start`` with their arguments, so the current working directory is the package
folder. ``main`` then

1. reads the arguments (``--port N``, ``--openai``, ``--anthropic``, ``--version``);
   ``--version`` prints the version and ends without touching anything. A wrong argument is
   refused with a fixed reason that never repeats what was typed (it could be a key);
2. switches core dumps off (INV-20) before any secret exists in this process: a provider key
   typed in, the admin password and the key pepper. If that fails, the gateway does not start;
3. checks that the port is free (a refusal suggests only a port that is free now, or asks for
   one), asks for provider keys in an interactive terminal only, and
   creates or reads ``var/demo.env`` in the format that ``scripts/demo.sh`` writes, so both
   start paths share the file;
4. sets ``GATEWAY_PORT``, ``GATEWAY_WEB_DIST``, the two values from ``var/demo.env`` and the
   provider settings in the environment of this process, prints the banner and starts the
   gateway with ``gateway.main.run``. No other variable changes. Ctrl+C ends the gateway, and
   on Windows Ctrl+Break does the same.

At module level only the standard library and stdlib-only modules of the gateway are imported;
``gateway.main.run`` imports the web stack later (INV-20). The admin password is printed once,
right after it was created, and is then only in ``var/demo.env``. Provider keys stay in the
environment of this process: never on disk, never printed. Messages never contain a secret.
"""

from __future__ import annotations

import argparse
import contextlib
import os
import re
import secrets
import signal
import socket
import stat
import string
import sys
from collections.abc import Callable, Iterable, Mapping, MutableMapping, Sequence
from dataclasses import dataclass
from getpass import getpass
from pathlib import Path
from typing import Any, Final, NoReturn

from gateway.main import run as run_gateway
from gateway.platform.process_hardening import ProcessHardeningError, disable_core_dumps
from gateway.version import PRODUCT_VERSION

#: Keys of ``var/demo.env``, exactly as ``scripts/demo.sh`` writes them.
ADMIN_VARIABLE: Final = "GATEWAY_ADMIN_PASSWORD"
PEPPER_VARIABLE: Final = "GATEWAY_KEY_PEPPER"
#: Lengths and alphabet of new values (``scripts/demo.sh``: 20 and 48 letters and digits).
PASSWORD_LENGTH: Final = 20
PEPPER_LENGTH: Final = 48
ALPHABET: Final = string.ascii_letters + string.digits
#: A file larger than this is no ``var/demo.env`` of either start path.
MAX_ENV_FILE_BYTES: Final = 64 * 1024
#: One line of ``var/demo.env``: one of the two keys and a value that ``sh`` reads literally
#: (``scripts/demo.sh`` sources the file), so both start paths see the same value.
_ENV_LINE: Final = re.compile(rf"({ADMIN_VARIABLE}|{PEPPER_VARIABLE})=([A-Za-z0-9._@%+=:,/-]+)")

DEFAULT_PORT: Final = 8080
#: Ports the busy-port message may suggest, in this order: the first one that is free now. Far
#: apart, because Windows reserves ports in blocks (Hyper-V, WSL, Docker Desktop).
ALTERNATIVE_PORTS: Final = (8090, 8091, 18080, 28080)
DEFAULT_BIND_HOST: Final = "127.0.0.1"
#: The built console in the package folder (``apps/web/dist``, prebuilt in the archive).
WEB_DIST: Final = Path("apps") / "web" / "dist"
#: Prompt for the model of a real provider; the gateway has no default model.
MODEL_PROMPT: Final = "Modell-ID aus der Konsole des Herstellers: "
#: Exit code of a refused start (like ``gateway.main.run``) and of an interrupted prompt.
REFUSED: Final = 2
INTERRUPTED: Final = 130


class LaunchError(Exception):
    """The start is refused. The German message names the cause, never a secret value."""


@dataclass(frozen=True, slots=True)
class Provider:
    """A real provider that ``--openai`` or ``--anthropic`` switches on for one start."""

    option: str
    name: str

    @property
    def prefix(self) -> str:
        return f"GATEWAY_{self.option.upper()}"


PROVIDERS: Final = (Provider("openai", "OpenAI"), Provider("anthropic", "Anthropic"))


class _GermanHelpFormatter(argparse.HelpFormatter):
    """German heading of the usage line; the help texts themselves are German."""

    def add_usage(
        self,
        usage: str | None,
        actions: Iterable[argparse.Action],
        groups: Iterable[Any],
        prefix: str | None = None,
    ) -> None:
        super().add_usage(usage, actions, groups, "Aufruf: " if prefix is None else prefix)


#: Reasons of a refused command line. argparse's message repeats what was typed, perhaps a key
#: given as an argument, so it only decides which fixed reason is shown.
PORT_REASON: Final = "--port braucht eine Portnummer von 1 bis 65535"
OTHER_REASON: Final = "unbekannte oder unvollständige Angabe"
KEY_HINT: Final = (
    "Geben Sie Schlüssel nie beim Start mit ein: --openai und --anthropic fragen verdeckt danach."
)


class _Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        """Refuse the command line without repeating any part of it (the usage line is fixed)."""
        reason = PORT_REASON if message.startswith("argument --port:") else OTHER_REASON
        self.print_usage(sys.stderr)
        self.exit(REFUSED, f"Gateway AI startet nicht: ungültige Angabe ({reason}).\n{KEY_HINT}\n")


def parse_port(raw: str) -> int:
    """A port number from 1 to 65535 in ASCII digits; raises ``ValueError`` otherwise."""
    value = raw.strip()
    # At most 5 ASCII digits: str.isdigit() also accepts other scripts, and int() of a very
    # long digit string raises a different error (same rule as gateway.platform.config).
    if not (value.isascii() and value.isdigit()) or len(value) > 5 or not 1 <= int(value) <= 65535:
        raise ValueError(raw)
    return int(value)


def _port_argument(raw: str) -> int:
    try:
        return parse_port(raw)
    except ValueError:
        raise argparse.ArgumentTypeError("eine Portnummer von 1 bis 65535 erwartet") from None


def build_parser() -> argparse.ArgumentParser:
    parser = _Parser(
        prog="starten.sh",
        usage="sh starten.sh [--port N] [--openai] [--anthropic]  (Windows: starten.cmd ...)",
        description=(
            f"Startet Gateway AI {PRODUCT_VERSION} auf diesem Rechner. Beta: nur mit erfundenen "
            "Daten testen."
        ),
        formatter_class=_GermanHelpFormatter,
        add_help=False,
        allow_abbrev=False,
    )
    options = parser.add_argument_group("Optionen")
    options.add_argument(
        "--port",
        type=_port_argument,
        metavar="N",
        help=f"Port für Konsole und API (Standard: GATEWAY_PORT oder {DEFAULT_PORT}).",
    )
    for provider in PROVIDERS:
        options.add_argument(
            f"--{provider.option}",
            action="store_true",
            help=(
                f"eigenen {provider.name}-Schlüssel und Modell-ID für diesen Start abfragen "
                "(nur im Terminal, nichts wird gespeichert)."
            ),
        )
    options.add_argument("--version", action="store_true", help="Version anzeigen und beenden.")
    options.add_argument("-h", "--help", action="help", help="Diese Hilfe anzeigen und beenden.")
    return parser


def random_text(length: int) -> str:
    """Letters and digits from the CSPRNG of the operating system (``secrets``)."""
    return "".join(secrets.choice(ALPHABET) for _ in range(length))


def parse_demo_env(text: str, label: str) -> tuple[str, str]:
    """Admin password and key pepper from the text of ``var/demo.env``.

    Strict: only the two keys, each once, blank lines and ``#`` comments; CR LF line ends are
    accepted. Raises ``LaunchError`` naming ``label`` and the line number, never the content.
    """
    values: dict[str, str] = {}
    for number, raw in enumerate(text.split("\n"), start=1):
        line = raw.removesuffix("\r")
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        match = _ENV_LINE.fullmatch(line)
        if match is None:
            raise LaunchError(
                f"{label}, Zeile {number}, ist nicht lesbar. Erlaubt sind nur die Zeilen "
                f"{ADMIN_VARIABLE}=... und {PEPPER_VARIABLE}=... (Buchstaben, Ziffern und "
                ". _ @ % + = : , / -), Leerzeilen und Kommentare mit #. Korrigieren Sie die "
                "Datei, oder löschen Sie den Ordner var: Dann beginnt Gateway AI neu, mit neuem "
                "Passwort und ohne die bisherigen Daten."
            )
        key, value = match.groups()
        if key in values:
            raise LaunchError(f"{label}, Zeile {number}: {key} steht mehr als einmal in der Datei.")
        values[key] = value
    missing = [key for key in (ADMIN_VARIABLE, PEPPER_VARIABLE) if key not in values]
    if missing:
        verb = "fehlt" if len(missing) == 1 else "fehlen"
        raise LaunchError(f"{label}: {' und '.join(missing)} {verb}.")
    return values[ADMIN_VARIABLE], values[PEPPER_VARIABLE]


def _private_directory(path: Path) -> None:
    """Create ``path`` (mode 0700); on POSIX also tighten an existing one (best effort)."""
    try:
        path.mkdir(mode=0o700, exist_ok=True)
    except OSError as exc:
        raise LaunchError(f"Der Ordner {path} lässt sich nicht anlegen.") from exc
    if os.name == "posix":
        # Best effort, like chmod in scripts/demo.sh.
        with contextlib.suppress(OSError):
            os.chmod(path, 0o700)


def _create_demo_env(path: Path) -> tuple[str, str] | None:
    """New values in a new file (mode 0600); ``None`` when the file exists already."""
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
    try:
        descriptor = os.open(path, flags, 0o600)
    except FileExistsError:
        return None
    except OSError as exc:
        raise LaunchError(f"{path} lässt sich nicht anlegen.") from exc
    try:
        with os.fdopen(descriptor, "wb") as handle:
            password = random_text(PASSWORD_LENGTH)
            pepper = random_text(PEPPER_LENGTH)
            handle.write(
                f"{ADMIN_VARIABLE}={password}\n{PEPPER_VARIABLE}={pepper}\n".encode("ascii")
            )
    except OSError as exc:
        path.unlink(missing_ok=True)
        raise LaunchError(f"{path} lässt sich nicht schreiben.") from exc
    return password, pepper


def _read_demo_env(path: Path) -> tuple[str, str]:
    try:
        if not path.is_file():
            raise LaunchError(f"{path} ist keine normale Datei.")
        if os.name == "posix" and stat.S_IMODE(path.stat().st_mode) & 0o077:
            # Best effort: the folder var is 0700 anyway.
            with contextlib.suppress(OSError):
                os.chmod(path, 0o600)
        with path.open("rb") as handle:
            data = handle.read(MAX_ENV_FILE_BYTES + 1)
    except OSError as exc:
        raise LaunchError(f"{path} lässt sich nicht lesen.") from exc
    if len(data) > MAX_ENV_FILE_BYTES:
        raise LaunchError(f"{path} ist zu gross für diese Datei.")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise LaunchError(f"{path} ist keine Textdatei in UTF-8.") from None
    return parse_demo_env(text, str(path))


def load_demo_env(base: Path) -> tuple[str, str, bool]:
    """Admin password, key pepper and whether the file was created now (``base/var``)."""
    folder = base / "var"
    _private_directory(folder)
    path = folder / "demo.env"
    created = _create_demo_env(path)
    if created is not None:
        return created[0], created[1], True
    password, pepper = _read_demo_env(path)
    return password, pepper, False


def resolve_port(argument: int | None, environ: Mapping[str, str]) -> int:
    """``--port``, else ``GATEWAY_PORT``, else 8080."""
    if argument is not None:
        return argument
    raw = environ.get("GATEWAY_PORT", "")
    if not raw:
        return DEFAULT_PORT
    try:
        return parse_port(raw)
    except ValueError:
        raise LaunchError("GATEWAY_PORT muss eine Portnummer zwischen 1 und 65535 sein.") from None


def port_in_use(host: str, port: int) -> bool:
    """Whether ``host:port`` cannot be bound now, for example because a program listens there.

    POSIX: with ``SO_REUSEADDR`` like the server itself (asyncio sets it), so a connection of an
    earlier run in TIME_WAIT does not count. Windows: without it, where it would allow binding a
    port in use. A host that does not resolve counts as free: the gateway refuses it itself.
    """
    try:
        family, kind, proto, _, address = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)[0]
    except (OSError, IndexError):
        return False
    try:
        with socket.socket(family, kind, proto) as probe:
            if os.name != "nt":
                probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            probe.bind(address)
    except OSError:
        return True
    return False


def busy_port_message(port: int, host: str, probe: Callable[[str, int], bool] | None = None) -> str:
    """The refusal of a busy ``port``; it suggests another port only once that one is free.

    The candidates of ``ALTERNATIVE_PORTS`` other than ``port`` are checked on ``host`` with
    ``probe`` (default ``port_in_use``). When none is free, the message asks for any free port
    and shows ``PORT`` where the number goes.
    """
    in_use = port_in_use if probe is None else probe
    other = next(
        (
            candidate
            for candidate in ALTERNATIVE_PORTS
            if candidate != port and not in_use(host, candidate)
        ),
        None,
    )
    if other is None:
        shown = "PORT"
        choice = (
            "Starten Sie mit einem anderen freien Port zwischen 1024 und 65535 und ersetzen Sie "
            "dabei PORT durch die Zahl:\n"
        )
    else:
        shown = str(other)
        choice = f"Starten Sie mit einem anderen Port, zum Beispiel {other}:\n"
    return (
        f"Port {port} ist belegt oder gesperrt, zum Beispiel weil Gateway AI schon läuft oder "
        f"ein anderes Programm den Port nutzt. {choice}"
        f"  macOS und Linux: im Terminal im Ordner von Gateway AI: sh starten.sh --port {shown}\n"
        "  Windows: im Explorer im Ordner von Gateway AI in die Adresszeile cmd eingeben und "
        f"Enter drücken, dann: starten.cmd --port {shown}\n"
        f"Die Konsole ist dann unter http://127.0.0.1:{shown}/ erreichbar."
    )


def _interactive() -> bool:
    """Keys are typed in a terminal only (hidden input), never read from a pipe or a file."""
    stdin = sys.stdin
    return stdin is not None and stdin.isatty()


def ask_providers(chosen: Sequence[Provider]) -> dict[str, str]:
    """Key and model of each chosen provider, typed in the terminal; nothing is stored."""
    if not chosen:
        return {}
    options = " und ".join(f"--{provider.option}" for provider in chosen)
    if not _interactive():
        raise LaunchError(
            f"{options} braucht ein Terminal, in dem Sie den Schlüssel verdeckt eingeben. "
            "Starten Sie Gateway AI dazu in einem Terminal-Fenster."
        )
    settings: dict[str, str] = {"GATEWAY_ALLOW_REAL_PROVIDERS": "true"}
    for provider in chosen:
        try:
            key = getpass(f"{provider.name}-Schlüssel (die Eingabe bleibt unsichtbar): ").strip()
            if not key:
                raise LaunchError(f"Kein {provider.name}-Schlüssel eingegeben. Abgebrochen.")
            model = input(MODEL_PROMPT).strip()
        except EOFError:
            raise LaunchError("Die Eingabe ist zu Ende. Abgebrochen.") from None
        if not model:
            raise LaunchError("Keine Modell-ID eingegeben. Abgebrochen.")
        settings[f"{provider.prefix}_API_KEY"] = key
        settings[f"{provider.prefix}_MODEL"] = model
    return settings


def _out(text: str) -> None:
    sys.stdout.write(text)


def _err(text: str) -> None:
    sys.stderr.write(text)


def _console_url(host: str, port: int) -> str:
    return f"http://[{host}]:{port}/" if ":" in host else f"http://{host}:{port}/"


def prepare(argv: Sequence[str], environ: MutableMapping[str, str], base: Path) -> int | None:
    """Everything before the server starts. Returns an exit code to end, ``None`` to start.

    ``environ`` is changed only when the start goes ahead; ``base`` is the package folder.
    """
    args = build_parser().parse_args(argv)
    if args.version:
        _out(f"Gateway AI {PRODUCT_VERSION}\n")
        return 0
    # First, before any secret exists in this process (INV-20).
    try:
        disable_core_dumps()
    except ProcessHardeningError as exc:
        _err(f"Gateway AI startet nicht: {exc}\n")
        return REFUSED
    chosen = [provider for provider in PROVIDERS if getattr(args, provider.option)]
    host = environ.get("GATEWAY_BIND_HOST", "").strip() or DEFAULT_BIND_HOST
    try:
        port = resolve_port(args.port, environ)
        if port_in_use(host, port):
            raise LaunchError(busy_port_message(port, host))
        provider_settings = ask_providers(chosen)
        password, pepper, created = load_demo_env(base)
    except LaunchError as exc:
        _err(f"Gateway AI startet nicht: {exc}\n")
        return REFUSED

    environ["GATEWAY_PORT"] = str(port)
    environ[ADMIN_VARIABLE] = password
    environ[PEPPER_VARIABLE] = pepper
    environ.update(provider_settings)
    web_dist = base / WEB_DIST
    if not environ.get("GATEWAY_WEB_DIST"):
        if (web_dist / "index.html").is_file():
            environ["GATEWAY_WEB_DIST"] = str(web_dist.resolve())
        else:
            _err(
                f"Hinweis: Die Konsole fehlt ({WEB_DIST / 'index.html'} nicht gefunden). Es "
                "läuft nur die API.\n"
            )

    env_file = base / "var" / "demo.env"
    if created:
        _out(f"\nNeues Passwort für die Anmeldung in der Konsole: {password}\n")
        _out(f"Es ist gespeichert in {env_file} (nur auf diesem Rechner, nicht weitergeben).\n")
    else:
        _out(f"\nPasswort für die Anmeldung: in {env_file}, Zeile {ADMIN_VARIABLE}.\n")
    for provider in chosen:
        _out(
            f"\n{provider.name}: Ihr Schlüssel gilt nur für diesen Start und wird nicht "
            "gespeichert. Testen Sie nur mit erfundenen Daten: Anfragen an "
            f"{provider.name} gehen an den Anbieter, die Kosten richten sich nach Ihrem eigenen "
            f"Vertrag mit {provider.name}. Schalten Sie den Anbieter danach in der Konsole unter "
            f"«Anbieter» ein: «{provider.name} aktivieren» anhaken und «Speichern» wählen.\n"
        )
    _out(
        f"\nGateway AI {PRODUCT_VERSION} (Beta: nur mit erfundenen Daten testen)\n"
        f"Konsole im Browser: {_console_url(host, port)}\n"
        "Beenden mit Ctrl+C\n\n"
    )
    sys.stdout.flush()
    return None


def break_like_ctrl_c() -> None:
    """Windows: Ctrl+Break (``SIGBREAK``) ends the start like Ctrl+C.

    uvicorn shuts down on ``SIGBREAK`` and then raises the signal again with the handler it found
    at the start. With Python's default handler the process would end with exit code 3, without
    the closing line; with ``default_int_handler`` it is a ``KeyboardInterrupt`` that
    ``gateway.serving.serve`` catches, as after Ctrl+C. The beta smoke test stops the gateway
    this way.
    """
    sigbreak = getattr(signal, "SIGBREAK", None)
    if sigbreak is not None:
        signal.signal(sigbreak, signal.default_int_handler)


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point ``gateway-start``; returns the exit code."""
    break_like_ctrl_c()
    try:
        code = prepare(sys.argv[1:] if argv is None else argv, os.environ, Path.cwd())
        if code is not None:
            return code
        # gateway.main.run imports the web stack; core dumps are off already (INV-20).
        run_gateway(core_dumps_disabled=True)
    except KeyboardInterrupt:
        _err("\nAbgebrochen.\n")
        return INTERRUPTED
    _out("Gateway AI ist beendet.\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
