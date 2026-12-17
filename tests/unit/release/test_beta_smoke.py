"""Smoke test of the beta package (``scripts/beta_smoke.py``) without the package.

``SHA256SUMS`` parsing and checking, safe unpacking (refusals of absolute paths, ``..``,
links, devices, duplicates and oversized archives), the package check, the redacted log
tail, cookies, the HTTP client against a local stand-in server and the process control with
stand-in start scripts. The release workflow runs the script against the real package. Only
synthetic data; values that stand in for secrets are built at run time.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import shlex
import signal
import socket
import stat
import subprocess
import sys
import tarfile
import threading
import time
import warnings
import zipfile
from collections.abc import Iterator
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path, PurePosixPath
from typing import Any

import pytest

from tests.unit.supply_chain.support import load_script

beta_smoke = load_script("beta_smoke")
SmokeError = beta_smoke.SmokeError

VERSION = "0.1.0-beta.1"
TOP = f"gateway-ai-{VERSION}"
FORMATS = ("zip", "tar.gz")
SUFFIX = {"zip": ".zip", "tar.gz": ".tar.gz"}
POSIX_ONLY = pytest.mark.skipif(os.name != "posix", reason="POSIX modes, links and signals")


def stand_in_values() -> tuple[str, str]:
    """Synthetic admin login and pepper; the pepper starts with the login value."""
    login = "".join(["Erfunden", "Login", "2026"])
    return login, login + "".join(["Pfeffer", "Beispiel"])


# --- SHA256SUMS and the release folder ----------------------------------------------------------


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write_sums(folder: Path, *, leave_out: str = "") -> None:
    lines = [
        f"{digest(path.read_bytes())}  {path.name}\n"
        for path in sorted(folder.iterdir())
        if path.name not in ("SHA256SUMS", leave_out)
    ]
    (folder / "SHA256SUMS").write_text("".join(lines), encoding="ascii")


@pytest.fixture
def release(tmp_path: Path) -> Path:
    folder = tmp_path / "release"
    folder.mkdir()
    (folder / f"{TOP}.zip").write_bytes(b"zip bytes")
    (folder / f"{TOP}.tar.gz").write_bytes(b"tar bytes")
    (folder / f"{TOP}-web.cdx.json").write_bytes(b"{}")
    write_sums(folder)
    return folder


def test_checksum_lines_are_read() -> None:
    first, second = "a" * 64, "b" * 64
    text = f"{first}  {TOP}.tar.gz\n{second}  {TOP}.zip\n"
    assert beta_smoke.parse_checksums(text) == {f"{TOP}.tar.gz": first, f"{TOP}.zip": second}


@pytest.mark.parametrize(
    "line",
    [
        pytest.param(f"{'a' * 64} {TOP}.zip", id="one space"),
        pytest.param(f"{'A' * 64}  {TOP}.zip", id="upper case"),
        pytest.param(f"{'a' * 63}  {TOP}.zip", id="short digest"),
        pytest.param(f"{'a' * 64}  *{TOP}.zip", id="binary marker"),
        pytest.param(f"{'a' * 64}  ../{TOP}.zip", id="parent folder"),
        pytest.param(f"{'a' * 64}  sub/{TOP}.zip", id="sub folder"),
        pytest.param(f"{'a' * 64}  {TOP}.zip ", id="trailing space"),
        pytest.param(f"{'a' * 64}  .hidden", id="hidden file"),
        pytest.param("", id="blank line"),
    ],
)
def test_malformed_checksum_lines_are_refused(line: str) -> None:
    with pytest.raises(SmokeError, match="SHA256SUMS line 2 is not"):
        beta_smoke.parse_checksums(f"{'b' * 64}  first.txt\n{line}\n")


def test_a_file_listed_twice_is_refused() -> None:
    with pytest.raises(SmokeError, match=f"lists {TOP}.zip twice"):
        beta_smoke.parse_checksums(f"{'a' * 64}  {TOP}.zip\n{'b' * 64}  {TOP}.zip\n")


def test_empty_checksums_are_refused() -> None:
    with pytest.raises(SmokeError, match="SHA256SUMS is empty"):
        beta_smoke.parse_checksums("")


@pytest.mark.parametrize("archive_format", FORMATS)
def test_the_archive_of_a_format_and_its_version_are_found(
    release: Path, archive_format: str
) -> None:
    (release / f"{TOP}{SUFFIX[archive_format]}.part").write_bytes(b"")
    (release / f"gateway-ai-latest{SUFFIX[archive_format]}").write_bytes(b"")
    path, version = beta_smoke.find_archive(release, archive_format)
    assert path == release / f"{TOP}{SUFFIX[archive_format]}"
    assert version == VERSION


@pytest.mark.parametrize("version", ["0.2.0", "1.0.0-rc.2", "0.1.0-alpha.7"])
def test_release_versions_are_recognised(tmp_path: Path, version: str) -> None:
    (tmp_path / f"gateway-ai-{version}.zip").write_bytes(b"")
    assert beta_smoke.find_archive(tmp_path, "zip")[1] == version


def test_no_archive_or_two_archives_are_refused(release: Path) -> None:
    (release / f"{TOP}.zip").unlink()
    with pytest.raises(SmokeError, match=r"expected one gateway-ai-<version>\.zip, found 0"):
        beta_smoke.find_archive(release, "zip")
    (release / "gateway-ai-0.1.0-beta.2.tar.gz").write_bytes(b"")
    with pytest.raises(SmokeError, match="found 2"):
        beta_smoke.find_archive(release, "tar.gz")


def test_a_release_that_matches_its_checksums_passes(release: Path) -> None:
    beta_smoke.verify_release(release, release / f"{TOP}.zip")


def test_a_file_that_is_not_listed_is_refused(release: Path) -> None:
    (release / "notizen.txt").write_text("erfunden\n", encoding="utf-8")
    with pytest.raises(SmokeError, match=r"notizen\.txt is not listed in SHA256SUMS"):
        beta_smoke.verify_release(release, release / f"{TOP}.zip")


def test_an_archive_that_is_not_listed_is_refused(release: Path) -> None:
    write_sums(release, leave_out=f"{TOP}.zip")
    with pytest.raises(SmokeError, match=rf"{TOP}\.zip is not listed in SHA256SUMS"):
        beta_smoke.verify_release(release, release / f"{TOP}.zip")


def test_a_changed_file_is_refused(release: Path) -> None:
    (release / f"{TOP}-web.cdx.json").write_bytes(b"[]")
    with pytest.raises(SmokeError, match=rf"{TOP}-web\.cdx\.json does not match SHA256SUMS"):
        beta_smoke.verify_release(release, release / f"{TOP}.zip")


def test_a_listed_file_that_is_missing_is_refused(release: Path) -> None:
    (release / f"{TOP}.tar.gz").unlink()
    with pytest.raises(SmokeError, match=r"tar\.gz is listed in SHA256SUMS but missing"):
        beta_smoke.verify_release(release, release / f"{TOP}.zip")


@pytest.mark.parametrize(
    ("content", "reason"),
    [(None, "FileNotFoundError"), ("é".encode(), "UnicodeDecodeError")],
)
def test_unreadable_checksums_are_refused(
    release: Path, content: bytes | None, reason: str
) -> None:
    sums = release / "SHA256SUMS"
    sums.unlink()
    if content is not None:
        sums.write_bytes(content)
    with pytest.raises(SmokeError, match=rf"SHA256SUMS is not readable \({reason}\)"):
        beta_smoke.verify_release(release, release / f"{TOP}.zip")


# --- unpacking -------------------------------------------------------------------------------


@dataclass(frozen=True)
class Member:
    """An archive member; ``mode`` holds the file type bits, ``tar_type`` overrides them."""

    name: str
    data: bytes = b""
    mode: int = stat.S_IFREG | 0o644
    tar_type: bytes | None = None


TAR_TYPES = {
    stat.S_IFREG: tarfile.REGTYPE,
    stat.S_IFDIR: tarfile.DIRTYPE,
    stat.S_IFLNK: tarfile.SYMTYPE,
    stat.S_IFCHR: tarfile.CHRTYPE,
    stat.S_IFIFO: tarfile.FIFOTYPE,
}


def make_archive(folder: Path, archive_format: str, members: list[Member]) -> Path:
    path = folder / f"{TOP}{SUFFIX[archive_format]}"
    if archive_format == "zip":
        with zipfile.ZipFile(path, "w") as archive, warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)  # "Duplicate name" is the point
            for member in members:
                info = zipfile.ZipInfo(member.name, date_time=(2026, 12, 17, 8, 0, 0))
                info.create_system = 3
                info.external_attr = member.mode << 16
                if member.name.endswith("/"):
                    info.external_attr |= 0x10
                archive.writestr(info, member.data)
        return path
    with tarfile.open(path, "w:gz", format=tarfile.PAX_FORMAT) as archive:
        for member in members:
            info = tarfile.TarInfo(member.name)
            info.type = member.tar_type or TAR_TYPES[stat.S_IFMT(member.mode)]
            info.mode = stat.S_IMODE(member.mode)
            if info.issym() or info.islnk():
                info.linkname = member.data.decode()
            content = None
            if info.isreg():
                info.size = len(member.data)
                content = io.BytesIO(member.data)
            archive.addfile(info, content)
    return path


PACKAGE = [
    Member(f"{TOP}/", mode=stat.S_IFDIR | 0o755),
    Member(f"{TOP}/starten.sh", b"#!/bin/sh\n", stat.S_IFREG | 0o755),
    Member(f"{TOP}/LIESMICH.txt", b"Nur erfundene Daten.\n"),
    Member(f"{TOP}/apps/web/dist/index.html", b"<!doctype html>\n"),
]


def unpack(tmp_path: Path, archive_format: str, members: list[Member]) -> Path:
    tmp_path.mkdir(exist_ok=True)
    archive = make_archive(tmp_path, archive_format, members)
    out = tmp_path / "out"
    out.mkdir(exist_ok=True)
    return beta_smoke.unpack(archive, archive_format, out, VERSION)


@pytest.mark.parametrize("archive_format", FORMATS)
def test_unpack_writes_the_files_into_the_top_folder(tmp_path: Path, archive_format: str) -> None:
    folder = unpack(tmp_path, archive_format, PACKAGE)
    assert folder == tmp_path / "out" / TOP
    assert (folder / "LIESMICH.txt").read_bytes() == b"Nur erfundene Daten.\n"
    assert (folder / "apps/web/dist/index.html").read_bytes() == b"<!doctype html>\n"
    assert sorted(path.name for path in (tmp_path / "out").iterdir()) == [TOP]


@POSIX_ONLY
@pytest.mark.parametrize("archive_format", FORMATS)
def test_unpack_gives_starten_sh_its_exec_bit_back(tmp_path: Path, archive_format: str) -> None:
    folder = unpack(tmp_path, archive_format, PACKAGE)
    assert (folder / "starten.sh").stat().st_mode & stat.S_IXUSR
    assert not (folder / "LIESMICH.txt").stat().st_mode & 0o111


def test_a_zip_without_unix_modes_is_unpacked(tmp_path: Path) -> None:
    folder = unpack(tmp_path, "zip", [Member(f"{TOP}/", mode=0), Member(f"{TOP}/a.txt", mode=0)])
    assert (folder / "a.txt").is_file()


REFUSED_MEMBERS = {
    "absolute path": ([Member("/abs/starten.sh")], "absolute path"),
    "drive letter": ([Member("C:/starten.sh")], "absolute path"),
    "parent folder": ([Member(f"{TOP}/../escape.txt")], "'..'"),
    "outside the top folder": ([Member("anderer-ordner/starten.sh")], "outside the top folder"),
    "symbolic link": (
        [Member(f"{TOP}/link", b"starten.sh", stat.S_IFLNK | 0o777)],
        "not a file or a folder",
    ),
    "device": ([Member(f"{TOP}/device", mode=stat.S_IFCHR | 0o644)], "not a file or a folder"),
    "pipe": ([Member(f"{TOP}/pipe", mode=stat.S_IFIFO | 0o644)], "not a file or a folder"),
    "file listed twice": (
        [Member(f"{TOP}/starten.sh"), Member(f"{TOP}/starten.sh", b"anders")],
        "lists a file twice",
    ),
    "folder over a file": (
        [Member(f"{TOP}/apps"), Member(f"{TOP}/apps/", mode=stat.S_IFDIR | 0o755)],
        "clashes with another member",
    ),
    "file below a file": (
        [Member(f"{TOP}/apps"), Member(f"{TOP}/apps/web.txt")],
        "clashes with another member",
    ),
}


@pytest.mark.parametrize("archive_format", FORMATS)
@pytest.mark.parametrize("case", sorted(REFUSED_MEMBERS))
def test_unsafe_members_are_refused(tmp_path: Path, archive_format: str, case: str) -> None:
    members, reason = REFUSED_MEMBERS[case]
    with pytest.raises(SmokeError, match=reason):
        unpack(tmp_path, archive_format, members)
    assert not (tmp_path / "out" / "escape.txt").exists()


def test_tar_hard_links_are_refused(tmp_path: Path) -> None:
    members = [
        Member(f"{TOP}/starten.sh"),
        Member(f"{TOP}/kopie.sh", f"{TOP}/starten.sh".encode(), tar_type=tarfile.LNKTYPE),
    ]
    with pytest.raises(SmokeError, match="not a file or a folder"):
        unpack(tmp_path, "tar.gz", members)


def test_zip_sockets_are_refused(tmp_path: Path) -> None:
    with pytest.raises(SmokeError, match="not a file or a folder"):
        unpack(tmp_path, "zip", [Member(f"{TOP}/socket", mode=stat.S_IFSOCK | 0o644)])


@pytest.mark.parametrize("archive_format", FORMATS)
def test_the_size_limit_counts_all_files_together(
    tmp_path: Path, archive_format: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(beta_smoke, "MAX_UNPACKED_BYTES", 10)
    fits = [Member(f"{TOP}/a.txt", b"12345"), Member(f"{TOP}/b.txt", b"12345")]
    assert (unpack(tmp_path / "fits", archive_format, fits) / "b.txt").stat().st_size == 5
    too_big = [Member(f"{TOP}/a.txt", b"123456"), Member(f"{TOP}/b.txt", b"12345")]
    with pytest.raises(SmokeError, match="more than the size limit"):
        unpack(tmp_path / "too-big", archive_format, too_big)


@POSIX_ONLY
def test_a_link_in_the_work_folder_cannot_redirect_a_file(tmp_path: Path) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    (tmp_path / "out").mkdir()
    (tmp_path / "out" / TOP).symlink_to(outside, target_is_directory=True)
    with pytest.raises(SmokeError, match="outside the work folder"):
        unpack(tmp_path, "zip", [Member(f"{TOP}/starten.sh")])
    assert not any(outside.iterdir())


@pytest.mark.parametrize(
    ("name", "reason"),
    [
        ("", "unusable name"),
        (f"{TOP}\\starten.sh", "unusable name"),
        (f"{TOP}/start\x00en.sh", "unusable name"),
        ("/abs/starten.sh", "absolute path"),
        ("C:/starten.sh", "absolute path"),
        ("c:starten.sh", "absolute path"),
        (f"{TOP}/../starten.sh", "'..'"),
        ("..", "'..'"),
        ("anderer-ordner/starten.sh", "outside the top folder"),
        (f"{TOP}-kopie/starten.sh", "outside the top folder"),
    ],
)
def test_member_paths_are_refused(name: str, reason: str) -> None:
    with pytest.raises(SmokeError, match=reason):
        beta_smoke.member_path(name, TOP)


def test_member_paths_inside_the_top_folder_are_kept() -> None:
    name = f"{TOP}/apps/web/dist/index.html"
    assert beta_smoke.member_path(name, TOP) == PurePosixPath(name)
    assert beta_smoke.member_path(TOP, TOP) == PurePosixPath(TOP)


# --- the unpacked package --------------------------------------------------------------------


def make_package(folder: Path) -> Path:
    for name in beta_smoke.REQUIRED_FILES:
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("erfunden\n", encoding="utf-8")
    return folder


def test_a_complete_package_passes(tmp_path: Path) -> None:
    beta_smoke.check_package_files(make_package(tmp_path / TOP))


@pytest.mark.parametrize("name", ["starten.cmd", "uv.lock", "apps/web/dist/index.html"])
def test_a_missing_package_file_fails(tmp_path: Path, name: str) -> None:
    folder = make_package(tmp_path / TOP)
    (folder / name).unlink()
    with pytest.raises(SmokeError, match=f"{name} is missing"):
        beta_smoke.check_package_files(folder)


@pytest.mark.parametrize(
    "path",
    [
        "tests/unit/test_beispiel.py",
        "apps/gateway/tests/test_beispiel.py",
        "var/demo.env",
        ".venv/bin/python",
        ".git/HEAD",
        "apps/web/node_modules/beispiel/index.js",
        "apps/gateway/src/gateway/__pycache__/main.pyc",
        "tools/fake_provider/.env",
    ],
)
def test_files_that_do_not_belong_in_the_package_fail(tmp_path: Path, path: str) -> None:
    folder = make_package(tmp_path / TOP)
    (folder / path).parent.mkdir(parents=True, exist_ok=True)
    (folder / path).write_text("erfunden\n", encoding="utf-8")
    with pytest.raises(SmokeError, match="must not be in the package"):
        beta_smoke.check_package_files(folder)


# --- secrets and the log tail ------------------------------------------------------------------


def test_both_demo_env_values_are_read() -> None:
    login, pepper = stand_in_values()
    lines = ["# Gateway AI", f"GATEWAY_ADMIN_PASSWORD={login}", f"GATEWAY_KEY_PEPPER={pepper}"]
    text = "\r\n".join([*lines, "GATEWAY_ANDERES=1", ""])
    assert beta_smoke.parse_demo_env(text) == {
        "GATEWAY_ADMIN_PASSWORD": login,
        "GATEWAY_KEY_PEPPER": pepper,
    }


@pytest.mark.parametrize(
    "template",
    [
        "",
        "GATEWAY_ADMIN_PASSWORD={value}\n",
        "GATEWAY_KEY_PEPPER={value}\n",
        "GATEWAY_ADMIN_PASSWORD=\nGATEWAY_KEY_PEPPER={value}\n",
        "GATEWAY_ADMIN_PASSWORD {value}\nGATEWAY_KEY_PEPPER={value}\n",
    ],
)
def test_demo_env_without_both_values_fails(template: str) -> None:
    login, _ = stand_in_values()
    with pytest.raises(SmokeError, match="does not hold both values"):
        beta_smoke.parse_demo_env(template.format(value=login))


def test_redact_drops_lines_naming_a_password_and_replaces_every_secret() -> None:
    login, pepper = stand_in_values()
    key = "_".join(["gwk", "beispiel", "Z" * 43])
    lines = [
        f"Neues Passwort für die Anmeldung in der Konsole: {login}",
        "ADMIN PASSWORD gesetzt",
        f"Pfeffer {pepper}, Anmeldung {login}",
        f"Schlüssel {key} widerrufen",
        "Konsole im Browser: http://127.0.0.1:8187/",
    ]
    assert beta_smoke.redact(lines, [login, pepper, key, ""]) == [
        "Pfeffer ***, Anmeldung ***",
        "Schlüssel *** widerrufen",
        "Konsole im Browser: http://127.0.0.1:8187/",
    ]


@dataclass
class LoggedStart:
    """Stands in for a start of the package: its log file and output."""

    log: Path
    text: str

    def output(self) -> str:
        return self.text


def make_smoke(tmp_path: Path) -> Any:
    return beta_smoke.Smoke(
        release_dir=tmp_path,
        archive_format="zip",
        port=8187,
        workdir=tmp_path,
        start_timeout=1.0,
        folder=tmp_path / TOP,
    )


def fail_with(reason: str) -> Any:
    def check() -> None:
        raise SmokeError(reason)

    return check


def test_a_failed_check_prints_the_log_tail_once_without_secrets(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    login, pepper = stand_in_values()
    package = tmp_path / TOP
    (package / "var").mkdir(parents=True)
    (package / "var" / "demo.env").write_text(
        f"GATEWAY_ADMIN_PASSWORD={login}\nGATEWAY_KEY_PEPPER={pepper}\n", encoding="utf-8"
    )
    smoke = make_smoke(tmp_path)
    smoke.gateway = LoggedStart(
        tmp_path / "start-1.log",
        "\n".join(
            [
                "Gateway AI 0.1.0-beta.1 (Beta: nur mit erfundenen Daten testen)",
                f"Neues Passwort für die Anmeldung in der Konsole: {login}",
                f"Fehler mit {pepper}",
                "Konsole im Browser: http://127.0.0.1:8187/",
            ]
        ),
    )
    assert smoke.check("start", fail_with("not ready within 600 s")) is False
    assert smoke.check("console", fail_with("GET /: HTTP 500, expected 200")) is False
    out = capsys.readouterr().out
    assert login not in out
    assert "passwor" not in out.lower()
    assert out.splitlines() == [
        "FAIL start: not ready within 600 s",
        "--- last lines of start-1.log (secrets replaced) ---",
        "Gateway AI 0.1.0-beta.1 (Beta: nur mit erfundenen Daten testen)",
        "Fehler mit ***",
        "Konsole im Browser: http://127.0.0.1:8187/",
        "--- end of log ---",
        "FAIL console: GET /: HTTP 500, expected 200",
    ]
    assert smoke.failures == ["start", "console"]


def test_the_log_tail_is_limited(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(beta_smoke, "LOG_TAIL_LINES", 2)
    smoke = make_smoke(tmp_path)
    smoke.gateway = LoggedStart(tmp_path / "start-2.log", "Zeile 1\nZeile 2\nZeile 3\n")
    smoke.check("restart", fail_with("not ready within 1 s"))
    assert capsys.readouterr().out.splitlines()[2:4] == ["Zeile 2", "Zeile 3"]


def ansi_stream() -> io.TextIOWrapper:
    """stdout as on an en-US Windows runner: a pipe in code page 1252 with strict errors."""
    return io.TextIOWrapper(io.BytesIO(), encoding="cp1252", errors="strict", newline="\n")


def written(stream: io.TextIOWrapper) -> str:
    stream.flush()
    buffer = stream.buffer
    assert isinstance(buffer, io.BytesIO)
    return buffer.getvalue().decode("cp1252")


def test_log_bytes_in_another_encoding_never_fail_to_decode() -> None:
    # The gateway on Windows writes its German messages in the ANSI code page, not UTF-8.
    text = beta_smoke.decode_log("Gateway AI läuft schon\nSchlüssel\n".encode("cp1252"))
    assert text == "Gateway AI l\ufffduft schon\nSchl\ufffdssel\n"


def test_a_log_tail_with_characters_outside_the_code_page_is_printed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    log = "Port 8187 ist belegt, weil Gateway AI schon läuft".encode("cp1252")
    lines = [beta_smoke.decode_log(log), "Pfad C:\\Benutzer\\\u0416enja\\gateway-ai"]
    smoke = make_smoke(tmp_path)
    smoke.gateway = LoggedStart(tmp_path / "start-1.log", "\n".join(lines))
    stream = ansi_stream()
    monkeypatch.setattr(sys, "stdout", stream)
    # Without the change the report ends in a traceback instead of the diagnostics.
    with pytest.raises(UnicodeEncodeError):
        smoke.check("start", fail_with("the start script ended early (exit code 2)"))
    stream = ansi_stream()
    monkeypatch.setattr(sys, "stdout", stream)
    beta_smoke.tolerant_output(stream)
    smoke.reported.clear()
    assert smoke.check("start", fail_with("the start script ended early (exit code 2)")) is False
    assert written(stream).splitlines() == [
        "FAIL start: the start script ended early (exit code 2)",
        "--- last lines of start-1.log (secrets replaced) ---",
        "Port 8187 ist belegt, weil Gateway AI schon l\\ufffduft",
        "Pfad C:\\Benutzer\\\\u0416enja\\gateway-ai",
        "--- end of log ---",
    ]


def test_streams_without_reconfigure_stay_as_they_are() -> None:
    text = io.StringIO()
    beta_smoke.tolerant_output(text, None)
    print("unverändert", file=text)
    assert text.getvalue() == "unverändert\n"


def test_main_makes_stdout_and_stderr_tolerant_first(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    out, err = ansi_stream(), ansi_stream()
    monkeypatch.setattr(sys, "stdout", out)
    monkeypatch.setattr(sys, "stderr", err)
    (tmp_path / "release").mkdir()
    # A work folder name outside code page 1252: the first line of the report prints it.
    workdir = tmp_path / "arbeit-\u0416"
    code = beta_smoke.main(
        [
            *("--release-dir", str(tmp_path / "release"), "--format", "zip"),
            *("--port", "8187", "--workdir", str(workdir)),
        ]
    )
    assert code == 1
    assert (out.errors, err.errors) == ("backslashreplace", "backslashreplace")
    assert written(out).splitlines()[0].endswith("arbeit-\\u0416")


def test_unexpected_answers_fail_the_check_by_type_only(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    smoke = make_smoke(tmp_path)

    def wrong_shape() -> None:
        raise KeyError("anna.beispiel@example.com")

    def file_error() -> None:
        raise FileNotFoundError(str(tmp_path / "var" / "demo.env"))

    assert smoke.check("archive", lambda: None) is True
    assert smoke.check("chat", wrong_shape) is False
    assert smoke.check("demo.env", file_error) is False
    assert capsys.readouterr().out.splitlines() == [
        "PASS archive",
        "FAIL chat: unexpected KeyError",
        "FAIL demo.env: unexpected FileNotFoundError",
    ]


def test_a_failed_critical_check_ends_the_run(tmp_path: Path) -> None:
    smoke = make_smoke(tmp_path)
    with pytest.raises(beta_smoke.Abort):
        smoke.check("login", fail_with("login: HTTP 401, expected 200"), critical=True)
    assert smoke.failures == ["login"]


# --- HTTP ---------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("header", "expected"),
    [
        ("gw_session=sitzung1; Path=/; HttpOnly; SameSite=Strict", ("gw_session", "sitzung1")),
        ("gw_session=sitzung1; Max-Age=3600", ("gw_session", "sitzung1")),
        ("gw_session=; Path=/", ("gw_session", None)),
        ('gw_session=""; Max-Age=0; Path=/', ("gw_session", None)),
        ("gw_session=sitzung1; max-age=0", ("gw_session", None)),
    ],
)
def test_set_cookie_headers(header: str, expected: tuple[str, str | None]) -> None:
    assert beta_smoke.cookie_from(header) == expected


#: Answers of the stand-in server (path → status, headers, body).
ANSWERS: dict[str, tuple[int, list[tuple[str, str]], bytes]] = {
    "/login": (
        200,
        [("Set-Cookie", "gw_session=sitzung1; Path=/; HttpOnly; SameSite=Strict")],
        b'{"csrf_token": "token1"}',
    ),
    "/logout": (204, [("Set-Cookie", 'gw_session=""; Max-Age=0; Path=/')], b""),
    "/blocked": (403, [], b'{"error": {"code": "POLICY_BLOCKED", "message": "x"}}'),
    "/text": (200, [("Content-Type", "text/plain")], b"kein JSON"),
}


@pytest.fixture
def stand_in_server() -> Iterator[tuple[int, list[dict[str, Any]]]]:
    """A local server on a free port that answers like the gateway and records requests."""
    seen: list[dict[str, Any]] = []

    class Handler(BaseHTTPRequestHandler):
        def answer(self) -> None:
            body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            headers = {name.lower(): value for name, value in self.headers.items()}
            seen.append({**headers, "method": self.command, "path": self.path, "body": body})
            status, extra, data = ANSWERS.get(self.path, (200, [], b"{}"))
            self.send_response(status)
            for name, value in extra:
                self.send_header(name, value)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        do_GET = do_POST = do_DELETE = answer

        def log_message(self, *args: object) -> None:
            pass

    server = ThreadingHTTPServer((beta_smoke.HOST, 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server.server_address[1], seen
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


def test_the_client_acts_like_the_console_and_keeps_cookies_by_hand(
    stand_in_server: tuple[int, list[dict[str, Any]]],
) -> None:
    port, seen = stand_in_server
    client = beta_smoke.Client(port)
    answer = client.request("POST", "/login", payload={"nutzer": "erfunden"})
    assert (answer.status, answer.json()) == (200, {"csrf_token": "token1"})
    assert client.cookies == {"gw_session": "sitzung1"}
    login = seen[-1]
    assert login["origin"] == f"http://127.0.0.1:{port}"
    assert login["sec-fetch-site"] == "same-origin"
    assert login["content-type"] == "application/json"
    assert json.loads(login["body"]) == {"nutzer": "erfunden"}
    assert "cookie" not in login
    assert "x-csrf-token" not in login

    client.csrf_token = "token1"
    client.request("GET", "/api/v1/me")
    assert seen[-1]["cookie"] == "gw_session=sitzung1"
    assert "x-csrf-token" not in seen[-1]
    client.request("DELETE", "/api/v1/keys/1")
    assert seen[-1]["x-csrf-token"] == "token1"

    bearer = {"Authorization": " ".join(["Bearer", "erfunden"])}
    client.request("GET", "/v1/models", headers=bearer, console=False)
    assert seen[-1]["authorization"] == bearer["Authorization"]
    assert not {"cookie", "origin", "sec-fetch-site", "x-csrf-token"} & set(seen[-1])

    assert client.request("POST", "/logout").status == 204
    assert client.cookies == {}


def test_answers_that_are_not_json_fail_the_check(
    stand_in_server: tuple[int, list[dict[str, Any]]],
) -> None:
    port, _ = stand_in_server
    client = beta_smoke.Client(port)
    assert client.request("GET", "/blocked").error_code() == "POLICY_BLOCKED"
    with pytest.raises(SmokeError, match="HTTP 200 answer is not JSON"):
        client.request("GET", "/text").json()
    assert beta_smoke.Response(200, {}, b"[]").error_code() is None


def test_expect_and_original_values() -> None:
    with pytest.raises(SmokeError, match="login: HTTP 500, expected 200"):
        beta_smoke.expect(beta_smoke.Response(500, {}, b""), 200, "login")
    for value in beta_smoke.RAW_VALUES:
        with pytest.raises(SmokeError, match="chat contains an original value"):
            beta_smoke.without_raw_values(f"Antwort: {value}", "chat")
    beta_smoke.without_raw_values("Antwort an [PERSON_1] ([EMAIL_1])", "chat")


@pytest.fixture
def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind((beta_smoke.HOST, 0))
        port: int = probe.getsockname()[1]
    return port


def test_no_answer_is_a_short_reason(free_port: int) -> None:
    with pytest.raises(SmokeError, match=r"^GET /health/live: no answer \(\w+\)$"):
        beta_smoke.Client(free_port).request("GET", "/health/live", console=False)


def test_a_listening_port_is_in_use(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(beta_smoke, "PORT_FREE_SECONDS", 0.5)
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind((beta_smoke.HOST, 0))
        listener.listen()
        port = listener.getsockname()[1]
        assert beta_smoke.port_in_use(port)
        with pytest.raises(SmokeError, match=f"port {port} is still in use"):
            beta_smoke.wait_port_free(port)
    assert not beta_smoke.port_in_use(port)
    beta_smoke.wait_port_free(port)


# --- the start script process -------------------------------------------------------------------


def test_the_package_gets_no_settings_of_this_process(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("GATEWAY_PORT", "GATEWAY_DATABASE_PATH", *beta_smoke.DROPPED_VARIABLES):
        monkeypatch.setenv(name, "erfunden")
    monkeypatch.setenv("SMOKE_BEISPIEL", "1")
    env = beta_smoke.child_environment()
    assert env["SMOKE_BEISPIEL"] == "1"
    assert env["PATH"] == os.environ["PATH"]
    assert [name for name in env if name.startswith("GATEWAY_")] == ["GATEWAY_NO_PAUSE"]
    assert env["GATEWAY_NO_PAUSE"] == "1"
    assert not set(beta_smoke.DROPPED_VARIABLES) & set(env)


#: A stand-in gateway: health answers on --port, ends on Ctrl+C, reports what it got.
HEALTH_SERVER = """\
import os, signal, sys
from http.server import BaseHTTPRequestHandler, HTTPServer

