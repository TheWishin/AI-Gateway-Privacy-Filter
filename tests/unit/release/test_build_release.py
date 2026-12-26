"""Package builder of the beta (``scripts/build_release.py``).

Most tests build from a small git repository in ``tmp_path`` with a fake console: allowlist,
refusals, modes, line ends, timestamps, reproducible archives and ``SHA256SUMS``. One test
builds the real HEAD of this repository. Only synthetic content.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import time
import zipfile
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest

from tests.conftest import REPO_ROOT
from tests.unit.supply_chain.support import load_script

build_release = load_script("build_release")
BuildError = build_release.BuildError

VERSION = "0.1.0-beta.1"
TOP = f"gateway-ai-{VERSION}"
COMMIT_DATE = "2026-12-17T08:00:00+00:00"
COMMIT_TIME = int(datetime.fromisoformat(COMMIT_DATE).timestamp())
LATER_DATE = "2026-12-17T09:30:00+00:00"
SUM_LINE = re.compile(r"([0-9a-f]{64})  (\S+)")
GIT = shutil.which("git") or "git"


def member_pyproject(name: str, extra: str = "") -> str:
    return (
        f'[project]\nname = "{name}"\nversion = "0.1.0b1"\n{extra}\n'
        '[build-system]\nrequires = ["uv_build>=0.11,<0.12"]\nbuild-backend = "uv_build"\n'
    )


#: The committed files of the fake repository (path → text).
REPO_FILES = {
    "pyproject.toml": (
        '[project]\nname = "gateway-ai"\nversion = "0.1.0b1"\nreadme = "README.md"\n\n'
        "[tool.uv]\npackage = false\n"
    ),
    "uv.lock": "version = 1\n",
    ".python-version": "3.12\n",
    "README.md": "# Gateway AI\n",
    ".gitignore": "var/\n.env\nnode_modules/\n.venv/\n",
    "apps/web/package.json": json.dumps({"name": "web", "version": VERSION}),
    "apps/web/src/main.ts": "export {};\n",
    "apps/gateway/pyproject.toml": member_pyproject("gateway"),
    "apps/gateway/src/gateway/__init__.py": "",
    "apps/gateway/src/gateway/version.py": (
        f'from typing import Final\n\nPRODUCT_VERSION: Final = "{VERSION}"\n'
    ),
    "packages/privacy/pyproject.toml": member_pyproject("gw-privacy"),
    "packages/privacy/src/gw_privacy/__init__.py": "",
    "packages/privacy/src/gw_privacy/testing.py": "# a module of the library, not a test\n",
    "packages/privacy/tests/test_core.py": "def test_x() -> None: ...\n",
    "packages/inference/pyproject.toml": member_pyproject("gw-inference"),
    "packages/inference/src/gw_inference/__init__.py": "",
    "tools/fake_provider/pyproject.toml": member_pyproject("fake-provider"),
    "tools/fake_provider/src/fake_provider/__init__.py": "",
    "tools/fake_provider/tests/test_app.py": "",
    "packaging/beta/starten.sh": (REPO_ROOT / "packaging/beta/starten.sh").read_text("utf-8"),
    "packaging/beta/starten.cmd": (REPO_ROOT / "packaging/beta/starten.cmd").read_text("utf-8"),
    "packaging/beta/LIESMICH.txt": (REPO_ROOT / "packaging/beta/LIESMICH.txt").read_text("utf-8"),
    "packaging/beta/README.md": (REPO_ROOT / "packaging/beta/README.md").read_text("utf-8"),
    "docs/beta/testanleitung.md": "# Testanleitung\n\nNur erfundene Daten.\n",
    "docs/beta/release-notes-0.1.0-beta.1.md": "# Gateway AI 0.1.0-beta.1\n",
    "docs/adr/adr-001.md": "# ADR\n",
    "tests/unit/test_x.py": "",
    "spikes/probe/notes.md": "",
    ".github/workflows/ci.yml": "name: ci\n",
    "scripts/demo.sh": "#!/bin/sh\n",
}

#: Files below the top folder of the package built from the fake repository.
PACKAGE_FILES = {
    "starten.sh",
    "starten.cmd",
    "LIESMICH.txt",
    "TESTANLEITUNG.md",
    "pyproject.toml",
    "uv.lock",
    ".python-version",
    "README.md",
    "apps/gateway/pyproject.toml",
    "apps/gateway/src/gateway/__init__.py",
    "apps/gateway/src/gateway/version.py",
    "packages/privacy/pyproject.toml",
    "packages/privacy/src/gw_privacy/__init__.py",
    "packages/privacy/src/gw_privacy/testing.py",
    "packages/inference/pyproject.toml",
    "packages/inference/src/gw_inference/__init__.py",
    "tools/fake_provider/pyproject.toml",
    "tools/fake_provider/src/fake_provider/__init__.py",
    "apps/web/dist/index.html",
    "apps/web/dist/favicon.svg",
    "apps/web/dist/THIRD_PARTY_NOTICES.md",
    "apps/web/dist/assets/index-beta.js",
}


def git_environment(repo: Path, date: str = COMMIT_DATE) -> dict[str, str]:
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_CONFIG_NOSYSTEM="1",
        GIT_CEILING_DIRECTORIES=str(repo.parent),
        GIT_AUTHOR_NAME="Beta Test",
        GIT_AUTHOR_EMAIL="beta-test@example.com",
        GIT_COMMITTER_NAME="Beta Test",
        GIT_COMMITTER_EMAIL="beta-test@example.com",
        GIT_AUTHOR_DATE=date,
        GIT_COMMITTER_DATE=date,
    )
    return env


def git(repo: Path, *arguments: str, date: str = COMMIT_DATE) -> str:
    result = subprocess.run(  # noqa: S603 - fixed git argv in a test repository
        [GIT, *arguments],
        cwd=repo,
        env=git_environment(repo, date),
        capture_output=True,
        text=True,
        check=True,
        timeout=60,
    )
    return result.stdout


def commit(repo: Path, message: str, *ignored: str, date: str = COMMIT_DATE) -> None:
    """Commit every change; ``ignored`` names files that .gitignore would keep out."""
    git(repo, "add", "--all", date=date)
    if ignored:
        git(repo, "add", "--force", "--", *ignored, date=date)
    git(repo, "commit", "--quiet", "--message", message, date=date)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A git repository shaped like this one, plus untracked files that must stay out."""
    root = tmp_path / "repo"
    root.mkdir()
    for name, text in REPO_FILES.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))
    git(root, "init", "--quiet", "--initial-branch=main")
    commit(root, "initial")
    for name in ("var/demo.env", ".env", "apps/web/node_modules/x/index.js", ".venv/bin/x"):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("untracked\n", encoding="utf-8")
    return root


