#!/usr/bin/env python3
"""Build the beta package of Gateway AI from a git commit (standard library only).

    python3 scripts/build_release.py --web-dist apps/web/dist --out <empty dir>
        [--sbom-dir <dir>] [--version 0.1.0-beta.1] [--source-ref HEAD]

Writes into ``--out``:

* ``gateway-ai-<v>.zip`` and ``gateway-ai-<v>.tar.gz``, each with the single top folder
  ``gateway-ai-<v>/``;
* with ``--sbom-dir``: ``gateway-ai-<v>-python-runtime.cdx.json`` and
  ``gateway-ai-<v>-web.cdx.json``, copies of ``python-runtime.cdx.json`` and ``web.cdx.json``
  (``scripts/generate_sboms.py``);
* ``SHA256SUMS``: one line ``<sha256>  <file name>`` for every other file, sorted by name.

Content. Every file comes from the commit (``git archive`` of ``--source-ref``), never from
the working tree, with one exception: the prebuilt console ``apps/web/dist`` comes from
``--web-dist``. An explicit allowlist selects the files: the root files uv needs
(``pyproject.toml``, ``uv.lock``, ``.python-version``), the workspace members without their
tests, the start scripts, ``README.md`` and ``LIESMICH.txt`` from ``packaging/beta`` (the
``README.md`` of the repository stays out) and ``docs/beta/testanleitung.md`` as
``TESTANLEITUNG.md``. A selected path inside ``.git``, ``node_modules``, ``var``, ``.venv``
or ``__pycache__``, any ``.env`` file and any symbolic link stop the build instead of being
skipped. The build settings of every ``pyproject.toml`` in the package are checked, so that
``uv sync`` in the package finds every file it needs.

Checks. The version has the form ``1.2.3`` or ``1.2.3-beta.4`` (alpha, beta, rc) and equals
``apps/web/package.json``, ``PRODUCT_VERSION`` in ``gateway/version.py`` and, as PEP 440
(``1.2.3b4``), the version of every ``pyproject.toml``. The console must have been built for
this version and must contain ``THIRD_PARTY_NOTICES.md``, the licence texts of the packages in
its bundle. ``--out`` must be empty.

Committed bytes. Git reads no attributes file of the user or the system
(``core.attributesFile`` is the null device, ``GIT_ATTR_NOSYSTEM=1``). ``git archive`` still
applies ``.gitattributes`` files in the commit and ``.git/info/attributes``, so every file
taken from the commit is checked against its object id in ``git ls-tree`` (the hash of
``blob <length>``, a zero byte and the content, with the hash algorithm of the object format
of the repository), and every selected file of the commit must arrive: a line end
conversion, a substitution or an ``export-ignore`` stops the build.

Reproducible. Entries are sorted, every timestamp is the commit time, owner and group are 0
without names, files have mode 0644 (``starten.sh`` 0755), folders 0755; the zip file marks
its entries as Unix entries, the gzip header has no file name and the commit time. Building
the same commit with the same console twice gives identical files. ``starten.cmd`` is written
with CR LF line ends (after the check above); every other file is byte for byte the committed
one.

Exit codes: 0 package built, 2 refused (the message names the reason).
"""

from __future__ import annotations

import argparse
import ast
import gzip
import hashlib
import io
import json
import os
import re
import stat
import subprocess
import sys
import tarfile
import time
import tomllib
import zipfile
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PRODUCT = "gateway-ai"
VERSION_PATTERN = re.compile(r"(\d+)\.(\d+)\.(\d+)(?:-(alpha|beta|rc)\.(\d+))?")
PEP440_LABELS = {"alpha": "a", "beta": "b", "rc": "rc"}