signal.signal(signal.SIGINT, signal.default_int_handler)
port = int(sys.argv[sys.argv.index("--port") + 1])
print("Variablen:", " ".join(sorted(k for k in os.environ if k.startswith("GATEWAY_"))))
print("Eingabe:", sys.stdin.read() == "", flush=True)


class Health(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200 if self.path in ("/health/live", "/health/ready") else 404)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def log_message(self, *args):
        pass


server = HTTPServer(("127.0.0.1", port), Health)
try:
    server.serve_forever()
except KeyboardInterrupt:
    print("beendet wie mit Ctrl+C", flush=True)
finally:
    server.server_close()
"""


@pytest.fixture
def started() -> Iterator[list[Any]]:
    """Starts of the tests; each one is closed (its process group ended) afterwards."""
    gateways: list[Any] = []
    yield gateways
    for gateway in gateways:
        gateway.close()


def start(tmp_path: Path, script: str, port: int, started: list[Any]) -> Any:
    folder = tmp_path / "paket"
    folder.mkdir(exist_ok=True)
    (folder / "starten.sh").write_text(f"#!/bin/sh\n{script}\n", encoding="utf-8")
    gateway = beta_smoke.Gateway(folder, port, tmp_path / "start-1.log")
    started.append(gateway)
    return gateway


def wait_for_output(gateway: Any, text: str) -> None:
    deadline = time.monotonic() + 30
    while text not in gateway.output():
        assert time.monotonic() < deadline, f"no {text!r} in the output"
        time.sleep(0.1)


@POSIX_ONLY
def test_a_start_is_waited_for_and_stopped_like_ctrl_c(
    tmp_path: Path, free_port: int, started: list[Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GATEWAY_PORT", "1")
    (tmp_path / "paket").mkdir()
    (tmp_path / "paket" / "server.py").write_text(HEALTH_SERVER, encoding="utf-8")
    script = f'exec {shlex.quote(sys.executable)} -I server.py "$@"'
    gateway = start(tmp_path, script, free_port, started)
    gateway.wait_ready(30)
    assert gateway.stop() is True
    assert gateway.process.returncode == 0
    output = gateway.output()
    assert "Variablen: GATEWAY_NO_PAUSE\n" in output
    assert "Eingabe: True\n" in output
    assert "beendet wie mit Ctrl+C" in output
    beta_smoke.wait_port_free(free_port)


@POSIX_ONLY
def test_a_start_that_ignores_ctrl_c_is_forced(
    tmp_path: Path, free_port: int, started: list[Any], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(beta_smoke, "STOP_SECONDS", 1)
    script = "trap '' INT\necho bereit\nwhile :; do sleep 1; done"
    gateway = start(tmp_path, script, free_port, started)
    wait_for_output(gateway, "bereit")
    with pytest.raises(SmokeError, match="not ready within 1 s"):
        gateway.wait_ready(1)
    assert gateway.stop() is False
    assert gateway.process.returncode == -signal.SIGKILL


@POSIX_ONLY
def test_a_start_script_that_ends_early_fails_the_start(
    tmp_path: Path, free_port: int, started: list[Any]
) -> None:
    gateway = start(tmp_path, "echo 'uv fehlt' >&2\nexit 1", free_port, started)
    with pytest.raises(SmokeError, match=r"the start script ended early \(exit code 1\)"):
        gateway.wait_ready(30)
    assert "uv fehlt" in gateway.output()


# --- command line -------------------------------------------------------------------------------


def test_without_an_archive_the_run_fails_at_the_first_check(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "release").mkdir()
    code = beta_smoke.main(
        [
            *("--release-dir", str(tmp_path / "release"), "--format", "zip"),
            *("--port", "8187", "--workdir", str(tmp_path / "arbeit")),
        ]
    )
    assert code == 1
    assert capsys.readouterr().out.splitlines()[1:] == [
        "FAIL archive: expected one gateway-ai-<version>.zip, found 0",
        "beta smoke test (zip): 1 failed",
    ]


@pytest.mark.parametrize("name", [name for name in ("SIGTERM", "SIGHUP") if hasattr(signal, name)])
def test_a_stop_signal_ends_the_run_with_128_plus_its_number(name: str) -> None:
    number = getattr(signal, name)
    assert number in beta_smoke.STOP_SIGNALS
    with pytest.raises(SystemExit) as info:
        beta_smoke.stop_on_signal(number, None)
    assert info.value.code == 128 + number


@POSIX_ONLY
def test_sigterm_and_sighup_are_stop_signals_on_posix() -> None:
    assert beta_smoke.STOP_SIGNALS == (signal.SIGTERM, signal.SIGHUP)
    with pytest.raises(SystemExit) as info:
        beta_smoke.stop_on_signal(signal.SIGTERM, None)
    assert info.value.code == 143


@pytest.fixture
def signal_handlers() -> Iterator[dict[int, Any]]:
    """The stop signals with their default handlers (also if pytest runs under nohup); the
    handlers of before the test are put back afterwards."""
    before = {number: signal.getsignal(number) for number in beta_smoke.STOP_SIGNALS}
    for number in beta_smoke.STOP_SIGNALS:
        signal.signal(number, signal.SIG_DFL)
    yield dict.fromkeys(beta_smoke.STOP_SIGNALS, signal.SIG_DFL)
    for number, handler in before.items():
        signal.signal(number, handler)


def test_stop_signals_are_handled_and_put_back(signal_handlers: dict[int, Any]) -> None:
    replaced = beta_smoke.handle_stop_signals()
    assert replaced == signal_handlers
    for number in beta_smoke.STOP_SIGNALS:
        assert signal.getsignal(number) is beta_smoke.stop_on_signal
    beta_smoke.restore_signals(replaced)
    assert {number: signal.getsignal(number) for number in replaced} == signal_handlers


@POSIX_ONLY
def test_an_ignored_hangup_stays_ignored(signal_handlers: dict[int, Any]) -> None:
    signal.signal(signal.SIGHUP, signal.SIG_IGN)  # like nohup
    replaced = beta_smoke.handle_stop_signals()
    assert signal.getsignal(signal.SIGHUP) is signal.SIG_IGN
    assert signal.getsignal(signal.SIGTERM) is beta_smoke.stop_on_signal
    assert set(replaced) == {signal.SIGTERM}


@dataclass
class ClosableStart:
    """Stands in for a start that is still running: records that it was closed."""

    log: Path
    closed: int = 0

    def close(self) -> None:
        self.closed += 1


def test_a_signal_during_the_run_still_closes_the_gateway(tmp_path: Path) -> None:
    smoke = make_smoke(tmp_path)
    gateway = ClosableStart(tmp_path / "start-1.log")
    smoke.gateway = gateway

    def interrupted() -> None:
        beta_smoke.stop_on_signal(signal.SIGTERM, None)

    smoke._run = interrupted
    with pytest.raises(SystemExit) as info:
        smoke.run()
    assert info.value.code == 128 + signal.SIGTERM
    assert gateway.closed == 1


def test_main_handles_the_stop_signals_during_the_run_only(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, signal_handlers: dict[int, Any]
) -> None:
    seen: dict[int, Any] = {}

    def run(smoke: Any) -> int:
        seen.update({number: signal.getsignal(number) for number in beta_smoke.STOP_SIGNALS})
        return 1

    monkeypatch.setattr(beta_smoke.Smoke, "run", run)
    (tmp_path / "release").mkdir()
    argv = [
        *("--release-dir", str(tmp_path / "release"), "--format", "zip"),
        *("--port", "8187", "--workdir", str(tmp_path / "arbeit")),
    ]
    assert beta_smoke.main(argv) == 1
    assert seen == dict.fromkeys(beta_smoke.STOP_SIGNALS, beta_smoke.stop_on_signal)
    assert {number: signal.getsignal(number) for number in signal_handlers} == signal_handlers


#: Runs in a child process: a smoke run whose gateway is a stand-in start script in its own
#: session (like the real one); the run sends SIGTERM to its own process.
SIGNALLED_RUN = """\
import importlib.util, os, signal, sys, time
from pathlib import Path