def make_dist(folder: Path, version: str = VERSION) -> Path:
    (folder / "assets").mkdir(parents=True)
    (folder / "index.html").write_text("<!doctype html><title>Gateway AI</title>\n", "utf-8")
    (folder / "favicon.svg").write_text("<svg/>\n", "utf-8")
    (folder / "THIRD_PARTY_NOTICES.md").write_text("# Licenses\n", "utf-8")
    # The bundler writes the version as a template literal.
    (folder / "assets" / "index-beta.js").write_text(f"var v=`{version}`;\n", "utf-8")
    return folder


@pytest.fixture
def dist(tmp_path: Path) -> Path:
    return make_dist(tmp_path / "dist")


class Builder:
    """Builds the fake repository into a new folder below tmp_path."""

    def __init__(self, repo: Path, dist: Path, tmp_path: Path) -> None:
        self.repo = repo
        self.dist = dist
        self.tmp_path = tmp_path
        self.count = 0

    def __call__(self, **options: object) -> Path:
        self.count += 1
        settings: dict[str, object] = {
            "repo": self.repo,
            "web_dist": self.dist,
            "out": self.tmp_path / f"out-{self.count}",
        }
        settings.update(options)
        build_release.build(**settings)
        out = settings["out"]
        assert isinstance(out, Path)
        return out

    def refused(self, match: str, **options: object) -> None:
        """The build stops with ``match`` before it writes anything."""
        out = self.tmp_path / "refused-out"
        with pytest.raises(BuildError, match=match):
            self(out=out, **options)
        assert not out.exists() or not any(out.iterdir())


@pytest.fixture
def build(repo: Path, dist: Path, tmp_path: Path) -> Builder:
    return Builder(repo, dist, tmp_path)


def zip_files(path: Path) -> dict[str, zipfile.ZipInfo]:
    with zipfile.ZipFile(path) as archive:
        return {info.filename: info for info in archive.infolist()}


def inside(names: set[str]) -> set[str]:
    """The files of a zip listing, as paths below the single top folder."""
    assert all(name.startswith(f"{TOP}/") for name in names), names
    return {name.removeprefix(f"{TOP}/") for name in names if not name.endswith("/")}


def zip_read(out: Path, name: str) -> bytes:
    with zipfile.ZipFile(out / f"{TOP}.zip") as archive:
        return archive.read(f"{TOP}/{name}")


def tar_members(out: Path) -> dict[str, tarfile.TarInfo]:
    with tarfile.open(out / f"{TOP}.tar.gz") as archive:
        return {member.name: member for member in archive.getmembers()}


