"""Beta launcher ``gateway-start`` (``gateway.launcher``): arguments, ``var/demo.env``, port check,
console folder, provider prompts and the order of the start steps.

Nothing binds and the pytest process stays as it is: ``disable_core_dumps``, the port check and
``gateway.main.run`` are replaced, except where a test says otherwise. Two child processes check
the real start: no web stack before the hardening, core limit 0 and not dumpable when uvicorn
would open the port. Only synthetic values, assembled at run time.
"""

from __future__ import annotations

import ast
import builtins
import json
import os
import re
import shutil
import signal
import socket
import stat
import subprocess
import sys
from importlib import metadata
from pathlib import Path
from typing import Any

import pytest
from gateway import launcher
from gateway.platform.process_hardening import ProcessHardeningError
from gateway.version import PRODUCT_VERSION

from tests.conftest import REPO_ROOT
from tests.unit.gateway.test_process_hardening import LOADED_AFTER_HARDENING

ADMIN = launcher.ADMIN_VARIABLE
PEPPER = launcher.PEPPER_VARIABLE
#: Synthetic values in the format of ``var/demo.env``.
LOGIN_VALUE = "-".join(("beta", "launcher", "login", "0001"))
PEPPER_VALUE = "-".join(("beta", "launcher", "pepper", "0" * 24, "0001"))
#: Synthetic provider entries; never a real key or a real model.
PROVIDER_ENTRY = "".join(("beta-", "launcher-", "provider-", "entry-0001"))
OTHER_PROVIDER_ENTRY = "".join(("beta-", "launcher-", "provider-", "entry-0002"))
MODEL_VALUE = "erfundenes-modell-1"
OTHER_MODEL_VALUE = "erfundenes-modell-2"
#: Every variable the launcher may set; the ``process_environment`` fixture restores them.
LAUNCHER_VARIABLES = (
    "GATEWAY_PORT",
    ADMIN,
    PEPPER,
    "GATEWAY_WEB_DIST",
    "GATEWAY_ALLOW_REAL_PROVIDERS",
    "GATEWAY_OPENAI_API_KEY",
    "GATEWAY_OPENAI_MODEL",
    "GATEWAY_ANTHROPIC_API_KEY",
    "GATEWAY_ANTHROPIC_MODEL",
)
REAL_PORT_IN_USE = launcher.port_in_use
POSIX_ONLY = pytest.mark.skipif(os.name != "posix", reason="POSIX file modes and core limits")


def env_text(login: str = LOGIN_VALUE, pepper: str = PEPPER_VALUE, newline: str = "\n") -> str:
    return f"{ADMIN}={login}{newline}{PEPPER}={pepper}{newline}"


def write_env(base: Path, content: str | bytes, mode: int = 0o600) -> Path:
    folder = base / "var"
    folder.mkdir(mode=0o700, exist_ok=True)
    path = folder / "demo.env"
    path.write_bytes(content.encode("utf-8") if isinstance(content, str) else content)
    if os.name == "posix":
        os.chmod(path, mode)
    return path


def mode_of(path: Path) -> int:
    return stat.S_IMODE(path.stat().st_mode)


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port: int = probe.getsockname()[1]
        return port


def child_environment() -> dict[str, str]:
    """Environment of a child process without any gateway setting of this process."""
    return {key: value for key, value in os.environ.items() if not key.startswith("GATEWAY_")}