#: Root files of the package, taken from the commit under the same path.
ROOT_FILES = ("pyproject.toml", "uv.lock", ".python-version")
#: Workspace members (uv.lock installs all of them); their tests stay out.
MEMBERS = ("apps/gateway", "packages/privacy", "packages/inference", "tools/fake_provider")
#: Files of the package that live elsewhere in the repository. The package has its own short
#: README.md (it is also the readme of the root pyproject.toml); the one of the repository
#: describes the repository.
RENAMED = {
    "packaging/beta/starten.sh": "starten.sh",
    "packaging/beta/starten.cmd": "starten.cmd",
    "packaging/beta/README.md": "README.md",
    "packaging/beta/LIESMICH.txt": "LIESMICH.txt",
    "docs/beta/testanleitung.md": "TESTANLEITUNG.md",
}
#: Files that only feed the version checks.
VERSION_SOURCES = ("apps/web/package.json", "apps/gateway/src/gateway/version.py")
#: Options of every git call: no attributes file of the user (``_git_environment`` turns off
#: the one of the system) and no line end conversion.
GIT_OPTIONS = ("-c", "core.autocrlf=false", "-c", f"core.attributesFile={os.devnull}")
#: Object formats of git; each names the hash algorithm of its object ids.
OBJECT_FORMATS = frozenset({"sha1", "sha256"})
WEB_DIST = "apps/web/dist"
#: Licence texts of the packages in the console, written by its build (apps/web/vite.config.ts).
NOTICES = f"{WEB_DIST}/THIRD_PARTY_NOTICES.md"
REQUIRED = (*RENAMED.values(), *ROOT_FILES, *(f"{member}/pyproject.toml" for member in MEMBERS))
#: Path parts that never belong in the package; a selected path with one stops the build.
DENIED_PARTS = frozenset({".git", "node_modules", "var", ".venv", "__pycache__"})
EXECUTABLE = frozenset({"starten.sh"})
CRLF = frozenset({"starten.cmd"})
FILE_MODE = 0o644
EXECUTABLE_MODE = 0o755
DIRECTORY_MODE = 0o755
COMPRESS_LEVEL = 9
SBOMS = {"python-runtime.cdx.json": "python-runtime", "web.cdx.json": "web"}
CHECKSUMS = "SHA256SUMS"


class BuildError(Exception):
    """The build is refused; the message names the reason."""


@dataclass(frozen=True)
class Source:
    """The commit the package is built from."""

    commit: str
    timestamp: int


def is_release_version(version: str) -> bool:
    return VERSION_PATTERN.fullmatch(version) is not None


def pep440(version: str) -> str:
    """``0.1.0-beta.1`` → ``0.1.0b1``; ``1.2.3`` stays."""
    match = VERSION_PATTERN.fullmatch(version)
    if match is None:
        raise BuildError(f"version {version!r} is not of the form 1.2.3 or 1.2.3-beta.4")
    major, minor, patch, label, number = match.groups()
    base = f"{major}.{minor}.{patch}"
    return base if label is None else f"{base}{PEP440_LABELS[label]}{number}"


# --- git ----------------------------------------------------------------------------------------


def _git_environment() -> dict[str, str]:
    """No configuration and no attributes file of the user or the system, no prompt.

    ``GIT_CONFIG_GLOBAL`` does not turn off the attributes file of the user
    (``~/.config/git/attributes``); ``GIT_OPTIONS`` does. ``.gitattributes`` files in the
    commit and ``.git/info/attributes`` still apply to ``git archive``; ``committed_files``
    refuses what they change or leave out.
    """
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_CONFIG_NOSYSTEM="1",
        GIT_ATTR_NOSYSTEM="1",
        GIT_TERMINAL_PROMPT="0",
    )
    return env


def _git_output(repo: Path, *arguments: str) -> bytes:
    try:
        result = subprocess.run(
            ["git", *GIT_OPTIONS, *arguments],
            cwd=repo,
            env=_git_environment(),
            capture_output=True,
            check=False,
        )
    except OSError as error:
        raise BuildError(f"cannot run git: {error}") from error
    if result.returncode != 0:
        message = result.stderr.decode("utf-8", "replace").strip()[:300]
        raise BuildError(f"git {arguments[0]} failed: {message}")
    return result.stdout


def _git(repo: Path, *arguments: str) -> str:
    return _git_output(repo, *arguments).decode("utf-8", "replace").strip()