def tar_read(out: Path, name: str) -> bytes:
    with tarfile.open(out / f"{TOP}.tar.gz") as archive:
        handle = archive.extractfile(f"{TOP}/{name}")
        assert handle is not None
        return handle.read()


# --- content -------------------------------------------------------------------------------------


def test_package_holds_one_top_folder_with_exactly_the_allowlisted_files(
    build: Builder,
) -> None:
    out = build()
    assert sorted(path.name for path in out.iterdir()) == [
        "SHA256SUMS",
        f"{TOP}.tar.gz",
        f"{TOP}.zip",
    ]
    zip_names = set(zip_files(out / f"{TOP}.zip"))
    assert inside(zip_names) == PACKAGE_FILES
    members = tar_members(out)
    assert all(name == TOP or name.startswith(f"{TOP}/") for name in members)
    tar_files = {
        name.removeprefix(f"{TOP}/") for name, member in members.items() if member.isfile()
    }
    assert tar_files == PACKAGE_FILES
    # Every folder has its own entry, so unpacking gives every folder mode 0755.
    folders = {name.rstrip("/") for name in zip_names if name.endswith("/")}
    for name in PACKAGE_FILES:
        parts = f"{TOP}/{name}".split("/")
        assert {"/".join(parts[:depth]) for depth in range(1, len(parts))} <= folders
    assert {name for name, member in members.items() if member.isdir()} == folders


@pytest.mark.parametrize(
    "forbidden",
    [
        "tests/",
        "/tests/",
        "docs/",
        "spikes/",
        ".github/",
        "scripts/",
        "var/",
        "node_modules",
        ".venv",
        ".env",
        "apps/web/src",
        "apps/web/package.json",
        "release-notes",
    ],
)
def test_nothing_else_goes_in_the_package(build: Builder, forbidden: str) -> None:
    out = build()
    names = set(zip_files(out / f"{TOP}.zip")) | set(tar_members(out))
    assert [name for name in names if forbidden in name.removeprefix(TOP)] == []


def test_the_package_has_its_own_readme_not_the_one_of_the_repository(build: Builder) -> None:
    out = build()
    package_readme = REPO_FILES["packaging/beta/README.md"].encode("utf-8")
    assert package_readme != REPO_FILES["README.md"].encode("utf-8")
    assert zip_read(out, "README.md") == package_readme
    assert tar_read(out, "README.md") == package_readme


def test_the_package_readme_names_only_files_of_the_package() -> None:
    text = (REPO_ROOT / "packaging/beta/README.md").read_text("utf-8")
    named = set(re.findall(r"`(?:sh )?([\w./-]+\.(?:sh|cmd|txt|md))`", text))
    start_and_guide = {"starten.sh", "starten.cmd", "LIESMICH.txt", "TESTANLEITUNG.md"}
    assert named == {*start_and_guide, build_release.NOTICES}
    assert start_and_guide <= set(build_release.RENAMED.values())


def test_files_are_the_committed_ones_not_the_working_tree(build: Builder, repo: Path) -> None:
    (repo / "packaging/beta/LIESMICH.txt").write_text("geändert, nicht committet\n", "utf-8")
    (repo / "apps/gateway/src/gateway/new_module.py").write_text("", "utf-8")
    out = build()
    committed = REPO_FILES["packaging/beta/LIESMICH.txt"].encode("utf-8")
    assert zip_read(out, "LIESMICH.txt") == committed
    assert tar_read(out, "LIESMICH.txt") == committed
    assert zip_read(out, "TESTANLEITUNG.md") == REPO_FILES["docs/beta/testanleitung.md"].encode()
    assert "apps/gateway/src/gateway/new_module.py" not in inside(
        set(zip_files(out / f"{TOP}.zip"))
    )


def test_source_ref_selects_the_commit_and_its_time(build: Builder, repo: Path) -> None:
    (repo / "packaging/beta/LIESMICH.txt").write_text("zweite Fassung\n", "utf-8")
    commit(repo, "second", date=LATER_DATE)
    latest = build()
    assert zip_read(latest, "LIESMICH.txt") == b"zweite Fassung\n"
    assert tar_members(latest)[TOP].mtime == int(datetime.fromisoformat(LATER_DATE).timestamp())
    earlier = build(source_ref="HEAD~1")
    assert zip_read(earlier, "LIESMICH.txt") == REPO_FILES["packaging/beta/LIESMICH.txt"].encode()
    assert tar_members(earlier)[TOP].mtime == COMMIT_TIME