@pytest.fixture(autouse=True)
def steps(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Order of the start steps. No hardening of the pytest process, no prompt, no server."""
    recorded: list[str] = []
    monkeypatch.setattr(launcher, "disable_core_dumps", lambda: recorded.append("harden"))
    real_random_text = launcher.random_text

    def random_text_spy(length: int) -> str:
        recorded.append(f"random_text({length})")
        return real_random_text(length)

    def no_prompt(prompt: str = "") -> str:
        raise AssertionError(f"unexpected prompt: {prompt}")

    monkeypatch.setattr(launcher, "random_text", random_text_spy)
    monkeypatch.setattr(launcher, "run_gateway", lambda **kwargs: recorded.append("run_gateway"))
    monkeypatch.setattr(launcher, "_interactive", lambda: False)
    monkeypatch.setattr(launcher, "getpass", no_prompt)
    monkeypatch.setattr(builtins, "input", no_prompt)
    return recorded


@pytest.fixture(autouse=True)
def checked_ports(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, int]]:
    """The port check records host and port and finds every port free."""
    checked: list[tuple[str, int]] = []

    def port_in_use(host: str, port: int) -> bool:
        checked.append((host, port))
        return False

    monkeypatch.setattr(launcher, "port_in_use", port_in_use)
    return checked


class Terminal:
    """An interactive terminal: hidden input (``getpass``) and visible input (``input``)."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch, steps: list[str]) -> None:
        self.steps = steps
        self.prompts: list[str] = []
        self.answers: list[str | BaseException] = []
        monkeypatch.setattr(launcher, "_interactive", lambda: True)
        monkeypatch.setattr(launcher, "getpass", self.hidden)
        monkeypatch.setattr(builtins, "input", self.visible)

    def _answer(self, prompt: str, kind: str) -> str:
        self.prompts.append(prompt)
        self.steps.append(kind)
        answer = self.answers.pop(0)
        if isinstance(answer, BaseException):
            raise answer
        return answer

    def hidden(self, prompt: str = "") -> str:
        return self._answer(prompt, "getpass")

    def visible(self, prompt: str = "") -> str:
        return self._answer(prompt, "input")


@pytest.fixture
def terminal(monkeypatch: pytest.MonkeyPatch, steps: list[str]) -> Terminal:
    return Terminal(monkeypatch, steps)


@pytest.fixture
def process_environment(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> pytest.MonkeyPatch:
    """``os.environ`` without gateway settings, restored after the test; ``tmp_path`` is the
    package folder (the start scripts change into it before ``gateway-start`` runs)."""
    for name in sorted({*os.environ, *LAUNCHER_VARIABLES}):
        if name.startswith("GATEWAY_"):
            # setenv first, so that the monkeypatch restores names that main() sets later.
            monkeypatch.setenv(name, "")
            monkeypatch.delenv(name)
    monkeypatch.chdir(tmp_path)
    return monkeypatch


# --- arguments -------------------------------------------------------------------------------


def test_version_is_printed_without_touching_anything(
    tmp_path: Path, steps: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    environ: dict[str, str] = {}
    assert launcher.prepare(["--version"], environ, tmp_path) == 0
    assert capsys.readouterr().out == f"Gateway AI {PRODUCT_VERSION}\n"
    assert PRODUCT_VERSION == "0.1.0-beta.1"
    assert steps == []
    assert environ == {}
    assert not (tmp_path / "var").exists()


#: The exact lines of a refused command line (the tester guide quotes them).
USAGE_LINE = "Aufruf: sh starten.sh [--port N] [--openai] [--anthropic]  (Windows: starten.cmd ...)"
PORT_REFUSAL = (
    "Gateway AI startet nicht: ungültige Angabe (--port braucht eine Portnummer von 1 bis 65535)."
)
OTHER_REFUSAL = (
    "Gateway AI startet nicht: ungültige Angabe (unbekannte oder unvollständige Angabe)."
)
KEY_HINT = (
    "Geben Sie Schlüssel nie beim Start mit ein: --openai und --anthropic fragen verdeckt danach."
)
#: Stands in for anything typed on the command line, a key for example; never key-shaped.
TYPED_MARKER = "NICHT-AUSGEBEN-4711"


def refused_output(
    argv: list[str], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> tuple[str, str]:
    """stdout and stderr of a command line that the launcher refuses with exit code 2."""
    with pytest.raises(SystemExit) as info:
        launcher.prepare(argv, {}, tmp_path)
    assert info.value.code == launcher.REFUSED
    captured = capsys.readouterr()
    return captured.out, captured.err


@pytest.mark.parametrize(
    ("argv", "refusal"),
    [
        (["--port", "0"], PORT_REFUSAL),
        (["--port", "65536"], PORT_REFUSAL),
        (["--port", "80a"], PORT_REFUSAL),
        (["--port", "123456"], PORT_REFUSAL),
        (["--port"], PORT_REFUSAL),
        (["--port", "--openai"], PORT_REFUSAL),
        (["--por", "8080"], OTHER_REFUSAL),
        (["--bogus"], OTHER_REFUSAL),
        (["8080"], OTHER_REFUSAL),
        (["--version=1"], OTHER_REFUSAL),
    ],
    ids=[
        "zero",
        "too-high",
        "not-a-number",
        "too-long",
        "no-value",
        "option-as-value",
        "abbreviated",
        "unknown",
        "bare",
        "value-for-a-flag",
    ],
)
def test_invalid_arguments_are_refused_before_anything_happens(
    argv: list[str],
    refusal: str,
    tmp_path: Path,
    steps: list[str],
    capsys: pytest.CaptureFixture[str],
) -> None:
    out, err = refused_output(argv, tmp_path, capsys)
    # The fixed usage line, one fixed reason and the hint on keys; nothing of argparse.
    assert err == f"{USAGE_LINE}\n{refusal}\n{KEY_HINT}\n"
    assert out == ""
    assert steps == []
    assert not (tmp_path / "var").exists()


@pytest.mark.parametrize(
    "argv",
    [
        [TYPED_MARKER],
        ["--openai", TYPED_MARKER],
        ["--anthropic-key", TYPED_MARKER],
        [f"--foo={TYPED_MARKER}"],
        [f"--openai={TYPED_MARKER}"],
        [f"--anthropic={TYPED_MARKER}"],
        ["--port", TYPED_MARKER],
        [f"--port={TYPED_MARKER}"],
        ["--port", "8080", TYPED_MARKER],
        # argparse may not complete abbreviations here (allow_abbrev=False): refused as unknown.
        [f"--opena={TYPED_MARKER}"],
        ["--anthrop", TYPED_MARKER],
        ["--", TYPED_MARKER],
        [f"-x{TYPED_MARKER}"],
    ],
    ids=[
        "unknown-argument",
        "value-after-openai",
        "unknown-option-with-value",
        "unknown-option-with-attached-value",
        "openai-with-attached-value",
        "anthropic-with-attached-value",
        "port-value",
        "port-attached-value",
        "extra-argument",
        "abbreviation-with-attached-value",
        "abbreviation-with-value",
        "after-double-dash",
        "short-option-with-attached-value",
    ],
)
def test_a_refusal_never_repeats_what_was_typed(
    argv: list[str], tmp_path: Path, steps: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    out, err = refused_output(argv, tmp_path, capsys)
    assert TYPED_MARKER not in out + err
    assert err.splitlines()[0] == USAGE_LINE
    assert err.splitlines()[1:] in ([PORT_REFUSAL, KEY_HINT], [OTHER_REFUSAL, KEY_HINT])
    assert steps == []


def test_help_is_german(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("COLUMNS", "200")
    with pytest.raises(SystemExit) as info:
        launcher.prepare(["--help"], {}, tmp_path)
    assert info.value.code == 0
    out = capsys.readouterr().out
    assert out.startswith("Aufruf: sh starten.sh")
    assert "Optionen:" in out
    assert "--openai" in out
    assert "--anthropic" in out
    assert "nur mit erfundenen Daten" in out


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("1", 1), ("8080", 8080), (" 8181 ", 8181), ("65535", 65535), ("08080", 8080)],
)
def test_port_numbers_are_parsed(raw: str, expected: int) -> None:
    assert launcher.parse_port(raw) == expected


@pytest.mark.parametrize("raw", ["", "0", "65536", "-1", "+80", "80.0", "123456", "\u0661\u0662"])
def test_other_port_values_are_refused(raw: str) -> None:
    with pytest.raises(ValueError) as info:
        launcher.parse_port(raw)
    assert info.value.args == (raw,)


# --- var/demo.env ----------------------------------------------------------------------------


def test_first_start_creates_the_file_and_prints_the_password_once(
    tmp_path: Path, steps: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    environ: dict[str, str] = {}
    assert launcher.prepare([], environ, tmp_path) is None
    path = tmp_path / "var" / "demo.env"
    text = path.read_text(encoding="ascii")
    login, pepper = launcher.parse_demo_env(text, "test")
    # Exactly the format of scripts/demo.sh.
    assert text == env_text(login, pepper)
    assert re.fullmatch(r"[A-Za-z0-9]{20}", login)
    assert re.fullmatch(r"[A-Za-z0-9]{48}", pepper)
    assert environ == {"GATEWAY_PORT": "8080", ADMIN: login, PEPPER: pepper}
    out, err = capsys.readouterr()
    assert out.count(login) == 1
    assert f"Neues Passwort für die Anmeldung in der Konsole: {login}\n" in out
    assert login not in err
    assert pepper not in out + err
    assert f"Gateway AI {PRODUCT_VERSION} (Beta: nur mit erfundenen Daten testen)" in out
    assert "Konsole im Browser: http://127.0.0.1:8080/" in out
    assert "Beenden mit Ctrl+C" in out
    # Core dumps off before the values exist (INV-20).
    assert steps == ["harden", "random_text(20)", "random_text(48)"]


@POSIX_ONLY
def test_new_file_and_folder_are_private(tmp_path: Path) -> None:
    assert launcher.prepare([], {}, tmp_path) is None
    assert mode_of(tmp_path / "var") == 0o700
    assert mode_of(tmp_path / "var" / "demo.env") == 0o600


@POSIX_ONLY
def test_existing_file_and_folder_are_made_private(tmp_path: Path) -> None:
    path = write_env(tmp_path, env_text(), mode=0o644)
    os.chmod(path.parent, 0o744)
    assert launcher.prepare([], {}, tmp_path) is None
    assert mode_of(path.parent) == 0o700
    assert mode_of(path) == 0o600


def test_later_start_reads_the_file_and_does_not_print_the_password(
    tmp_path: Path, steps: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    assert launcher.prepare([], {}, tmp_path) is None
    path = tmp_path / "var" / "demo.env"
    first = path.read_bytes()
    login, pepper = launcher.parse_demo_env(first.decode("ascii"), "test")
    capsys.readouterr()
    steps.clear()
    # The file wins over values in the environment, so console and gateway always agree.
    environ = {ADMIN: "-".join(("other", "login", "0002"))}
    assert launcher.prepare([], environ, tmp_path) is None
    assert path.read_bytes() == first
    assert environ[ADMIN] == login
    assert environ[PEPPER] == pepper
    out, err = capsys.readouterr()
    assert login not in out + err
    assert pepper not in out + err
    assert f"Passwort für die Anmeldung: in {path}, Zeile {ADMIN}." in out
    assert steps == ["harden"]


@pytest.mark.parametrize(
    "content",
    [
        env_text(),
        env_text(newline="\r\n"),
        f"# Kommentar\n\n{env_text()}\n",
        f"{PEPPER}={PEPPER_VALUE}\n{ADMIN}={LOGIN_VALUE}",
    ],
    ids=["demo-sh", "crlf", "comment-and-blank-lines", "other-order-no-final-newline"],
)
def test_existing_file_is_read_without_new_values(
    content: str, tmp_path: Path, steps: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    path = write_env(tmp_path, content)
    environ: dict[str, str] = {}
    assert launcher.prepare([], environ, tmp_path) is None
    assert environ[ADMIN] == LOGIN_VALUE
    assert environ[PEPPER] == PEPPER_VALUE
    assert path.read_bytes() == content.encode("utf-8")
    out, err = capsys.readouterr()
    assert LOGIN_VALUE not in out + err
    assert PEPPER_VALUE not in out + err
    assert steps == ["harden"]


@pytest.mark.parametrize(
    "content",
    [
        env_text() + "GATEWAY_OTHER=wert\n",
        "export " + env_text(),
        env_text() + f"{ADMIN}={LOGIN_VALUE}\n",
        f"{ADMIN}={LOGIN_VALUE}\n",
        f"{PEPPER}={PEPPER_VALUE}\n",
        env_text(login=f"{LOGIN_VALUE} x"),
        env_text(login=f"${LOGIN_VALUE}"),
        env_text(login=f'"{LOGIN_VALUE}"'),
        env_text(login=f"'{LOGIN_VALUE}'"),
        env_text(login=""),
        f"{ADMIN} = {LOGIN_VALUE}\n{PEPPER}={PEPPER_VALUE}\n",
        f" {ADMIN}={LOGIN_VALUE}\n{PEPPER}={PEPPER_VALUE}\n",
        "",
        env_text().encode("utf-8") + b"\xff\n",
        env_text() + "#" * launcher.MAX_ENV_FILE_BYTES,
    ],
    ids=[
        "unknown-key",
        "export-prefix",
        "duplicate",
        "pepper-missing",
        "login-missing",
        "space-in-value",
        "dollar",
        "double-quotes",
        "single-quotes",
        "empty-value",
        "spaces-around-equals",
        "leading-space",
        "empty-file",
        "not-utf-8",
        "too-large",
    ],
)
def test_unreadable_file_stops_the_start_without_showing_its_content(
    content: str | bytes,
    tmp_path: Path,
    steps: list[str],
    capsys: pytest.CaptureFixture[str],
) -> None:
    path = write_env(tmp_path, content)
    before = path.read_bytes()
    environ: dict[str, str] = {}
    assert launcher.prepare([], environ, tmp_path) == launcher.REFUSED
    out, err = capsys.readouterr()
    assert err.startswith("Gateway AI startet nicht: ")
    assert str(path) in err
    assert LOGIN_VALUE not in out + err
    assert PEPPER_VALUE not in out + err
    assert environ == {}
    assert path.read_bytes() == before
    assert steps == ["harden"]


def test_folder_in_place_of_the_file_stops_the_start(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "var" / "demo.env").mkdir(parents=True)
    assert launcher.prepare([], {}, tmp_path) == launcher.REFUSED
    assert "ist keine normale Datei" in capsys.readouterr().err


def test_error_messages_name_the_line_never_the_content() -> None:
    text = env_text() + f"{ADMIN}x{LOGIN_VALUE}\n"
    with pytest.raises(launcher.LaunchError) as info:
        launcher.parse_demo_env(text, "var/demo.env")
    message = str(info.value)
    assert message.startswith("var/demo.env, Zeile 3, ist nicht lesbar.")
    assert LOGIN_VALUE not in message


@pytest.mark.parametrize(
    ("content", "missing"),
    [
        (f"{ADMIN}={LOGIN_VALUE}\n", f"{PEPPER} fehlt."),
        ("# leer\n", f"{ADMIN} und {PEPPER} fehlen."),
    ],
)
def test_missing_keys_are_named(content: str, missing: str) -> None:
    with pytest.raises(launcher.LaunchError) as info:
        launcher.parse_demo_env(content, "var/demo.env")
    assert str(info.value) == f"var/demo.env: {missing}"


def test_messages_use_swiss_spelling() -> None:
    assert "\u00df" not in Path(launcher.__file__).read_text(encoding="utf-8")


@pytest.mark.skipif(shutil.which("sh") is None, reason="needs a POSIX shell")
def test_file_of_scripts_demo_sh_and_file_of_the_launcher_are_the_same_format(
    tmp_path: Path,
) -> None:
    # scripts/demo.sh writes the file with this printf ...
    write = f"printf '{ADMIN}=%s\\n{PEPPER}=%s\\n'"
    assert f'{write} "$password" "$pepper" > "$ENV_FILE"' in (
        REPO_ROOT / "scripts" / "demo.sh"
    ).read_text(encoding="utf-8")
    shell = shutil.which("sh")
    assert shell is not None
    shell_env = {"PATH": os.environ.get("PATH", "")}
    (tmp_path / "var").mkdir()
    subprocess.run(  # noqa: S603 - fixed argv, no shell string from data
        [shell, "-c", f'{write} "$1" "$2" > "$3"', "sh", LOGIN_VALUE, PEPPER_VALUE, "var/demo.env"],
        cwd=tmp_path,
        env=shell_env,
        check=True,
        timeout=30,
    )
    environ: dict[str, str] = {}
    assert launcher.prepare([], environ, tmp_path) is None
    assert (environ[ADMIN], environ[PEPPER]) == (LOGIN_VALUE, PEPPER_VALUE)
    # ... and reads it with "set -a; . var/demo.env": the same values as the launcher.
    other = tmp_path / "other"
    other.mkdir()
    assert launcher.prepare([], {}, other) is None
    read = subprocess.run(  # noqa: S603 - fixed argv, no shell string from data
        [
            shell,
            "-c",
            f'set -a; . "$1"; printf "%s\\n%s\\n" "${ADMIN}" "${PEPPER}"',
            "sh",
            "var/demo.env",
        ],
        cwd=other,
        env=shell_env,
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )
    expected = launcher.parse_demo_env((other / "var" / "demo.env").read_text("ascii"), "test")
    assert tuple(read.stdout.splitlines()) == expected


# --- port -------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("argv", "environ", "expected"),
    [
        ([], {}, 8080),
        ([], {"GATEWAY_PORT": ""}, 8080),
        ([], {"GATEWAY_PORT": "8181"}, 8181),
        ([], {"GATEWAY_PORT": " 8282 "}, 8282),
        (["--port", "8383"], {"GATEWAY_PORT": "8181"}, 8383),
    ],
    ids=["default", "empty", "environment", "environment-with-spaces", "option-wins"],
)
def test_port_comes_from_the_option_then_the_environment_then_the_default(
    argv: list[str],
    environ: dict[str, str],
    expected: int,
    tmp_path: Path,
    checked_ports: list[tuple[str, int]],
) -> None:
    environ = dict(environ)
    assert launcher.prepare(argv, environ, tmp_path) is None
    assert environ["GATEWAY_PORT"] == str(expected)
    assert checked_ports == [("127.0.0.1", expected)]


@pytest.mark.parametrize("raw", ["0", "65536", "80a", "123456", "\u0661\u0662\u0663"])
def test_invalid_gateway_port_stops_the_start(
    raw: str, tmp_path: Path, steps: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    environ = {"GATEWAY_PORT": raw}
    assert launcher.prepare([], environ, tmp_path) == launcher.REFUSED
    err = capsys.readouterr().err
    assert "GATEWAY_PORT muss eine Portnummer zwischen 1 und 65535 sein." in err
    assert environ == {"GATEWAY_PORT": raw}
    assert steps == ["harden"]
    assert not (tmp_path / "var").exists()


def test_bind_host_from_the_environment_is_checked_and_shown(
    tmp_path: Path, checked_ports: list[tuple[str, int]], capsys: pytest.CaptureFixture[str]
) -> None:
    environ = {"GATEWAY_BIND_HOST": "::1"}
    assert launcher.prepare(["--port", "8181"], environ, tmp_path) is None
    assert checked_ports == [("::1", 8181)]
    assert "Konsole im Browser: http://[::1]:8181/" in capsys.readouterr().out
    assert environ["GATEWAY_BIND_HOST"] == "::1"


def busy_text(port: int, other: int) -> str:
    """The refusal of a busy port that suggests the free port ``other`` (text of beta.1)."""
    return (
        f"Port {port} ist belegt oder gesperrt, zum Beispiel weil Gateway AI schon läuft oder "
        "ein anderes Programm den Port nutzt. Starten Sie mit einem anderen Port, zum Beispiel "
        f"{other}:\n"
        f"  macOS und Linux: im Terminal im Ordner von Gateway AI: sh starten.sh --port {other}\n"
        "  Windows: im Explorer im Ordner von Gateway AI in die Adresszeile cmd eingeben und "
        f"Enter drücken, dann: starten.cmd --port {other}\n"
        f"Die Konsole ist dann unter http://127.0.0.1:{other}/ erreichbar."
    )


def no_free_port_text(port: int) -> str:
    """The refusal of a busy port when no suggested port is free either."""
    return (
        f"Port {port} ist belegt oder gesperrt, zum Beispiel weil Gateway AI schon läuft oder "
        "ein anderes Programm den Port nutzt. Starten Sie mit einem anderen freien Port zwischen "
        "1024 und 65535 und ersetzen Sie dabei PORT durch die Zahl:\n"
        "  macOS und Linux: im Terminal im Ordner von Gateway AI: sh starten.sh --port PORT\n"
        "  Windows: im Explorer im Ordner von Gateway AI in die Adresszeile cmd eingeben und "
        "Enter drücken, dann: starten.cmd --port PORT\n"
        "Die Konsole ist dann unter http://127.0.0.1:PORT/ erreichbar."
    )


class Probe:
    """Stands in for ``port_in_use``: records host and port, ``busy`` ports are in use."""

    def __init__(self, *busy: int) -> None:
        self.busy = set(busy)
        self.asked: list[tuple[str, int]] = []

    def __call__(self, host: str, port: int) -> bool:
        self.asked.append((host, port))
        return port in self.busy


def test_busy_port_is_reported_with_another_port_before_anything_is_created(
    tmp_path: Path,
    steps: list[str],
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    environ: dict[str, str] = {}
    checked: list[tuple[str, int]] = []
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        port = listener.getsockname()[1]

        def port_in_use(host: str, candidate: int) -> bool:
            # The real check for the listening port; the suggested ports count as free.
            checked.append((host, candidate))
            return REAL_PORT_IN_USE(host, candidate) if candidate == port else False

        monkeypatch.setattr(launcher, "port_in_use", port_in_use)
        assert launcher.prepare(["--port", str(port)], environ, tmp_path) == launcher.REFUSED
    err = capsys.readouterr().err
    assert err == f"Gateway AI startet nicht: {busy_text(port, 8090)}\n"
    # The suggestion is checked on the same host before it is named.
    assert checked == [("127.0.0.1", port), ("127.0.0.1", 8090)]
    assert environ == {}
    assert steps == ["harden"]
    # The one-time display of a new password is not used up by a refused start.
    assert not (tmp_path / "var").exists()


def test_busy_port_message_checks_the_suggestions_on_the_bind_host(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    probe = Probe(8181, 8090)
    monkeypatch.setattr(launcher, "port_in_use", probe)
    environ = {"GATEWAY_BIND_HOST": "::1"}
    assert launcher.prepare(["--port", "8181"], environ, tmp_path) == launcher.REFUSED
    assert capsys.readouterr().err == f"Gateway AI startet nicht: {busy_text(8181, 8091)}\n"
    assert probe.asked == [("::1", 8181), ("::1", 8090), ("::1", 8091)]


def test_free_port_is_free() -> None:
    assert REAL_PORT_IN_USE("127.0.0.1", free_port()) is False


def test_busy_suggestion_is_skipped_for_the_next_free_one() -> None:
    probe = Probe(8090)
    assert launcher.busy_port_message(8080, "127.0.0.1", probe) == busy_text(8080, 8091)
    assert probe.asked == [("127.0.0.1", 8090), ("127.0.0.1", 8091)]


def test_busy_alternative_port_never_suggests_itself() -> None:
    probe = Probe()
    text = launcher.busy_port_message(8090, "127.0.0.1", probe)
    assert text == busy_text(8090, 8091)
    assert ("127.0.0.1", 8090) not in probe.asked
    assert "--port 8090" not in text


def test_far_suggestions_follow_when_the_near_ones_are_busy() -> None:
    probe = Probe(8090, 8091, 18080)
    assert launcher.busy_port_message(8080, "127.0.0.1", probe) == busy_text(8080, 28080)
    assert [port for _, port in probe.asked] == [8090, 8091, 18080, 28080]


def test_without_a_free_suggestion_the_tester_chooses_the_port() -> None:
    probe = Probe(*launcher.ALTERNATIVE_PORTS)
    assert launcher.busy_port_message(8080, "127.0.0.1", probe) == no_free_port_text(8080)
    assert [port for _, port in probe.asked] == [8090, 8091, 18080, 28080]
    # The same when the busy port is one of the suggestions.
    assert launcher.busy_port_message(18080, "127.0.0.1", probe) == no_free_port_text(18080)


# --- console folder and environment ------------------------------------------------------------


def test_console_folder_of_the_package_is_used(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    dist = tmp_path / "apps" / "web" / "dist"
    dist.mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html>", encoding="utf-8")
    environ: dict[str, str] = {}
    assert launcher.prepare([], environ, tmp_path) is None
    assert environ["GATEWAY_WEB_DIST"] == str(dist.resolve())
    assert "Konsole fehlt" not in capsys.readouterr().err


def test_missing_console_is_reported_and_only_the_api_starts(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "apps" / "web" / "dist").mkdir(parents=True)
    environ: dict[str, str] = {}
    assert launcher.prepare([], environ, tmp_path) is None
    assert "GATEWAY_WEB_DIST" not in environ
    assert "Hinweis: Die Konsole fehlt" in capsys.readouterr().err


def test_console_folder_from_the_environment_is_kept(tmp_path: Path) -> None:
    dist = tmp_path / "apps" / "web" / "dist"
    dist.mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html>", encoding="utf-8")
    own = str(tmp_path / "eigene-konsole")
    environ = {"GATEWAY_WEB_DIST": own}
    assert launcher.prepare([], environ, tmp_path) is None
    assert environ["GATEWAY_WEB_DIST"] == own


def test_only_the_documented_variables_change(tmp_path: Path) -> None:
    before = {
        "GATEWAY_ALLOWED_HOSTS": "localhost",
        "GATEWAY_DATABASE_PATH": "var/beispiel.sqlite3",
        "LANG": "de_CH.UTF-8",
    }
    environ = dict(before)
    assert launcher.prepare([], environ, tmp_path) is None
    assert set(environ) - set(before) == {"GATEWAY_PORT", ADMIN, PEPPER}
    assert {key: environ[key] for key in before} == before


# --- providers --------------------------------------------------------------------------------


def test_provider_key_and_model_are_asked_in_the_terminal_and_never_shown(
    tmp_path: Path, terminal: Terminal, steps: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    terminal.answers = [f" {PROVIDER_ENTRY} ", MODEL_VALUE]
    environ: dict[str, str] = {}
    assert launcher.prepare(["--openai"], environ, tmp_path) is None
    assert environ["GATEWAY_ALLOW_REAL_PROVIDERS"] == "true"
    assert environ["GATEWAY_OPENAI_API_KEY"] == PROVIDER_ENTRY
    assert environ["GATEWAY_OPENAI_MODEL"] == MODEL_VALUE
    assert "GATEWAY_ANTHROPIC_API_KEY" not in environ
    assert terminal.prompts == [
        "OpenAI-Schlüssel (die Eingabe bleibt unsichtbar): ",
        launcher.MODEL_PROMPT,
    ]
    out, err = capsys.readouterr()
    assert PROVIDER_ENTRY not in out + err
    assert "«OpenAI aktivieren» anhaken und «Speichern» wählen" in out
    assert "nur mit erfundenen Daten" in out
    # Never on disk.
    assert PROVIDER_ENTRY not in (tmp_path / "var" / "demo.env").read_text(encoding="ascii")
    # Core dumps off before the key is typed in (INV-20).
    assert steps == ["harden", "getpass", "input", "random_text(20)", "random_text(48)"]


def test_both_providers_are_asked_one_after_the_other(
    tmp_path: Path, terminal: Terminal, capsys: pytest.CaptureFixture[str]
) -> None:
    terminal.answers = [PROVIDER_ENTRY, MODEL_VALUE, OTHER_PROVIDER_ENTRY, OTHER_MODEL_VALUE]
    environ: dict[str, str] = {}
    assert launcher.prepare(["--anthropic", "--openai"], environ, tmp_path) is None
    assert environ["GATEWAY_OPENAI_API_KEY"] == PROVIDER_ENTRY
    assert environ["GATEWAY_OPENAI_MODEL"] == MODEL_VALUE
    assert environ["GATEWAY_ANTHROPIC_API_KEY"] == OTHER_PROVIDER_ENTRY
    assert environ["GATEWAY_ANTHROPIC_MODEL"] == OTHER_MODEL_VALUE
    assert terminal.prompts[2] == "Anthropic-Schlüssel (die Eingabe bleibt unsichtbar): "
    out, err = capsys.readouterr()
    assert PROVIDER_ENTRY not in out + err
    assert OTHER_PROVIDER_ENTRY not in out + err


@pytest.mark.parametrize(
    ("answers", "message"),
    [
        (["  "], "Kein OpenAI-Schlüssel eingegeben. Abgebrochen."),
        ([PROVIDER_ENTRY, " "], "Keine Modell-ID eingegeben. Abgebrochen."),
        ([EOFError()], "Die Eingabe ist zu Ende. Abgebrochen."),
        ([PROVIDER_ENTRY, EOFError()], "Die Eingabe ist zu Ende. Abgebrochen."),
    ],
    ids=["empty-key", "empty-model", "end-of-input", "end-of-input-at-model"],
)
def test_missing_provider_input_stops_the_start(
    answers: list[str | BaseException],
    message: str,
    tmp_path: Path,
    terminal: Terminal,
    capsys: pytest.CaptureFixture[str],
) -> None:
    terminal.answers = list(answers)
    environ: dict[str, str] = {}
    assert launcher.prepare(["--openai"], environ, tmp_path) == launcher.REFUSED
    out, err = capsys.readouterr()
    assert message in err
    assert PROVIDER_ENTRY not in out + err
    assert environ == {}
    assert not (tmp_path / "var").exists()


def test_provider_option_without_a_terminal_is_refused(
    tmp_path: Path, steps: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    environ: dict[str, str] = {}
    assert launcher.prepare(["--anthropic"], environ, tmp_path) == launcher.REFUSED
    assert "--anthropic braucht ein Terminal" in capsys.readouterr().err
    assert environ == {}
    assert steps == ["harden"]
    assert not (tmp_path / "var").exists()


# --- order of the steps and main() ---------------------------------------------------------------


def test_start_stops_when_core_dumps_stay_possible(
    tmp_path: Path,
    steps: list[str],
    terminal: Terminal,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def refuse() -> None:
        steps.append("harden")
        raise ProcessHardeningError("RLIMIT_CORE")

    monkeypatch.setattr(launcher, "disable_core_dumps", refuse)
    terminal.answers = [PROVIDER_ENTRY, MODEL_VALUE]
    environ: dict[str, str] = {}
    assert launcher.prepare(["--openai"], environ, tmp_path) == launcher.REFUSED
    err = capsys.readouterr().err
    assert err.startswith("Gateway AI startet nicht: ")
    assert "RLIMIT_CORE" in err
    assert steps == ["harden"]
    assert terminal.prompts == []
    assert environ == {}
    assert not (tmp_path / "var").exists()


def test_main_starts_the_gateway_with_core_dumps_already_off(
    process_environment: pytest.MonkeyPatch,
    tmp_path: Path,
    steps: list[str],
    capsys: pytest.CaptureFixture[str],
) -> None:
    seen: dict[str, Any] = {}

    def run_gateway(**kwargs: Any) -> None:
        steps.append("run_gateway")
        seen.update(kwargs)
        seen["port"] = os.environ.get("GATEWAY_PORT")
        seen["login"] = os.environ.get(ADMIN)

    process_environment.setattr(launcher, "run_gateway", run_gateway)
    assert launcher.main(["--port", "8181"]) == 0
    text = (tmp_path / "var" / "demo.env").read_text(encoding="ascii")
    login, _ = launcher.parse_demo_env(text, "test")
    assert seen == {"core_dumps_disabled": True, "port": "8181", "login": login}
    assert steps == ["harden", "random_text(20)", "random_text(48)", "run_gateway"]
    out = capsys.readouterr().out
    assert out.index("Beenden mit Ctrl+C") < out.index("Gateway AI ist beendet.")
    assert out.endswith("Gateway AI ist beendet.\n")


def test_main_returns_the_exit_code_of_a_refused_start(
    process_environment: pytest.MonkeyPatch, steps: list[str]
) -> None:
    process_environment.setenv("GATEWAY_PORT", "kein-port")
    assert launcher.main([]) == launcher.REFUSED
    assert "run_gateway" not in steps


def test_main_version_starts_nothing(
    process_environment: pytest.MonkeyPatch, steps: list[str], tmp_path: Path
) -> None:
    assert launcher.main(["--version"]) == 0
    assert steps == []
    assert not (tmp_path / "var").exists()


def test_main_ends_quietly_on_ctrl_c_at_the_prompt(
    process_environment: pytest.MonkeyPatch,
    terminal: Terminal,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    terminal.answers = [KeyboardInterrupt()]
    assert launcher.main(["--openai"]) == launcher.INTERRUPTED
    assert capsys.readouterr().err.endswith("\nAbgebrochen.\n")
    assert not (tmp_path / "var").exists()


@pytest.mark.skipif(not hasattr(signal, "SIGUSR1"), reason="stands in for SIGBREAK on POSIX")
def test_ctrl_break_is_handled_like_ctrl_c(monkeypatch: pytest.MonkeyPatch) -> None:
    stand_in = signal.SIGUSR1
    before = signal.getsignal(stand_in)
    monkeypatch.setattr(signal, "SIGBREAK", stand_in, raising=False)
    try:
        launcher.break_like_ctrl_c()
        assert signal.getsignal(stand_in) is signal.default_int_handler
    finally:
        signal.signal(stand_in, before)


def test_without_sigbreak_no_handler_changes(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delattr(signal, "SIGBREAK", raising=False)
    before = {sig: signal.getsignal(sig) for sig in signal.valid_signals()}
    launcher.break_like_ctrl_c()
    assert {sig: signal.getsignal(sig) for sig in signal.valid_signals()} == before


def test_console_script_gateway_start_is_main() -> None:
    [entry] = metadata.entry_points(group="console_scripts", name="gateway-start")
    assert entry.value == "gateway.launcher:main"
    assert entry.load() is launcher.main


# --- imports and the real start in a child process ----------------------------------------------

#: The launcher imports at module level only these gateway modules, all stdlib-only.
GATEWAY_IMPORTS = {"gateway.main", "gateway.platform.process_hardening", "gateway.version"}


def test_launcher_imports_only_the_standard_library_and_stdlib_only_gateway_modules() -> None:
    tree = ast.parse(Path(launcher.__file__).read_text(encoding="utf-8"))
    imported: set[str] = set()
    for node in tree.body:
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.add(node.module or "")
    outside = {name for name in imported if name.split(".")[0] not in sys.stdlib_module_names}
    assert outside == GATEWAY_IMPORTS
    nested = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Import | ast.ImportFrom) and node not in tree.body
    ]
    assert nested == []


IMPORT_CHILD = """
import json, sys
import gateway.launcher
print(json.dumps(sorted(name for name in MODULES if name in sys.modules)))
"""


def test_importing_the_launcher_loads_no_part_of_the_web_stack() -> None:
    result = subprocess.run(  # noqa: S603 - the test interpreter with a fixed script
        [sys.executable, "-c", f"MODULES = {LOADED_AFTER_HARDENING!r}\n{IMPORT_CHILD}"],
        env=child_environment(),
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == []


#: Runs in a child process in an empty package folder: raise the inherited soft core limit to
#: the hard limit, start ``gateway.launcher.main`` and record which web modules are loaded when
#: the hardening starts and the state at the moment uvicorn would open the port. Nothing binds.
#: The state goes to a file: stdout carries the banner with the new password.
START_CHILD = """
import ctypes, json, pathlib, resource, sys
_, hard = resource.getrlimit(resource.RLIMIT_CORE)
resource.setrlimit(resource.RLIMIT_CORE, (hard, hard))
from gateway import launcher
state = {}
harden = launcher.disable_core_dumps
def report(server, sockets=None):
    state["limit"] = list(resource.getrlimit(resource.RLIMIT_CORE))
    if sys.platform.startswith("linux"):
        state["dumpable"] = ctypes.CDLL(None, use_errno=True).prctl(3, 0, 0, 0, 0)
    state["port"] = server.config.port
    state["host"] = server.config.host
    server.started = True
def harden_and_watch():
    state["loaded"] = sorted(name for name in MODULES if name in sys.modules)
    harden()
    import uvicorn
    uvicorn.Server.run = report
launcher.disable_core_dumps = harden_and_watch
code = launcher.main(["--port", PORT])
pathlib.Path("state.json").write_text(json.dumps(state))
sys.exit(code)
"""


@POSIX_ONLY
def test_started_launcher_has_core_limit_zero_and_is_not_dumpable(tmp_path: Path) -> None:
    port = free_port()
    script = f"MODULES = {LOADED_AFTER_HARDENING!r}\nPORT = {str(port)!r}\n{START_CHILD}"
    result = subprocess.run(  # noqa: S603 - the test interpreter with a fixed script
        [sys.executable, "-c", script],
        cwd=tmp_path,
        env=child_environment(),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    # stderr only: stdout holds the new password of this throwaway folder.
    assert result.returncode == 0, result.stderr
    state = json.loads((tmp_path / "state.json").read_text(encoding="utf-8"))
    assert state["loaded"] == []
    assert state["limit"] == [0, 0]
    if sys.platform.startswith("linux"):
        assert state["dumpable"] == 0
    assert state["port"] == port
    assert state["host"] == "127.0.0.1"
    assert mode_of(tmp_path / "var" / "demo.env") == 0o600
    assert "Gateway AI ist beendet." in result.stdout
