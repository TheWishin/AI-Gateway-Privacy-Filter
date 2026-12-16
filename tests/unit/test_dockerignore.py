""".dockerignore keeps git-ignored secrets and local data out of the image at any depth
(secrets-ci-ops-03), without dropping a file the Dockerfile copies.

``_excluded`` follows Docker's matcher (moby/patternmatcher, used by BuildKit for .dockerignore):
patterns are cleaned paths relative to the context root, ``**`` spans any number of folders,
``*`` and ``?`` stay within one, and a file is excluded when it or one of its parent folders
matches. Only synthetic paths; no file is created.
"""

from __future__ import annotations

import posixpath
import re
import shutil
import subprocess

import pytest

from tests.conftest import REPO_ROOT

#: Git-ignored files that hold secrets or local data, at the root and inside the folders that
#: the Dockerfile copies whole (apps/gateway, packages/*, tools/fake_provider, apps/web). Editor
#: folders count: run configurations there can hold provider keys as environment settings.
SECRET_AND_DATA_PATHS = (
    ".env",
    "apps/gateway/.env",
    "apps/gateway/.env.local",
    "apps/web/.env.production",
    "tools/fake_provider/.env",
    "apps/gateway/var/gateway-demo.sqlite3",
    "apps/gateway/var/demo.env",
    "var/demo.env",
    "packages/privacy/var/cache.bin",
    "apps/gateway/gateway-demo.sqlite3",
    "apps/gateway/dev.key",
    "apps/gateway/src/local.pem",
    "packages/privacy/secrets/token.txt",
    "data/local/sample.jsonl",
    "packages/inference/models/classifier.gguf",
    "packages/inference/models/pytorch_model.bin",
    "packages/inference/models/blobs/sha256-synthetic",
    "models/manifests/registry/library/demo/latest",
    "packages/inference/weights.safetensors",
    "packages/inference/model.onnx",
    "apps/gateway/server.log",
    "apps/web/playwright-report/index.html",
    "apps/web/test-results/flow/trace.zip",
    "infra/.terraform/state.json",
    "infra/terraform.tfstate",
    "infra/terraform.tfstate.backup",
    "apps/gateway/.idea/workspace.xml",
    "apps/gateway/.vscode/launch.json",
    "apps/web/.vscode/settings.json",
    "packages/privacy/.venv/pyvenv.cfg",
    "tools/fake_provider/venv/pyvenv.cfg",
    "packages/privacy/.hypothesis/examples/sample",
    "apps/gateway/.pytest_cache/v/cache/lastfailed",
    "apps/gateway/.coverage",
    "packages/privacy/.coverage.host.1234",
    "apps/gateway/htmlcov/index.html",
)

#: SQLite files next to a database (write-ahead log, journal): not covered by ``*.sqlite3`` in
#: .gitignore, but they hold the same data, so .dockerignore drops them as well.
SQLITE_SIDE_FILES = (
    "apps/gateway/gateway-demo.sqlite3-wal",
    "apps/gateway/gateway-demo.sqlite3-shm",
    "packages/inference/local.sqlite3-journal",
)


def _patterns() -> list[tuple[bool, re.Pattern[str]]]:
    """(is_exception, regex) per line, as Docker reads .dockerignore."""
    compiled: list[tuple[bool, re.Pattern[str]]] = []
    for raw in (REPO_ROOT / ".dockerignore").read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        exception = line.startswith("!")
        pattern = posixpath.normpath(line.removeprefix("!").strip()).lstrip("/")
        compiled.append((exception, re.compile(_to_regex(pattern))))
    return compiled


def _to_regex(pattern: str) -> str:
    out = "^"
    i = 0
    while i < len(pattern):
        char = pattern[i]
        if pattern.startswith("**", i):
            i += 2
            if pattern.startswith("/", i):
                i += 1
            out += ".*" if i == len(pattern) else "(.*/)?"
            continue
        if char == "*":
            out += "[^/]*"
        elif char == "?":
            out += "[^/]"
        elif char in "[]":
            out += char
        else:
            out += re.escape(char)
        i += 1
    return out + "$"


def _excluded(path: str, patterns: list[tuple[bool, re.Pattern[str]]]) -> bool:
    parts = path.split("/")
    candidates = ["/".join(parts[: i + 1]) for i in range(len(parts))]
    excluded = False
    for exception, regex in patterns:
        if exception != excluded:
            continue
        if any(regex.match(candidate) for candidate in candidates):
            excluded = not exception
    return excluded


def _copy_sources() -> list[str]:
    """Build-context sources of every COPY line of the Dockerfile (not ``COPY --from``)."""
    sources: list[str] = []
    for line in (REPO_ROOT / "Dockerfile").read_text().splitlines():
        words = line.split()
        if len(words) >= 3 and words[0] == "COPY" and not words[1].startswith("--"):
            sources.extend(words[1:-1])
    return sources


def _git(*args: str) -> str:
    git = shutil.which("git")
    if git is None or not (REPO_ROOT / ".git").exists():
        pytest.skip("needs a git checkout")
    result = subprocess.run(  # noqa: S603 - fixed arguments, no shell
        [git, "-C", str(REPO_ROOT), *args], capture_output=True, text=True, check=False
    )
    return result.stdout


def test_matcher_follows_docker_semantics() -> None:
    patterns = [(False, re.compile(_to_regex("var"))), (False, re.compile(_to_regex("**/x*")))]
    assert _excluded("var/demo.env", patterns)
    assert not _excluded("apps/gateway/var/demo.env", patterns)
    assert _excluded("a/b/xy/file.txt", patterns)
    assert _excluded("xy", patterns)
    assert not _excluded("a/yx", patterns)


@pytest.mark.parametrize("path", SECRET_AND_DATA_PATHS + SQLITE_SIDE_FILES)
def test_secret_and_data_files_stay_out_of_the_build_context(path: str) -> None:
    assert _excluded(path, _patterns())


def test_sample_paths_are_git_ignored() -> None:
    """The list mirrors .gitignore: every sample is a file git would never commit."""
    ignored = set(_git("check-ignore", "--no-index", "--", *SECRET_AND_DATA_PATHS).splitlines())
    missing = [path for path in SECRET_AND_DATA_PATHS if path not in ignored]
    assert missing == []


def test_every_tracked_file_the_dockerfile_copies_stays_in_the_build_context() -> None:
    sources = _copy_sources()
    assert {"apps/gateway/", "apps/web/", "pyproject.toml", "uv.lock"} <= set(sources)
    tracked = _git("ls-files", "--", *sources).splitlines()
    assert len(tracked) > 50
    patterns = _patterns()
    assert [path for path in tracked if _excluded(path, patterns)] == []
