#!/usr/bin/env python3
"""Smoke test of a built beta package (standard library only).

    python scripts/beta_smoke.py --release-dir <dir> --format zip|tar.gz --port <n>
        [--workdir <dir>] [--start-timeout 600]

Runs what a tester does, on the platform it runs on:

1. checks the archive against ``SHA256SUMS`` (every other file of the release folder must be
   listed and match) and unpacks it member by member: no absolute path, no ``..``, no link,
   nothing outside the single top folder; ``starten.sh`` gets its exec bit back on POSIX;
2. starts the package with its start script (``sh starten.sh --port N``, on Windows
   ``cmd.exe /d /c starten.cmd --port N`` with ``GATEWAY_NO_PAUSE=1``) and waits for
   ``/health/live`` and ``/health/ready``;
3. checks over HTTP, like the console in a browser (session cookie, ``X-CSRF-Token``,
   ``Origin``, ``Sec-Fetch-Site``) and like an API client (gateway key): console and asset,
   login, privacy preview, chat with the demo provider, a blocked request, a gateway key from
   creation to revocation, logout;
4. stops the gateway like Ctrl+C (POSIX: SIGINT to the process group, Windows:
   CTRL_BREAK_EVENT), forces it after 20 seconds, checks that the port is free, starts it again
   and checks that the second start keeps the password and does not show it.

Each check prints one line, ``PASS <name>`` or ``FAIL <name>: <reason>``; reasons never contain
a secret or a text. The output of the start scripts goes to ``start-1.log`` and
``start-2.log`` in the work folder, never to stdout. After a failure the last lines of the log
are printed with the admin password, the key pepper and the issued gateway key replaced by
``***`` and every line that mentions a password dropped. A character that stdout cannot encode
(a Windows runner writes in its ANSI code page) is printed as an escape. Only synthetic data.

SIGTERM and, on POSIX, SIGHUP end the run like a failed check: the gateway, which runs in its
own session or process group and does not get the signal, is stopped first.

Exit codes: 0 every check passed, 1 a check failed, 2 wrong arguments, 128 + the number of the
signal that ended the run.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import http.client
import io
import json
import os
import re
import shutil
import signal
import socket
import stat
import subprocess
import sys
import tarfile
import tempfile
import time
import zipfile
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import IO, Any, NoReturn

HOST = "127.0.0.1"
PRODUCT = "gateway-ai"
CHECKSUMS = "SHA256SUMS"
FORMATS = {"zip": ".zip", "tar.gz": ".tar.gz"}
CHECKSUM_LINE = re.compile(r"([0-9a-f]{64})  ([A-Za-z0-9][A-Za-z0-9._+-]*)")
VERSION = r"\d+\.\d+\.\d+(?:-(?:alpha|beta|rc)\.\d+)?"
#: Files a tester needs, below the top folder.
REQUIRED_FILES = (
    "starten.sh",
    "starten.cmd",
    "LIESMICH.txt",
    "TESTANLEITUNG.md",
    "pyproject.toml",
    "uv.lock",
    ".python-version",
    "README.md",
    "apps/gateway/pyproject.toml",
    "packages/privacy/pyproject.toml",
    "packages/inference/pyproject.toml",
    "tools/fake_provider/pyproject.toml",
    "apps/web/dist/index.html",
)
#: Never in the package (``scripts/build_release.py`` refuses them).
FORBIDDEN_PARTS = frozenset({".git", "node_modules", "var", ".venv", "__pycache__", "tests"})
MAX_UNPACKED_BYTES = 512 * 1024 * 1024
STOP_SECONDS = 20
PORT_FREE_SECONDS = 15
LOG_TAIL_LINES = 40
REQUEST_SECONDS = 60
PASSWORD_WORD = re.compile("passwor", re.IGNORECASE)
#: Child environment: no settings of this process reach the package (it brings its own). The
#: start scripts clear the same variables (tests/unit/release/test_start_scripts.py).
DROPPED_VARIABLES = ("VIRTUAL_ENV", "UV_PROJECT_ENVIRONMENT", "PYTHONPATH", "PYTHONHOME")
ENV_KEYS = ("GATEWAY_ADMIN_PASSWORD", "GATEWAY_KEY_PEPPER")
#: Signals that end the run like a failed check (``timeout``, ``kill``, a stopped job, a closed
#: terminal), so that the gateway is stopped; SIGHUP exists on POSIX only.
STOP_SIGNALS = tuple(
    getattr(signal, name) for name in ("SIGTERM", "SIGHUP") if hasattr(signal, name)
)

# Synthetic texts of tests/fixtures/demo/scenarios.json (the package has no fixtures).
PERSON_AND_EMAIL = "Bitte schreibe an Frau Anna Beispiel (anna.beispiel@example.com)."
IBAN_AND_PERSON = (
    "Bitte überweisen Sie das Honorar an Herr Hans Muster, IBAN CH93 0076 2011 6238 5295 7."
)
BLOCKED_TEXT = "Die AHV-Nummer der neuen Mitarbeiterin lautet 756.1234.5678.97."
RAW_VALUES = (
    "Anna Beispiel",
    "anna.beispiel@example.com",
    "Hans Muster",
    "CH93 0076 2011 6238 5295 7",
)


class SmokeError(Exception):
    """A check failed; the message is short and never contains a secret or a text."""


# --- release folder and archive ------------------------------------------------------------------


def parse_checksums(text: str) -> dict[str, str]:
    """``<sha256>  <file name>`` per line → {file name: sha256}; anything else is refused."""
    entries: dict[str, str] = {}
    for number, line in enumerate(text.splitlines(), start=1):
        match = CHECKSUM_LINE.fullmatch(line)
        if match is None:
            raise SmokeError(f"{CHECKSUMS} line {number} is not '<sha256>  <file name>'")
        digest, name = match.groups()
        if name in entries:
            raise SmokeError(f"{CHECKSUMS} lists {name} twice")
        entries[name] = digest
    if not entries:
        raise SmokeError(f"{CHECKSUMS} is empty")
    return entries


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def find_archive(release_dir: Path, archive_format: str) -> tuple[Path, str]:
    """The one package archive of the format and its version."""
    suffix = FORMATS[archive_format]
    pattern = re.compile(rf"{PRODUCT}-({VERSION}){re.escape(suffix)}")
    found = [
        (path, match.group(1))
        for path in sorted(release_dir.iterdir())
        if (match := pattern.fullmatch(path.name)) is not None
    ]
    if len(found) != 1:
        raise SmokeError(f"expected one {PRODUCT}-<version>{suffix}, found {len(found)}")
    return found[0]


def verify_release(release_dir: Path, archive: Path) -> None:
    """Every file of the release folder is listed in ``SHA256SUMS`` and matches it."""
    try:
        entries = parse_checksums((release_dir / CHECKSUMS).read_text(encoding="ascii"))
    except (OSError, UnicodeDecodeError) as error:
        raise SmokeError(f"{CHECKSUMS} is not readable ({type(error).__name__})") from None
    files = {path.name for path in release_dir.iterdir() if path.is_file()} - {CHECKSUMS}
    if archive.name not in entries:
        raise SmokeError(f"{archive.name} is not listed in {CHECKSUMS}")
    unlisted = sorted(files - set(entries))
    if unlisted:
        raise SmokeError(f"{unlisted[0]} is not listed in {CHECKSUMS}")
    for name, digest in sorted(entries.items()):
        path = release_dir / name
        if name not in files:
            raise SmokeError(f"{name} is listed in {CHECKSUMS} but missing")
        if sha256(path) != digest:
            raise SmokeError(f"{name} does not match {CHECKSUMS}")


def member_path(name: str, top: str) -> PurePosixPath:
    """The checked path of an archive member: relative, without ``..``, inside ``top``."""
    if not name or "\\" in name or "\x00" in name:
        raise SmokeError("archive member with an unusable name")
    if name.startswith("/") or re.match(r"[A-Za-z]:", name):
        raise SmokeError("archive member with an absolute path")
    path = PurePosixPath(name)
    if ".." in path.parts:
        raise SmokeError("archive member with '..' in its path")
    if path.parts[0] != top:
        raise SmokeError(f"archive member outside the top folder {top}")
    return path


def _target(destination: Path, path: PurePosixPath) -> Path:
    target = destination.joinpath(*path.parts)
    if not target.resolve().is_relative_to(destination.resolve()):
        raise SmokeError("archive member outside the work folder")
    return target


def _make_folder(target: Path) -> None:
    try:
        target.mkdir(parents=True, exist_ok=True)
    except OSError:  # a file of the archive has the name of this folder
        raise SmokeError("archive member clashes with another member") from None


def _write_member(target: Path, source: IO[bytes], budget: list[int], mode: int) -> None:
    """Write one file; on POSIX it gets the exec bits it has in the archive (``starten.sh``)."""
    _make_folder(target.parent)
    try:
        handle = target.open("xb")
    except FileExistsError:
        raise SmokeError("archive lists a file twice") from None
    except OSError:
        raise SmokeError("archive member clashes with another member") from None
    with handle:
        for block in iter(lambda: source.read(1 << 20), b""):
            budget[0] -= len(block)
            if budget[0] < 0:
                raise SmokeError("archive unpacks to more than the size limit")
            handle.write(block)
    executable = mode & (stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    if os.name == "posix" and executable:
        os.chmod(target, stat.S_IMODE(target.stat().st_mode) | executable)


def extract_zip(archive: Path, destination: Path, top: str) -> None:
    budget = [MAX_UNPACKED_BYTES]
    with zipfile.ZipFile(archive) as package:
        for info in package.infolist():
            path = member_path(info.filename.rstrip("/"), top)
            kind = stat.S_IFMT(info.external_attr >> 16)
            if kind not in (0, stat.S_IFREG, stat.S_IFDIR):
                raise SmokeError("archive member that is not a file or a folder")
            target = _target(destination, path)
            if info.is_dir():
                _make_folder(target)
                continue
            with package.open(info) as source:
                _write_member(target, source, budget, info.external_attr >> 16)


def extract_tar(archive: Path, destination: Path, top: str) -> None:
    budget = [MAX_UNPACKED_BYTES]
    with tarfile.open(archive, "r:gz") as package:
        for member in package:
            path = member_path(member.name.rstrip("/"), top)
            if not (member.isfile() or member.isdir()):
                raise SmokeError("archive member that is not a file or a folder")
            target = _target(destination, path)
            if member.isdir():
                _make_folder(target)
                continue
            source = package.extractfile(member)
            if source is None:
                raise SmokeError("archive file without content")
            with source:
                _write_member(target, source, budget, member.mode)


def unpack(archive: Path, archive_format: str, destination: Path, version: str) -> Path:
    """Unpack into ``destination``; returns the package folder."""
    top = f"{PRODUCT}-{version}"
    if archive_format == "zip":
        extract_zip(archive, destination, top)
    else:
        extract_tar(archive, destination, top)
    return destination / top


def check_package_files(folder: Path) -> None:
    missing = [name for name in REQUIRED_FILES if not (folder / name).is_file()]
    if missing:
        raise SmokeError(f"{missing[0]} is missing")
    for path in folder.rglob("*"):
        parts = path.relative_to(folder).parts
        forbidden = FORBIDDEN_PARTS.intersection(parts)
        if forbidden or path.name == ".env":
            raise SmokeError(f"{'/'.join(parts)} must not be in the package")


# --- secrets in memory -----------------------------------------------------------------------------


def parse_demo_env(text: str) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in text.splitlines():
        key, separator, value = line.partition("=")
        if separator and key in ENV_KEYS and value:
            values[key] = value
    if set(values) != set(ENV_KEYS):
        raise SmokeError("var/demo.env does not hold both values")
    return values


def redact(lines: Iterable[str], secrets: Iterable[str]) -> list[str]:
    """Lines without secrets: each value becomes ``***``, a line naming a password is dropped."""
    values = sorted({secret for secret in secrets if secret}, key=len, reverse=True)
    kept = []
    for line in lines:
        if PASSWORD_WORD.search(line):
            continue
        cleaned = line
        for value in values:
            cleaned = cleaned.replace(value, "***")
        kept.append(cleaned)
    return kept


# --- HTTP -----------------------------------------------------------------------------------------


@dataclass
class Response:
    status: int
    headers: dict[str, str]
    body: bytes

    def json(self) -> Any:
        try:
            return json.loads(self.body)
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise SmokeError(f"HTTP {self.status} answer is not JSON") from None

    def error_code(self) -> object:
        data = self.json()
        error = data.get("error") if isinstance(data, dict) else None
        return error.get("code") if isinstance(error, dict) else None


def cookie_from(header: str) -> tuple[str, str | None]:
    """Name and value of a ``Set-Cookie`` header; ``None`` when the cookie is deleted."""
    pair, *attributes = header.split(";")
    name, _, value = pair.strip().partition("=")
    deleted = value in ("", '""') or any(
        attribute.strip().lower() == "max-age=0" for attribute in attributes
    )
    return name, None if deleted else value


@dataclass
class Client:
    """HTTP client of the smoke test: http.client only, cookies by hand."""

    port: int
    cookies: dict[str, str] = field(default_factory=dict)
    csrf_token: str | None = None

    @property
    def origin(self) -> str:
        return f"http://{HOST}:{self.port}"

    def request(
        self,
        method: str,
        path: str,
        *,
        payload: object | None = None,
        headers: Mapping[str, str] | None = None,
        console: bool = True,
    ) -> Response:
        """``console``: like the console in a browser (cookies, CSRF token, Origin)."""
        sent = {"Accept": "application/json"}
        if console:
            sent.update({"Origin": self.origin, "Sec-Fetch-Site": "same-origin"})
            if self.cookies:
                sent["Cookie"] = "; ".join(
                    f"{name}={value}" for name, value in self.cookies.items()
                )
            if self.csrf_token and method not in ("GET", "HEAD"):
                sent["X-CSRF-Token"] = self.csrf_token
        body = None
        if payload is not None:
            body = json.dumps(payload).encode("utf-8")
            sent["Content-Type"] = "application/json"
        sent.update(headers or {})
        connection = http.client.HTTPConnection(HOST, self.port, timeout=REQUEST_SECONDS)
        try:
            connection.request(method, path, body=body, headers=sent)
            answer = connection.getresponse()
            data = answer.read()
            if console:
                for header in answer.headers.get_all("Set-Cookie") or []:
                    name, value = cookie_from(header)
                    if value is None:
                        self.cookies.pop(name, None)
                    else:
                        self.cookies[name] = value
            received = {key.lower(): value for key, value in answer.getheaders()}
            return Response(answer.status, received, data)
        except (OSError, http.client.HTTPException) as error:
            raise SmokeError(f"{method} {path}: no answer ({type(error).__name__})") from None
        finally:
            connection.close()


def expect(response: Response, status: int, what: str) -> Response:
    if response.status != status:
        raise SmokeError(f"{what}: HTTP {response.status}, expected {status}")
    return response


def without_raw_values(text: str, what: str) -> None:
    if any(value in text for value in RAW_VALUES):
        raise SmokeError(f"{what} contains an original value")


# --- the gateway process --------------------------------------------------------------------------


def port_in_use(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        if os.name != "nt":
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            probe.bind((HOST, port))
        except OSError:
            return True
    return False


def child_environment() -> dict[str, str]:
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith("GATEWAY_") and key not in DROPPED_VARIABLES
    }
    env["GATEWAY_NO_PAUSE"] = "1"
    return env


class Gateway:
    """One start of the package with its start script; output only to the log file."""

    def __init__(self, folder: Path, port: int, log: Path) -> None:
        self.folder = folder
        self.port = port
        self.log = log
        self._log_handle = log.open("wb")
        if os.name == "nt":
            command = ["cmd.exe", "/d", "/c", "starten.cmd", "--port", str(port)]
            options: dict[str, Any] = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP}
        else:
            command = ["sh", "starten.sh", "--port", str(port)]
            options = {"start_new_session": True}
        self.process = subprocess.Popen(
            command,
            cwd=folder,
            env=child_environment(),
            stdin=subprocess.DEVNULL,
            stdout=self._log_handle,
            stderr=subprocess.STDOUT,
            **options,
        )

    def wait_ready(self, timeout: float) -> None:
        deadline = time.monotonic() + timeout
        client = Client(self.port)
        live = False
        while time.monotonic() < deadline:
            code = self.process.poll()
            if code is not None:
                raise SmokeError(f"the start script ended early (exit code {code})")
            with contextlib.suppress(SmokeError):
                path = "/health/ready" if live else "/health/live"
                if client.request("GET", path, console=False).status == 200:
                    if live:
                        return
                    live = True
                    continue
            time.sleep(1)
        raise SmokeError(f"not ready within {timeout:.0f} s")

    def stop(self) -> bool:
        """Stop like Ctrl+C; ``False`` when it had to be forced after 20 seconds."""
        if self.process.poll() is not None:
            return True
        if os.name == "nt":
            self.process.send_signal(signal.CTRL_BREAK_EVENT)
        else:
            with contextlib.suppress(ProcessLookupError):
                os.killpg(self.process.pid, signal.SIGINT)
        try:
            self.process.wait(STOP_SECONDS)
        except subprocess.TimeoutExpired:
            self.force()
            return False
        return True

    def force(self) -> None:
        """End the process group of this start (only processes this script started)."""
        if os.name == "nt":
            subprocess.run(
                ["taskkill", "/PID", str(self.process.pid), "/T", "/F"],
                capture_output=True,
                check=False,
            )
        else:
            with contextlib.suppress(ProcessLookupError, PermissionError):
                os.killpg(self.process.pid, signal.SIGKILL)
        with contextlib.suppress(subprocess.TimeoutExpired):
            self.process.wait(STOP_SECONDS)

    def close(self) -> None:
        # poll() before force(): the process group is only signalled while its leader, the
        # process this script started, has not been reaped, so its id cannot be reused.
        if self.process.poll() is None:
            self.force()
        self._log_handle.close()

    def output(self) -> str:
        self._log_handle.flush()
        return decode_log(self.log.read_bytes())


def decode_log(data: bytes) -> str:
    """The text of a start log; never fails.

    The log mixes encodings: uv writes UTF-8, the gateway on Windows the ANSI code page. Bytes
    that are no UTF-8 become U+FFFD, which no ANSI code page can encode; ``tolerant_output``
    makes printing them safe.
    """
    return data.decode("utf-8", "replace")


def wait_port_free(port: int) -> None:
    deadline = time.monotonic() + PORT_FREE_SECONDS
    while port_in_use(port):
        if time.monotonic() > deadline:
            raise SmokeError(f"port {port} is still in use")
        time.sleep(0.5)


# --- the smoke test ----------------------------------------------------------------------------


class Abort(Exception):
    """A failed check that the next checks depend on."""


#: Unexpected answers (wrong JSON shape) and file errors fail the check instead of ending the
#: script; the reason names the type only (a message could contain a value).
UNEXPECTED = (KeyError, IndexError, TypeError, AttributeError, ValueError, OSError)


@dataclass
class Smoke:
    release_dir: Path
    archive_format: str
    port: int
    workdir: Path
    start_timeout: float
    failures: list[str] = field(default_factory=list)
    secrets: dict[str, str] = field(default_factory=dict)
    gateway: Gateway | None = None
    folder: Path = Path()
    stored_env: bytes = b""
    reported: set[Path] = field(default_factory=set)

    def check(self, name: str, function: Callable[[], None], *, critical: bool = False) -> bool:
        try:
            function()
        except SmokeError as error:
            reason = str(error)
        except UNEXPECTED as error:
            reason = f"unexpected {type(error).__name__}"
        else:
            print(f"PASS {name}", flush=True)
            return True
        print(f"FAIL {name}: {reason}", flush=True)
        self.failures.append(name)
        if self.gateway is not None and self.gateway.log not in self.reported:
            self.reported.add(self.gateway.log)
            self.print_log_tail(self.gateway)
        if critical:
            raise Abort(name)
        return False

    def run(self) -> int:
        try:
            self._run()
        except Abort:
            pass
        finally:
            if self.gateway is not None:
                self.gateway.close()
        total = "every check passed" if not self.failures else f"{len(self.failures)} failed"
        print(f"beta smoke test ({self.archive_format}): {total}", flush=True)
        return 0 if not self.failures else 1

    def _run(self) -> None:
        found: list[tuple[Path, str]] = []
        self.check(
            "archive",
            lambda: found.append(find_archive(self.release_dir, self.archive_format)),
            critical=True,
        )
        archive, version = found[0]
        self.check("checksum", lambda: verify_release(self.release_dir, archive), critical=True)
        self.check("unpack", lambda: self._unpack(archive, version), critical=True)
        self.check("required files", lambda: check_package_files(self.folder), critical=True)
        self.check("port free before start", lambda: wait_port_free(self.port), critical=True)

        first = self._start("start", self.workdir / "start-1.log")
        self.check("demo.env", self._demo_env, critical=True)
        self.check("admin credential shown once", lambda: self._password_shown(first, 1))
        self.check("console", self._console)
        self.check("no session", self._no_session)
        client = Client(self.port)
        self.check("login", lambda: self._login(client), critical=True)
        self.check("privacy preview", lambda: self._preview(client))
        self.check("chat", lambda: self._chat(client))
        self.check("blocked request", lambda: self._blocked(client))
        self.check("gateway key", lambda: self._gateway_key(client))
        self.check("logout", lambda: self._logout(client))
        self.check("stop", lambda: self._stop(first), critical=True)
        self.check("port free", lambda: wait_port_free(self.port))

        second = self._start("restart", self.workdir / "start-2.log")
        self.check("admin credential not shown again", lambda: self._password_shown(second, 0))
        self.check("same demo.env after restart", self._same_env)
        self.check("login after restart", lambda: self._login(Client(self.port)))
        self.check("stop after restart", lambda: self._stop(second), critical=True)
        self.check("port free after restart", lambda: wait_port_free(self.port))

    def _unpack(self, archive: Path, version: str) -> None:
        self.folder = unpack(archive, self.archive_format, self.workdir, version)

    def _start(self, name: str, log: Path) -> Gateway:
        if self.gateway is not None:
            self.gateway.close()
        gateway = Gateway(self.folder, self.port, log)
        self.gateway = gateway
        self.check(name, lambda: gateway.wait_ready(self.start_timeout), critical=True)
        return gateway

    def _stop(self, gateway: Gateway) -> None:
        if not gateway.stop():
            raise SmokeError(f"did not end within {STOP_SECONDS} s after Ctrl+C, forced")

    def _demo_env(self) -> None:
        var = self.folder / "var"
        path = var / "demo.env"
        if not path.is_file():
            raise SmokeError("var/demo.env is missing")
        if os.name == "posix":
            if stat.S_IMODE(var.stat().st_mode) != 0o700:
                raise SmokeError("var is not mode 0700")
            if stat.S_IMODE(path.stat().st_mode) != 0o600:
                raise SmokeError("var/demo.env is not mode 0600")
        data = path.read_bytes()
        self.secrets.update(parse_demo_env(data.decode("utf-8")))
        self.stored_env = data

    def _same_env(self) -> None:
        if (self.folder / "var" / "demo.env").read_bytes() != self.stored_env:
            raise SmokeError("var/demo.env changed on the second start")

    def _password_shown(self, gateway: Gateway, expected: int) -> None:
        count = gateway.output().count(self.secrets["GATEWAY_ADMIN_PASSWORD"])
        if count != expected:
            raise SmokeError(
                f"the start output shows the admin credential {count} times, not {expected}"
            )

    def _console(self) -> None:
        client = Client(self.port)
        page = expect(
            client.request("GET", "/", headers={"Accept": "text/html"}, console=False),
            200,
            "GET /",
        )
        if not page.headers.get("content-type", "").startswith("text/html"):
            raise SmokeError("GET / is not HTML")
        if "default-src" not in page.headers.get("content-security-policy", ""):
            raise SmokeError("GET / has no Content-Security-Policy")
        html = page.body.decode("utf-8", "replace")
        assets = re.findall(r'(?:src|href)="(/assets/[^"?#]+)"', html)
        if not assets:
            raise SmokeError("index.html references no asset")
        asset = expect(client.request("GET", assets[0], console=False), 200, "asset")
        if not asset.body:
            raise SmokeError("the asset is empty")

    def _no_session(self) -> None:
        expect(Client(self.port).request("GET", "/api/v1/me"), 401, "/api/v1/me without session")

    def _login(self, client: Client) -> None:
        password = self.secrets["GATEWAY_ADMIN_PASSWORD"]
        answer = expect(
            client.request("POST", "/api/v1/auth/login", payload={"password": password}),
            200,
            "login",
        )
        token = answer.json().get("csrf_token")
        if not isinstance(token, str) or not token:
            raise SmokeError("login answer has no CSRF token")
        if not client.cookies:
            raise SmokeError("login set no session cookie")
        client.csrf_token = token
        self.secrets[f"csrf {len(self.secrets)}"] = token
        for value in client.cookies.values():
            self.secrets[f"cookie {len(self.secrets)}"] = value
        expect(client.request("GET", "/api/v1/me"), 200, "/api/v1/me after login")

    def _preview(self, client: Client) -> None:
        text = f"{PERSON_AND_EMAIL} {IBAN_AND_PERSON}"
        payload = {"model": "demo", "text": text}
        answer = expect(
            client.request("POST", "/api/v1/privacy/preview", payload=payload), 200, "preview"
        )
        data = answer.json()
        if data.get("decision") != "redact":
            raise SmokeError(f"preview decision is {data.get('decision')!r}, expected 'redact'")
        transformed = data.get("transformed_text")
        if not isinstance(transformed, str):
            raise SmokeError("preview has no transformed text")
        for placeholder in ("[PERSON_1]", "[EMAIL_1]", "[REDACTED]"):
            if placeholder not in transformed:
                raise SmokeError(f"preview lacks the placeholder {placeholder}")
        without_raw_values(answer.body.decode("utf-8", "replace"), "preview")

    @staticmethod
    def _chat_payload(text: str) -> dict[str, object]:
        return {"model": "demo", "messages": [{"role": "user", "content": text}]}

    def _chat(self, client: Client) -> None:
        payload = self._chat_payload(PERSON_AND_EMAIL)
        answer = expect(
            client.request("POST", "/v1/chat/completions", payload=payload), 200, "chat"
        )
        if answer.headers.get("x-privacy-decision") != "pseudonymize":
            raise SmokeError("chat decision is not pseudonymize")
        content = answer.json()["choices"][0]["message"]["content"]
        if "[PERSON_1]" not in content or "[EMAIL_1]" not in content:
            raise SmokeError("demo answer lacks the placeholders")
        without_raw_values(answer.body.decode("utf-8", "replace"), "chat answer")

    def _blocked(self, client: Client) -> None:
        payload = self._chat_payload(BLOCKED_TEXT)
        answer = expect(
            client.request("POST", "/v1/chat/completions", payload=payload), 403, "blocked request"
        )
        if answer.error_code() != "POLICY_BLOCKED":
            raise SmokeError(f"error code is {answer.error_code()!r}, expected 'POLICY_BLOCKED'")
        if "756." in answer.body.decode("utf-8", "replace"):
            raise SmokeError("the refusal repeats the number")

    def _gateway_key(self, client: Client) -> None:
        accounts = expect(client.request("GET", "/api/v1/service-accounts"), 200, "accounts")
        account = accounts.json()["data"][0]["id"]
        created = expect(
            client.request(
                "POST", f"/api/v1/service-accounts/{account}/keys", payload={"expires_in_days": 1}
            ),
            201,
            "create key",
        ).json()
        key_id, secret = created.get("id"), created.get("secret")
        if not isinstance(key_id, str) or not isinstance(secret, str):
            raise SmokeError("the new key has no id or secret")
        self.secrets["gateway key"] = secret
        # Like an API client: the key only, no cookie, no Origin (CK-03).
        api = Client(self.port)
        bearer = {"Authorization": f"Bearer {secret}"}
        models = expect(
            api.request("GET", "/v1/models", headers=bearer, console=False), 200, "models"
        )
        if "demo" not in [model.get("id") for model in models.json().get("data", [])]:
            raise SmokeError("the model list lacks demo")
        reply = expect(
            api.request(
                "POST",
                "/v1/chat/completions",
                payload=self._chat_payload(PERSON_AND_EMAIL),
                headers=bearer,
                console=False,
            ),
            200,
            "chat with key",
        )
        without_raw_values(reply.body.decode("utf-8", "replace"), "chat answer with key")
        expect(client.request("DELETE", f"/api/v1/keys/{key_id}"), 204, "revoke key")
        expect(
            api.request("GET", "/v1/models", headers=bearer, console=False),
            401,
            "models with revoked key",
        )

    def _logout(self, client: Client) -> None:
        old_cookies = dict(client.cookies)
        expect(client.request("POST", "/api/v1/auth/logout"), 204, "logout")
        if client.cookies:
            raise SmokeError("logout kept the session cookie")
        stale = Client(self.port, cookies=old_cookies)
        expect(stale.request("GET", "/api/v1/me"), 401, "/api/v1/me with the old cookie")

    def print_log_tail(self, gateway: Gateway) -> None:
        env_file = self.folder / "var" / "demo.env"
        with contextlib.suppress(OSError, UnicodeDecodeError, SmokeError):
            # Also when the check that reads the file has not run yet.
            self.secrets.update(parse_demo_env(env_file.read_text(encoding="utf-8")))
        lines = redact(gateway.output().splitlines(), self.secrets.values())
        print(f"--- last lines of {gateway.log.name} (secrets replaced) ---")
        for line in lines[-LOG_TAIL_LINES:]:
            print(line)
        print("--- end of log ---", flush=True)


def prepare_workdir(workdir: Path | None) -> Path:
    if workdir is None:
        return Path(tempfile.mkdtemp(prefix="gateway-beta-smoke-"))
    workdir.mkdir(parents=True, exist_ok=True)
    return workdir


def tolerant_output(*streams: object) -> None:
    """Characters that a stream cannot encode are written as escapes, never an error.

    On a Windows runner stdout is a pipe in the ANSI code page with strict errors; one character
    of a log tail outside it (U+FFFD from ``decode_log``, for example) would end the report with
    a traceback instead of the diagnostics. Streams without ``reconfigure`` stay as they are.
    """
    for stream in streams:
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(errors="backslashreplace")


def stop_on_signal(signum: int, frame: object) -> NoReturn:
    """Signal handler: end the run like a failed check, with exit code 128 + ``signum``.

    The ``finally`` of ``Smoke.run`` then stops the gateway, which runs in its own session or
    process group and does not get the signal itself.
    """
    raise SystemExit(128 + signum)


def handle_stop_signals() -> dict[int, Any]:
    """Install ``stop_on_signal`` for ``STOP_SIGNALS``; returns the handlers it replaced.

    A signal that is ignored stays ignored (``nohup`` ignores SIGHUP on purpose).
    """
    replaced: dict[int, Any] = {}
    for number in STOP_SIGNALS:
        previous = signal.getsignal(number)
        if previous is signal.SIG_IGN:
            continue
        signal.signal(number, stop_on_signal)
        replaced[number] = previous
    return replaced


def restore_signals(replaced: Mapping[int, Any]) -> None:
    """Put back the handlers that ``handle_stop_signals`` replaced.

    ``None`` stands for a handler installed outside Python, which cannot be put back.
    """
    for number, handler in replaced.items():
        if handler is not None:
            signal.signal(number, handler)


def _port(raw: str) -> int:
    value = int(raw)
    if not 1 <= value <= 65535:
        raise argparse.ArgumentTypeError("port from 1 to 65535")
    return value


def main(argv: list[str] | None = None) -> int:
    # First, so that no message of this script can fail on an encoding. The children keep the
    # environment of a tester: no PYTHONIOENCODING for them.
    tolerant_output(sys.stdout, sys.stderr)
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--release-dir", type=Path, required=True)
    parser.add_argument("--format", choices=sorted(FORMATS), required=True)
    parser.add_argument("--port", type=_port, required=True)
    parser.add_argument("--workdir", type=Path)
    parser.add_argument("--start-timeout", type=float, default=600.0)
    args = parser.parse_args(argv)
    if not args.release_dir.is_dir():
        parser.error(f"--release-dir {args.release_dir} is not a folder")
    workdir_used = args.workdir is not None and args.workdir.exists()
    if workdir_used and (not args.workdir.is_dir() or any(args.workdir.iterdir())):
        parser.error(f"--workdir {args.workdir} must be an empty folder")
    workdir = prepare_workdir(args.workdir).resolve()
    print(f"beta smoke test: work folder {workdir}", flush=True)
    smoke = Smoke(
        release_dir=args.release_dir.resolve(),
        archive_format=args.format,
        port=args.port,
        workdir=workdir,
        start_timeout=args.start_timeout,
    )
    # SIGTERM or SIGHUP now raise SystemExit, so the finally of Smoke.run stops the gateway;
    # like after any failure, the work folder with its logs stays.
    replaced = handle_stop_signals()
    try:
        code = smoke.run()
    finally:
        restore_signals(replaced)
    if code == 0 and args.workdir is None:
        shutil.rmtree(workdir, ignore_errors=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