spec = importlib.util.spec_from_file_location("beta_smoke_child", sys.argv[1])
beta_smoke = importlib.util.module_from_spec(spec)
sys.modules["beta_smoke_child"] = beta_smoke
spec.loader.exec_module(beta_smoke)
folder = Path(sys.argv[2])
smoke = beta_smoke.Smoke(
    release_dir=folder, archive_format="zip", port=8187, workdir=folder, start_timeout=1.0
)
smoke.gateway = beta_smoke.Gateway(folder, 8187, folder / "start-1.log")
# First, so that the test can end the start script whatever fails after this line.
print(smoke.gateway.process.pid, flush=True)


def run():
    os.kill(os.getpid(), signal.SIGTERM)
    time.sleep(30)


smoke._run = run
beta_smoke.handle_stop_signals()
smoke.run()
"""


@POSIX_ONLY
def test_sigterm_to_the_smoke_test_stops_the_gateway(tmp_path: Path) -> None:
    folder = tmp_path / "paket"
    folder.mkdir()
    (folder / "starten.sh").write_text("#!/bin/sh\nexec sleep 60\n", encoding="utf-8")
    script = tmp_path / "signalled_run.py"
    script.write_text(SIGNALLED_RUN, encoding="utf-8")
    result = subprocess.run(  # noqa: S603 - the test interpreter with a fixed script
        [sys.executable, "-I", str(script), str(beta_smoke.__file__), str(folder)],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    gateway_pid = int(result.stdout.split()[0])
    try:
        os.kill(gateway_pid, 0)
    except ProcessLookupError:
        orphaned = False
    else:
        # The failure this test is about: end the start script that this test started.
        orphaned = True
        os.killpg(gateway_pid, signal.SIGKILL)
    assert result.returncode == 128 + signal.SIGTERM, result.stderr
    # The start script ran in its own session, out of reach of the signal: it was stopped.
    assert not orphaned


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"--release-dir": "fehlt"}, "is not a folder"),
        ({"--workdir": "voll"}, "must be an empty folder"),
        ({"--workdir": "datei"}, "must be an empty folder"),
        ({"--port": "0"}, "port from 1 to 65535"),
        ({"--port": "65536"}, "port from 1 to 65535"),
        ({"--port": "acht"}, "invalid"),
        ({"--format": "rar"}, "invalid choice"),
    ],
)
def test_wrong_arguments_end_with_code_2(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], change: dict[str, str], reason: str
) -> None:
    (tmp_path / "release").mkdir()
    (tmp_path / "voll").mkdir()
    (tmp_path / "voll" / "notiz.txt").write_text("erfunden\n", encoding="utf-8")
    (tmp_path / "datei").write_text("erfunden\n", encoding="utf-8")
    options = {"--release-dir": "release", "--format": "zip", "--port": "8187"} | change
    paths = {"--release-dir", "--workdir"}
    argv = [
        part
        for name, value in options.items()
        for part in (name, str(tmp_path / value) if name in paths else value)
    ]
    with pytest.raises(SystemExit) as info:
        beta_smoke.main(argv)
    assert info.value.code == 2
    assert reason in capsys.readouterr().err