def test_modes_owners_times_and_line_ends(build: Builder) -> None:
    out = build()
    stamp = time.gmtime(COMMIT_TIME)[:6]
    for name, info in zip_files(out / f"{TOP}.zip").items():
        mode = info.external_attr >> 16
        assert info.create_system == 3, name
        assert info.date_time == stamp, name
        if name.endswith("/"):
            assert mode == stat.S_IFDIR | 0o755, name
            assert info.external_attr & 0x10, name
        elif name == f"{TOP}/starten.sh":
            assert mode == stat.S_IFREG | 0o755
        else:
            assert mode == stat.S_IFREG | 0o644, name
    for name, member in tar_members(out).items():
        assert (member.uid, member.gid, member.uname, member.gname) == (0, 0, "", ""), name
        assert member.mtime == COMMIT_TIME, name
        expected = 0o755 if member.isdir() or name == f"{TOP}/starten.sh" else 0o644
        assert member.mode == expected, name
        assert member.isdir() or member.isfile(), name
    for read in (zip_read, tar_read):
        cmd = read(out, "starten.cmd")
        assert cmd.count(b"\n") == cmd.count(b"\r\n") > 10
        assert cmd.replace(b"\r\n", b"\n") == REPO_FILES["packaging/beta/starten.cmd"].encode()
        assert read(out, "starten.sh") == REPO_FILES["packaging/beta/starten.sh"].encode()
        assert b"\r" not in read(out, "starten.sh")


def test_gzip_header_has_no_file_name_and_the_commit_time(build: Builder) -> None:
    header = (build() / f"{TOP}.tar.gz").read_bytes()[:10]
    assert header[:3] == b"\x1f\x8b\x08"
    assert header[3] & 0x08 == 0  # FNAME
    assert int.from_bytes(header[4:8], "little") == COMMIT_TIME


def test_checksums_cover_every_other_file(build: Builder, tmp_path: Path) -> None:
    sboms = tmp_path / "sbom"
    sboms.mkdir()
    for name in ("python-runtime.cdx.json", "web.cdx.json", "python-dev.cdx.json"):
        document = {"bomFormat": "CycloneDX", "specVersion": "1.6", "components": [name]}
        (sboms / name).write_text(json.dumps(document), "utf-8")
    out = build(sbom_dir=sboms)
    lines = (out / "SHA256SUMS").read_text("ascii").splitlines()
    parsed = [SUM_LINE.fullmatch(line) for line in lines]
    assert all(parsed), lines
    names = [match.group(2) for match in parsed if match]
    assert names == sorted(names)
    assert set(names) == {path.name for path in out.iterdir()} - {"SHA256SUMS"}
    assert set(names) == {
        f"{TOP}.zip",
        f"{TOP}.tar.gz",
        f"{TOP}-python-runtime.cdx.json",
        f"{TOP}-web.cdx.json",
    }
    for match in parsed:
        assert match is not None
        assert hashlib.sha256((out / match.group(2)).read_bytes()).hexdigest() == match.group(1)
    assert (out / f"{TOP}-web.cdx.json").read_bytes() == (sboms / "web.cdx.json").read_bytes()


def test_two_builds_of_the_same_commit_are_identical(build: Builder) -> None:
    first, second = build(), build()
    assert (first / "SHA256SUMS").read_bytes() == (second / "SHA256SUMS").read_bytes()
    for name in (f"{TOP}.zip", f"{TOP}.tar.gz"):
        assert (first / name).read_bytes() == (second / name).read_bytes()


def test_zip_and_tar_hold_the_same_bytes(build: Builder) -> None:
    out = build()
    for name in PACKAGE_FILES:
        assert zip_read(out, name) == tar_read(out, name), name


# --- refusals ------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("version", "match"),
    [
        ("0.1.0-beta", "not of the form"),
        ("v0.1.0-beta.1", "not of the form"),
        ("0.1.0b1", "not of the form"),
        ("0.1.0-preview.1", "not of the form"),
        ("0.1.0-beta.2", r"differs from apps/web/package.json \(0.1.0-beta.1\)"),
        ("0.1.0", r"differs from apps/web/package.json"),
    ],
)
def test_wrong_version_is_refused(build: Builder, version: str, match: str) -> None:
    build.refused(match, version=version)


@pytest.mark.parametrize(
    ("path", "old", "new", "match"),
    [
        ("pyproject.toml", "0.1.0b1", "0.1.0b2", r"pyproject.toml says 0.1.0b2"),
        ("packages/privacy/pyproject.toml", "0.1.0b1", "0.1.0", r"privacy/pyproject.toml says"),
        ("apps/gateway/src/gateway/version.py", VERSION, "0.1.0-beta.2", "PRODUCT_VERSION"),
        ("apps/web/package.json", VERSION, "0.1.0-beta.2", "differs from apps/web/package.json"),
    ],
)
def test_committed_version_mismatch_is_refused(
    build: Builder, path: str, old: str, new: str, match: str
) -> None:
    file = build.repo / path
    file.write_text(file.read_text("utf-8").replace(old, new), "utf-8")
    commit(build.repo, "mismatch")
    build.refused(match, version=VERSION)