def resolve_source(repo: Path, ref: str) -> Source:
    if not ref or ref.startswith("-"):
        raise BuildError(f"source ref {ref!r} is not a git revision")
    try:
        commit = _git(repo, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")
    except BuildError:
        raise BuildError(f"source ref {ref!r} is not a commit of {repo}") from None
    timestamp = int(_git(repo, "show", "-s", "--format=%ct", commit))
    return Source(commit=commit, timestamp=timestamp)


def archive_members(repo: Path, commit: str) -> Iterator[tuple[tarfile.TarInfo, bytes | None]]:
    """Every entry of ``git archive`` of the commit, with the data of regular files."""
    try:
        process = subprocess.Popen(
            ["git", *GIT_OPTIONS, "archive", "--format=tar", commit],
            cwd=repo,
            env=_git_environment(),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
    except OSError as error:
        raise BuildError(f"cannot run git: {error}") from error
    if process.stdout is None or process.stderr is None:  # pragma: no cover - PIPE given
        raise BuildError("git archive has no output pipe")
    completed = False
    try:
        with tarfile.open(fileobj=process.stdout, mode="r|") as stream:
            for member in stream:
                handle = stream.extractfile(member) if member.isreg() else None
                yield member, None if handle is None else handle.read()
        # Depending on the size of the archive, git writes one more empty block after the end mark.
        # Read it: a pipe that closes before it ends git with an error.
        process.stdout.read()
        completed = True
    finally:
        process.stdout.close()
        if not completed:
            # The caller stopped early (a refusal): end git, keep the caller's reason.
            process.kill()
        stderr = process.stderr.read()
        process.stderr.close()
        returncode = process.wait()
    if returncode != 0:
        message = stderr.decode("utf-8", "replace").strip()[:300]
        raise BuildError(f"git archive failed: {message}")


def object_format(repo: Path) -> str:
    """The hash algorithm of the object ids of the repository: ``sha1`` or ``sha256``."""
    name = _git(repo, "rev-parse", "--show-object-format")
    if name not in OBJECT_FORMATS:
        raise BuildError(f"git object format {name!r} is not supported")
    return name


def blob_id(data: bytes, algorithm: str) -> str:
    """The object id that git gives a file with this content (``git hash-object``)."""
    # The algorithm is the one of the repository; the id finds changed bytes, not attacks.
    digest = hashlib.new(algorithm, usedforsecurity=False)
    digest.update(b"blob %d\0" % len(data))
    digest.update(data)
    return digest.hexdigest()


def selected_blobs(repo: Path, commit: str) -> dict[str, str]:
    """Every file of the commit that the build reads (``git ls-tree``): path → object id."""
    blobs: dict[str, str] = {}
    listing = _git_output(repo, "ls-tree", "-r", "-z", "--full-tree", commit)
    for record in filter(None, listing.split(b"\0")):
        info, tab, raw_path = record.partition(b"\t")
        fields = info.decode("ascii", "replace").split(" ")
        if not tab or len(fields) != 3:
            raise BuildError("git ls-tree gave an entry of an unknown form")
        _mode, kind, object_id = fields
        path = raw_path.decode("utf-8", "surrogateescape")
        if not is_selected(path):
            continue
        if kind != "blob":
            # With -r only a submodule is no blob; git archive leaves its files out.
            raise BuildError(f"commit: {path} is not a regular file")
        blobs[path] = object_id
    return blobs


def check_blob(name: str, data: bytes, expected: Mapping[str, str], algorithm: str) -> None:
    """The file from ``git archive`` is byte for byte the committed one."""
    if name not in expected:
        raise BuildError(f"commit: git archive gave {name}, which the commit does not have")
    if blob_id(data, algorithm) != expected[name]:
        raise BuildError(
            f"commit: {name} from git archive is not the committed file; an attributes file "
            "(.gitattributes or .git/info/attributes) changed it"
        )


# --- selection ----------------------------------------------------------------------------------


def package_path(path: str) -> str | None:
    """The path of a committed file inside the package, or ``None`` when it stays out."""
    if path in RENAMED:
        return RENAMED[path]
    if path in ROOT_FILES:
        return path
    for member in MEMBERS:
        if path.startswith(f"{member}/"):
            inside = path.removeprefix(f"{member}/").split("/")
            return None if "tests" in inside else path
    return None


def is_selected(path: str) -> bool:
    """A committed file that the build reads: a package file or a file of the version checks."""
    return package_path(path) is not None or path in VERSION_SOURCES


def is_env_file(name: str) -> bool:
    return name == ".env" or name.startswith(".env.") or name.endswith(".env")


def check_allowed(path: str, origin: str) -> None:
    parts = path.split("/")
    denied = sorted(DENIED_PARTS.intersection(parts))
    if denied:
        raise BuildError(f"{origin}: {path} is inside {denied[0]}, which never goes in the package")
    if is_env_file(parts[-1]):
        raise BuildError(
            f"{origin}: {path} is an environment file, which never goes in the package"
        )


def committed_files(repo: Path, source: Source) -> tuple[dict[str, bytes], dict[str, bytes]]:
    """Package files (package path → data) and the files of the version checks.

    Every file is checked against its object id in the commit, and every selected file of
    the commit must arrive (``export-ignore`` in an attributes file leaves files out).
    """
    algorithm = object_format(repo)
    expected = selected_blobs(repo, source.commit)
    files: dict[str, bytes] = {}
    versions: dict[str, bytes] = {}
    arrived: set[str] = set()
    for member, data in archive_members(repo, source.commit):
        name = member.name.removeprefix("./").rstrip("/")
        target = package_path(name)
        if member.issym() or member.islnk():
            raise BuildError(f"commit: {name} is a link; the package takes no links")
        if member.isdir() or not name:
            continue
        if not member.isreg() or data is None:
            if target is not None:
                raise BuildError(f"commit: {name} is not a regular file")
            continue
        if not is_selected(name):
            continue
        check_blob(name, data, expected, algorithm)
        arrived.add(name)
        if name in VERSION_SOURCES:
            versions[name] = data
        if target is None:
            continue
        check_allowed(name, "commit")
        if target in files:
            raise BuildError(f"commit: two files for {target}")
        files[target] = data
    missing = sorted(expected.keys() - arrived)
    if missing:
        more = f" and {len(missing) - 3} more" if len(missing) > 3 else ""
        raise BuildError(
            f"commit: git archive left out {', '.join(missing[:3])}{more}: export-ignore in an "
            "attributes file (.gitattributes or .git/info/attributes)"
        )
    return files, versions


def web_dist_files(web_dist: Path) -> dict[str, bytes]:
    """The built console from disk: regular files only, no link anywhere."""
    if web_dist.is_symlink() or not web_dist.is_dir():
        raise BuildError(f"--web-dist {web_dist} is not a folder")
    files: dict[str, bytes] = {}
    for folder, subfolders, names in os.walk(web_dist, followlinks=False):
        here = Path(folder)
        for name in sorted(subfolders + names):
            path = here / name
            relative = path.relative_to(web_dist).as_posix()
            target = f"{WEB_DIST}/{relative}"
            info = path.lstat()
            if stat.S_ISLNK(info.st_mode):
                raise BuildError(f"--web-dist: {relative} is a link; the package takes no links")
            check_allowed(target, "--web-dist")
            if stat.S_ISDIR(info.st_mode):
                continue
            if not stat.S_ISREG(info.st_mode):
                raise BuildError(f"--web-dist: {relative} is not a regular file")
            files[target] = path.read_bytes()
    if f"{WEB_DIST}/index.html" not in files:
        raise BuildError(f"--web-dist {web_dist} has no index.html; build the console first")
    if not any(name.startswith(f"{WEB_DIST}/assets/") for name in files):
        raise BuildError(f"--web-dist {web_dist} has no assets folder; build the console first")
    if not files.get(NOTICES, b"").strip():
        raise BuildError(f"--web-dist {web_dist} has no licence texts; build the console first")
    return files


# --- checks -------------------------------------------------------------------------------------


def _toml(data: bytes, origin: str) -> dict[str, object]:
    try:
        return tomllib.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        raise BuildError(f"{origin} is not valid TOML: {error}") from error


def _table(value: object) -> dict[str, object]:
    return value if isinstance(value, dict) else {}


def check_versions(version: str, files: Mapping[str, bytes], versions: Mapping[str, bytes]) -> None:
    expected = pep440(version)
    for name in VERSION_SOURCES:
        if name not in versions:
            raise BuildError(f"commit has no {name}")
    try:
        manifest = json.loads(versions["apps/web/package.json"])
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise BuildError(f"apps/web/package.json is not valid JSON: {error}") from error
    if not isinstance(manifest, dict) or manifest.get("version") != version:
        found = manifest.get("version") if isinstance(manifest, dict) else None
        raise BuildError(f"version {version} differs from apps/web/package.json ({found})")
    product = _product_version(versions["apps/gateway/src/gateway/version.py"])
    if product != version:
        raise BuildError(f"version {version} differs from PRODUCT_VERSION ({product})")
    for name in sorted(n for n in files if n == "pyproject.toml" or n.endswith("/pyproject.toml")):
        found = _table(_toml(files[name], name).get("project")).get("version")
        if found != expected:
            raise BuildError(f"version {version} is {expected} in PEP 440, {name} says {found}")


def _product_version(source: bytes) -> object:
    try:
        tree = ast.parse(source)
    except SyntaxError as error:
        raise BuildError(f"gateway/version.py does not parse: {error}") from error
    for node in tree.body:
        target = node.target if isinstance(node, ast.AnnAssign) else None
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            target = node.targets[0]
        if isinstance(target, ast.Name) and target.id == "PRODUCT_VERSION":
            value = node.value if isinstance(node, ast.Assign | ast.AnnAssign) else None
            if isinstance(value, ast.Constant):
                return value.value
    return None


def module_name(project_name: str) -> str:
    """The module name that uv_build derives from a project name."""
    return re.sub(r"[-_.]+", "_", project_name).lower()


def check_build_settings(files: Mapping[str, bytes]) -> None:
    """Every file that the build of a workspace member needs is in the package.

    ``uv sync`` installs the members from the package folder with uv_build. A readme or
    licence file, a ``[tool.uv.build-backend]`` table or another build backend could need
    files outside the allowlist; such a change has to extend this builder first.
    """
    for name in sorted(n for n in files if n == "pyproject.toml" or n.endswith("/pyproject.toml")):
        base = name.removesuffix("pyproject.toml")
        data = _toml(files[name], name)
        project = _table(data.get("project"))
        uv = _table(_table(data.get("tool")).get("uv"))
        if "build-backend" in uv:
            raise BuildError(f"{name}: [tool.uv.build-backend] is not supported by this builder")
        if "license-files" in project:
            raise BuildError(f"{name}: license-files is not supported by this builder")
        needed = []
        readme = project.get("readme")
        if isinstance(readme, str):
            needed.append(readme)
        elif isinstance(readme, dict) and isinstance(readme.get("file"), str):
            needed.append(readme["file"])
        licence = project.get("license")
        if isinstance(licence, dict) and isinstance(licence.get("file"), str):
            needed.append(licence["file"])
        for relative in needed:
            if f"{base}{relative}" not in files:
                raise BuildError(f"{name} needs {relative}, which is not in the package")
        if name == "pyproject.toml":
            continue
        backend = _table(data.get("build-system")).get("build-backend")
        if backend != "uv_build":
            raise BuildError(f"{name}: build backend {backend!r} is not supported by this builder")
        module = module_name(str(project.get("name", "")))
        if f"{base}src/{module}/__init__.py" not in files:
            raise BuildError(f"{name}: src/{module}/__init__.py is not in the package")


def check_console_version(files: Mapping[str, bytes], version: str) -> None:
    """The console shows the version in «Über Gateway AI»; it must be the one of the package.

    The bundler writes the version as a string literal, in one of the three quote styles of
    JavaScript.
    """
    markers = [f"{quote}{version}{quote}".encode("ascii") for quote in ('"', "'", "`")]
    scripts = [
        data
        for name, data in files.items()
        if name.startswith(f"{WEB_DIST}/assets/") and name.endswith(".js")
    ]
    if not any(marker in data for data in scripts for marker in markers):
        raise BuildError(f"--web-dist was not built for version {version}; build the console again")


# --- archives -----------------------------------------------------------------------------------


@dataclass(frozen=True)
class Entry:
    path: str
    data: bytes | None  # None: folder
    mode: int


def package_entries(files: Mapping[str, bytes], top: str) -> list[Entry]:
    """Folders and files below ``top``, sorted, with the modes and line ends of the package."""
    folders = {top}
    entries: list[Entry] = []
    for name, data in files.items():
        parts = name.split("/")
        for depth in range(1, len(parts)):
            folders.add("/".join([top, *parts[:depth]]))
        content = data
        if name in CRLF:
            if not data.isascii():
                raise BuildError(f"{name} must be ASCII")
            content = data.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
        mode = EXECUTABLE_MODE if name in EXECUTABLE else FILE_MODE
        entries.append(Entry(f"{top}/{name}", content, mode))
    entries.extend(Entry(folder, None, DIRECTORY_MODE) for folder in folders)
    return sorted(entries, key=lambda entry: entry.path + ("/" if entry.data is None else ""))


def write_zip(path: Path, entries: Sequence[Entry], timestamp: int) -> None:
    date_time = time.gmtime(timestamp)[:6]
    with zipfile.ZipFile(path, "w") as archive:
        for entry in entries:
            if entry.data is None:
                info = zipfile.ZipInfo(f"{entry.path}/", date_time)
                info.external_attr = ((stat.S_IFDIR | entry.mode) << 16) | 0x10
                data = b""
                info.compress_type = zipfile.ZIP_STORED
            else:
                info = zipfile.ZipInfo(entry.path, date_time)
                info.external_attr = (stat.S_IFREG | entry.mode) << 16
                data = entry.data
                info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 3  # Unix: the modes in external_attr count
            archive.writestr(info, data, compresslevel=COMPRESS_LEVEL)


def write_tar_gz(path: Path, entries: Sequence[Entry], timestamp: int) -> None:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w", format=tarfile.PAX_FORMAT) as archive:
        for entry in entries:
            info = tarfile.TarInfo(entry.path)
            info.mtime = timestamp
            info.mode = entry.mode
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            if entry.data is None:
                info.type = tarfile.DIRTYPE
                archive.addfile(info)
            else:
                info.size = len(entry.data)
                archive.addfile(info, io.BytesIO(entry.data))
    # gzip.compress writes no file name; the header time is the commit time.
    path.write_bytes(
        gzip.compress(buffer.getvalue(), compresslevel=COMPRESS_LEVEL, mtime=timestamp)
    )


def read_sboms(sbom_dir: Path) -> dict[str, bytes]:
    """The SBOMs to publish (file name in ``--out`` → data), checked before anything is written."""
    sboms: dict[str, bytes] = {}
    for source_name, kind in SBOMS.items():
        source = sbom_dir / source_name
        try:
            data = source.read_bytes()
            document = json.loads(data)
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
            raise BuildError(f"--sbom-dir: {source_name} is not readable JSON: {error}") from error
        if not isinstance(document, dict) or document.get("bomFormat") != "CycloneDX":
            raise BuildError(f"--sbom-dir: {source_name} is not a CycloneDX SBOM")
        sboms[kind] = data
    return sboms


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def write_checksums(out: Path) -> Path:
    names = sorted(path.name for path in out.iterdir() if path.name != CHECKSUMS)
    lines = "".join(f"{sha256(out / name)}  {name}\n" for name in names)
    target = out / CHECKSUMS
    target.write_text(lines, encoding="ascii", newline="\n")
    return target


# --- build --------------------------------------------------------------------------------------


def check_out(out: Path) -> None:
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise BuildError(f"--out {out} must be an empty folder")


def build(
    *,
    repo: Path,
    web_dist: Path,
    out: Path,
    version: str | None = None,
    sbom_dir: Path | None = None,
    source_ref: str = "HEAD",
) -> list[Path]:
    """Build the package; returns the written files, ``SHA256SUMS`` last."""
    if version is not None and not is_release_version(version):
        raise BuildError(f"version {version!r} is not of the form 1.2.3 or 1.2.3-beta.4")
    check_out(out)
    source = resolve_source(repo, source_ref)
    files, versions = committed_files(repo, source)
    if version is None:
        try:
            version = str(json.loads(versions["apps/web/package.json"])["version"])
        except (KeyError, TypeError, ValueError) as error:
            raise BuildError("apps/web/package.json has no version") from error
        if not is_release_version(version):
            raise BuildError(f"apps/web/package.json: {version!r} is no release version")
    missing = [name for name in REQUIRED if name not in files]
    if missing:
        raise BuildError(f"commit {source.commit[:12]} lacks {', '.join(missing)}")
    check_versions(version, files, versions)
    check_build_settings(files)
    console = web_dist_files(web_dist)
    check_console_version(console, version)
    files.update(console)
    sboms = {} if sbom_dir is None else read_sboms(sbom_dir)

    out.mkdir(parents=True, exist_ok=True)
    top = f"{PRODUCT}-{version}"
    entries = package_entries(files, top)
    written = [out / f"{top}.zip", out / f"{top}.tar.gz"]
    write_zip(written[0], entries, source.timestamp)
    write_tar_gz(written[1], entries, source.timestamp)
    for kind, data in sboms.items():
        target = out / f"{top}-{kind}.cdx.json"
        target.write_bytes(data)
        written.append(target)
    written.append(write_checksums(out))
    return written


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--web-dist", type=Path, required=True, help="built console (apps/web)")
    parser.add_argument("--out", type=Path, required=True, help="empty output folder")
    parser.add_argument("--sbom-dir", type=Path, help="folder of scripts/generate_sboms.py")
    parser.add_argument("--version", help="release version, default: apps/web/package.json")
    parser.add_argument("--source-ref", default="HEAD", help="git revision to package")
    args = parser.parse_args(argv)
    try:
        written = build(
            repo=REPO_ROOT,
            web_dist=args.web_dist.resolve(),
            out=args.out.resolve(),
            version=args.version,
            sbom_dir=None if args.sbom_dir is None else args.sbom_dir.resolve(),
            source_ref=args.source_ref,
        )
    except BuildError as error:
        print(f"build_release: refused: {error}", file=sys.stderr)
        return 2
    for path in written:
        print(f"{path.name}  {path.stat().st_size} bytes  sha256 {sha256(path)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