def test_version_defaults_to_package_json(build: Builder, repo: Path, tmp_path: Path) -> None:
    for path, old, new in [
        ("apps/web/package.json", VERSION, "0.2.0-rc.3"),
        ("apps/gateway/src/gateway/version.py", VERSION, "0.2.0-rc.3"),
    ]:
        file = repo / path
        file.write_text(file.read_text("utf-8").replace(old, new), "utf-8")
    for path in [p for p in REPO_FILES if p.endswith("pyproject.toml")]:
        file = repo / path
        file.write_text(file.read_text("utf-8").replace("0.1.0b1", "0.2.0rc3"), "utf-8")
    commit(repo, "0.2.0-rc.3")
    out = build(web_dist=make_dist(tmp_path / "dist-rc", "0.2.0-rc.3"))
    assert (out / "gateway-ai-0.2.0-rc.3.zip").is_file()


def test_non_empty_out_is_refused(build: Builder, tmp_path: Path) -> None:
    out = tmp_path / "used"
    out.mkdir()
    (out / "alt.txt").write_text("alt\n", "utf-8")
    with pytest.raises(BuildError, match="must be an empty folder"):
        build(out=out)
    assert [path.name for path in out.iterdir()] == ["alt.txt"]


@pytest.mark.parametrize(
    ("change", "match"),
    [
        (lambda dist: (dist / "index.html").unlink(), "has no index.html"),
        (
            lambda dist: [path.unlink() for path in (dist / "assets").iterdir()],
            "has no assets folder",
        ),
        (lambda dist: (dist / "THIRD_PARTY_NOTICES.md").unlink(), "has no licence texts"),
        (lambda dist: (dist / "THIRD_PARTY_NOTICES.md").write_text("\n"), "has no licence texts"),
        (lambda dist: (dist / "link.html").symlink_to(dist / "index.html"), "is a link"),
        (lambda dist: (dist / "assets" / "more").symlink_to(dist), "is a link"),
        (lambda dist: (dist / ".env").write_text("x\n", "utf-8"), "environment file"),
        (
            lambda dist: (dist / "assets" / "index-beta.js").write_text("var v=`0.0.9`;", "utf-8"),
            "was not built for version 0.1.0-beta.1",
        ),
    ],
    ids=[
        "no-index",
        "no-assets",
        "no-licence-texts",
        "empty-licence-texts",
        "file-link",
        "folder-link",
        "env-file",
        "other-version",
    ],
)
def test_unusable_console_is_refused(
    build: Builder, change: Callable[[Path], object], match: str
) -> None:
    change(build.dist)
    build.refused(match)


def test_missing_console_folder_is_refused(build: Builder, tmp_path: Path) -> None:
    build.refused("is not a folder", web_dist=tmp_path / "no-dist")


@pytest.mark.parametrize(
    ("path", "match"),
    [
        ("apps/gateway/.env", "environment file"),
        ("apps/gateway/src/gateway/settings.env", "environment file"),
        ("packages/inference/node_modules/x/index.js", "inside node_modules"),
        ("apps/gateway/src/gateway/__pycache__/main.cpython-312.pyc", "inside __pycache__"),
        ("tools/fake_provider/var/state.txt", "inside var"),
        ("packages/privacy/src/gw_privacy/.venv/x.py", "inside .venv"),
    ],
)
def test_denied_committed_file_stops_the_build(build: Builder, path: str, match: str) -> None:
    file = build.repo / path
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text("erfunden\n", "utf-8")
    commit(build.repo, "denied file", path)
    build.refused(match)


def test_committed_link_stops_the_build(build: Builder) -> None:
    (build.repo / "docs" / "link.md").symlink_to("adr/adr-001.md")
    commit(build.repo, "link")
    build.refused("is a link")


def add_attributes(repo: Path, where: str, line: str) -> None:
    """An attributes line in the commit (``.gitattributes``) or in ``.git/info/attributes``."""
    path = repo / where
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"{line}\n", "utf-8")
    if where == ".gitattributes":
        commit(repo, "attributes")


@pytest.mark.parametrize(
    ("where", "line", "changed"),
    [
        (
            ".git/info/attributes",
            "packaging/beta/LIESMICH.txt text eol=crlf",
            "packaging/beta/LIESMICH.txt",
        ),
        (".gitattributes", "*.toml text eol=crlf", "apps/gateway/pyproject.toml"),
        (".gitattributes", "docs/**/*.md text eol=crlf", "docs/beta/testanleitung.md"),
        (
            ".git/info/attributes",
            "apps/gateway/src/gateway/version.py text eol=crlf",
            "apps/gateway/src/gateway/version.py",
        ),
    ],
)
def test_a_file_that_git_archive_changes_stops_the_build(
    build: Builder, where: str, line: str, changed: str
) -> None:
    add_attributes(build.repo, where, line)
    build.refused(f"commit: {re.escape(changed)} from git archive is not the committed file")


@pytest.mark.parametrize(
    ("where", "line", "missing"),
    [
        (
            ".git/info/attributes",
            "packages/privacy/src/gw_privacy/testing.py export-ignore",
            "packages/privacy/src/gw_privacy/testing.py",
        ),
        (".git/info/attributes", "apps/web/package.json export-ignore", "apps/web/package.json"),
        (
            ".gitattributes",
            "packaging/beta/LIESMICH.txt export-ignore",
            "packaging/beta/LIESMICH.txt",
        ),
        (
            ".gitattributes",
            "*.py export-ignore",
            "apps/gateway/src/gateway/__init__.py, apps/gateway/src/gateway/version.py, "
            "packages/inference/src/gw_inference/__init__.py and 3 more",
        ),
    ],
)
def test_a_selected_file_that_git_archive_leaves_out_stops_the_build(
    build: Builder, where: str, line: str, missing: str
) -> None:
    add_attributes(build.repo, where, line)
    build.refused(f"commit: git archive left out {re.escape(missing)}: export-ignore")


def test_attributes_files_of_the_user_change_nothing(
    build: Builder, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    clean = build()
    home = tmp_path / "home"
    for folder in (home / ".config" / "git", home / "xdg" / "git"):
        folder.mkdir(parents=True)
        (folder / "attributes").write_text(
            "* text eol=crlf\n*.py export-ignore\nLIESMICH.txt export-ignore\n", "utf-8"
        )
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    # Without the builder's options git reads the file of the user (GIT_CONFIG_GLOBAL does not
    # turn it off).
    assert git(build.repo, "check-attr", "export-ignore", "--", "packaging/beta/LIESMICH.txt") == (
        "packaging/beta/LIESMICH.txt: export-ignore: set\n"
    )
    with_home = build()
    monkeypatch.setenv("XDG_CONFIG_HOME", str(home / "xdg"))
    with_xdg = build()
    for out in (with_home, with_xdg):
        assert (out / "SHA256SUMS").read_bytes() == (clean / "SHA256SUMS").read_bytes()


def test_a_selected_submodule_stops_the_build(build: Builder) -> None:
    head = git(build.repo, "rev-parse", "HEAD").strip()
    git(
        build.repo,
        "update-index",
        "--add",
        "--cacheinfo",
        f"160000,{head},packages/inference/src/gw_inference/vendored",
    )
    git(build.repo, "commit", "--quiet", "--message", "submodule")
    build.refused("packages/inference/src/gw_inference/vendored is not a regular file")


def test_a_sha256_repository_builds(build: Builder, tmp_path: Path) -> None:
    root = tmp_path / "repo-sha256"
    shutil.copytree(build.repo, root, ignore=shutil.ignore_patterns(".git"))
    git(root, "init", "--quiet", "--initial-branch=main", "--object-format=sha256")
    commit(root, "initial")
    assert len(git(root, "rev-parse", "HEAD").strip()) == 64
    out = build(repo=root)
    assert inside(set(zip_files(out / f"{TOP}.zip"))) == PACKAGE_FILES
    assert zip_read(out, "LIESMICH.txt") == REPO_FILES["packaging/beta/LIESMICH.txt"].encode()


@pytest.mark.parametrize(
    ("path", "content", "match"),
    [
        (
            "packages/inference/pyproject.toml",
            member_pyproject("gw-inference", 'readme = "README.md"'),
            "needs README.md",
        ),
        (
            "packages/inference/pyproject.toml",
            member_pyproject("gw-inference").replace('"uv_build"', '"hatchling.build"'),
            "build backend 'hatchling.build'",
        ),
        (
            "packages/inference/pyproject.toml",
            member_pyproject("gw-inference") + '\n[tool.uv.build-backend]\nmodule-root = ""\n',
            r"\[tool.uv.build-backend\]",
        ),
        (
            "packages/inference/pyproject.toml",
            member_pyproject("gw-inference", 'license-files = ["LICENSE*"]'),
            "license-files",
        ),
        (
            "tools/fake_provider/pyproject.toml",
            member_pyproject("fake-tool"),
            r"src/fake_tool/__init__.py is not in the package",
        ),
    ],
    ids=["readme", "backend", "build-backend-table", "license-files", "module"],
)
def test_build_settings_that_need_other_files_stop_the_build(
    build: Builder, path: str, content: str, match: str
) -> None:
    (build.repo / path).write_text(content, "utf-8")
    commit(build.repo, "build settings")
    build.refused(match)


@pytest.mark.parametrize(
    ("path", "name"),
    [
        ("packaging/beta/LIESMICH.txt", "LIESMICH.txt"),
        # The README.md of the repository never stands in for the one of the package.
        ("packaging/beta/README.md", "README.md"),
    ],
)
def test_missing_package_file_stops_the_build(build: Builder, path: str, name: str) -> None:
    (build.repo / path).unlink()
    commit(build.repo, f"without {path}")
    build.refused(f"lacks {re.escape(name)}")


@pytest.mark.parametrize(
    ("ref", "match"),
    [
        ("--output=/tmp/x", "is not a git revision"),
        ("", "is not a git revision"),
        ("nope", "is not a commit"),
    ],
)
def test_unknown_source_ref_is_refused(build: Builder, ref: str, match: str) -> None:
    build.refused(match, source_ref=ref)


@pytest.mark.parametrize(
    ("files", "match"),
    [
        ({"web.cdx.json": "{}"}, "python-runtime.cdx.json is not readable JSON"),
        (
            {"python-runtime.cdx.json": '{"bomFormat": "SPDX"}', "web.cdx.json": "{}"},
            "python-runtime.cdx.json is not a CycloneDX SBOM",
        ),
        (
            {"python-runtime.cdx.json": '{"bomFormat": "CycloneDX"}', "web.cdx.json": "[1"},
            "web.cdx.json is not readable JSON",
        ),
    ],
)
def test_unusable_sbom_is_refused_before_anything_is_written(
    build: Builder, tmp_path: Path, files: dict[str, str], match: str
) -> None:
    sboms = tmp_path / "sbom"
    sboms.mkdir()
    for name, text in files.items():
        (sboms / name).write_text(text, "utf-8")
    build.refused(match, sbom_dir=sboms)


# --- helpers and command line ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("version", "expected"),
    [
        ("0.1.0-beta.1", "0.1.0b1"),
        ("1.2.3-alpha.4", "1.2.3a4"),
        ("2.0.0-rc.10", "2.0.0rc10"),
        ("1.0.0", "1.0.0"),
    ],
)
def test_pep440(version: str, expected: str) -> None:
    assert build_release.pep440(version) == expected


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("packaging/beta/starten.sh", "starten.sh"),
        ("packaging/beta/README.md", "README.md"),
        ("README.md", None),
        ("docs/beta/testanleitung.md", "TESTANLEITUNG.md"),
        ("docs/beta/release-notes-0.1.0-beta.1.md", None),
        ("uv.lock", "uv.lock"),
        ("apps/gateway/src/gateway/main.py", "apps/gateway/src/gateway/main.py"),
        ("packages/privacy/tests/test_core.py", None),
        (
            "packages/privacy/src/gw_privacy/testing.py",
            "packages/privacy/src/gw_privacy/testing.py",
        ),
        ("apps/gateway-extra/x.py", None),
        ("apps/web/dist/index.html", None),
        ("tests/conftest.py", None),
    ],
)
def test_package_path(path: str, expected: str | None) -> None:
    assert build_release.package_path(path) == expected


#: Runs a git command and writes one more empty block after its output, a moment later.
LATE_LAST_BLOCK = """
import subprocess, sys, time
data = subprocess.run(sys.argv[1:], stdout=subprocess.PIPE, check=True).stdout
sys.stdout.buffer.write(data)
sys.stdout.buffer.flush()
time.sleep(0.5)
sys.stdout.buffer.write(bytes(10240))
"""


def test_an_empty_block_after_the_end_of_the_archive_is_read(
    build: Builder, monkeypatch: pytest.MonkeyPatch
) -> None:
    """git writes such a block for one archive size in twenty."""
    real_popen = subprocess.Popen

    def popen(command: list[str], **options: Any) -> subprocess.Popen[Any]:
        if "archive" in command:
            command = [sys.executable, "-c", LATE_LAST_BLOCK, *command]
        return real_popen(command, **options)

    monkeypatch.setattr(build_release.subprocess, "Popen", popen)
    build()


@pytest.mark.parametrize("end", ["sys.exit('late error')", "os.kill(os.getpid(), 9)"])
def test_git_archive_that_fails_after_the_whole_archive_stops_the_build(
    build: Builder, monkeypatch: pytest.MonkeyPatch, end: str
) -> None:
    real_popen = subprocess.Popen
    script = f"import os\n{LATE_LAST_BLOCK}sys.stdout.buffer.flush()\n{end}\n"

    def popen(command: list[str], **options: Any) -> subprocess.Popen[Any]:
        if "archive" in command:
            command = [sys.executable, "-c", script, *command]
        return real_popen(command, **options)

    monkeypatch.setattr(build_release.subprocess, "Popen", popen)
    build.refused("git archive failed")


def test_blob_id_is_the_object_id_of_git(repo: Path) -> None:
    for name in ("README.md", "packaging/beta/starten.cmd", "apps/web/package.json"):
        data = REPO_FILES[name].encode("utf-8")
        assert build_release.blob_id(data, "sha1") == git(repo, "rev-parse", f"HEAD:{name}").strip()
    # git hash-object of an empty file in a repository made with --object-format=sha256
    assert build_release.blob_id(b"", "sha256") == (
        "473a0f4c3be8a93681a267e3b1e9a7dcda1185436fe141f7749120a303721813"
    )


def test_check_blob_refuses_other_bytes_and_files_the_commit_does_not_have() -> None:
    expected = {"README.md": build_release.blob_id(b"# Gateway AI\n", "sha1")}
    build_release.check_blob("README.md", b"# Gateway AI\n", expected, "sha1")
    with pytest.raises(BuildError, match=re.escape("README.md from git archive is not the")):
        build_release.check_blob("README.md", b"# Gateway AI\r\n", expected, "sha1")
    with pytest.raises(BuildError, match=re.escape("archive gave uv.lock, which the commit")):
        build_release.check_blob("uv.lock", b"version = 1\n", expected, "sha1")


def test_every_git_call_reads_no_attributes_file_of_the_user_or_the_system(
    build: Builder, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[tuple[list[str], dict[str, str]]] = []
    real_popen = subprocess.Popen

    def popen(command: list[str], **options: Any) -> subprocess.Popen[Any]:
        calls.append((list(command), dict(options["env"])))
        return real_popen(command, **options)

    # subprocess.run starts its process with Popen too.
    monkeypatch.setattr(build_release.subprocess, "Popen", popen)
    build()
    monkeypatch.undo()
    assert {command[5] for command, _ in calls} >= {"rev-parse", "show", "ls-tree", "archive"}
    for command, env in calls:
        assert command[:5] == [
            "git",
            "-c",
            "core.autocrlf=false",
            "-c",
            f"core.attributesFile={os.devnull}",
        ]
        assert env["GIT_ATTR_NOSYSTEM"] == "1"
        assert env["GIT_CONFIG_GLOBAL"] == os.devnull
        assert env["GIT_CONFIG_NOSYSTEM"] == "1"


def test_command_line_prints_names_sizes_and_checksums(
    repo: Path,
    dist: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(build_release, "REPO_ROOT", repo)
    out = tmp_path / "cli-out"
    assert build_release.main(["--web-dist", str(dist), "--out", str(out)]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert [line.split()[0] for line in lines] == [f"{TOP}.zip", f"{TOP}.tar.gz", "SHA256SUMS"]
    digest = hashlib.sha256((out / f"{TOP}.zip").read_bytes()).hexdigest()
    assert lines[0].endswith(f"sha256 {digest}")
    assert build_release.main(["--web-dist", str(dist), "--out", str(out)]) == 2
    assert "build_release: refused: --out" in capsys.readouterr().err


def committed(path: str) -> bytes:
    """A file of the HEAD commit of this repository."""
    return subprocess.run(  # noqa: S603 - fixed git argv
        [GIT, "show", f"HEAD:{path}"],
        cwd=REPO_ROOT,
        capture_output=True,
        check=True,
        timeout=60,
    ).stdout


def test_real_head_builds(tmp_path: Path) -> None:
    manifest = json.loads((REPO_ROOT / "apps/web/package.json").read_text("utf-8"))
    version = manifest["version"]
    top = f"gateway-ai-{version}"
    out = tmp_path / "head"
    build_release.build(
        repo=REPO_ROOT, web_dist=make_dist(tmp_path / "dist-head", version), out=out
    )
    with zipfile.ZipFile(out / f"{top}.zip") as archive:
        names = {name.removeprefix(f"{top}/") for name in archive.namelist()}
        guide = archive.read(f"{top}/TESTANLEITUNG.md")
        readme = archive.read(f"{top}/README.md")
    assert guide == committed("docs/beta/testanleitung.md")
    assert readme == committed("packaging/beta/README.md")
    assert readme != committed("README.md")
    assert {
        "starten.sh",
        "starten.cmd",
        "README.md",
        "LIESMICH.txt",
        "uv.lock",
        ".python-version",
    } <= names
    assert "apps/gateway/src/gateway/launcher.py" in names
    files = {name for name in names if name and not name.endswith("/")}
    allowed = (*(f"{member}/" for member in build_release.MEMBERS), "apps/web/dist/")
    top_level = {*build_release.ROOT_FILES, *build_release.RENAMED.values()}
    assert [name for name in files if name not in top_level and not name.startswith(allowed)] == []
    assert [name for name in names if "/tests/" in f"/{name}"] == []
