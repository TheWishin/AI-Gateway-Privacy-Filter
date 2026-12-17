"""Start scripts of the beta package (``packaging/beta``).

``starten.sh`` runs in every POSIX sh (dash, bash in POSIX mode as ``/bin/sh`` on macOS): it changes
into its folder, refuses to run outside an unpacked package, explains how to install uv, runs
``uv sync --frozen --no-dev`` and hands every argument unchanged to ``gateway-start``. Here it
runs against a fake ``uv`` and a fake ``gateway-start``; nothing is installed. ``starten.cmd``
is checked as text (ASCII, LF in git, the same steps); it runs in the smoke test on Windows.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.conftest import REPO_ROOT

PACKAGING = REPO_ROOT / "packaging" / "beta"
START_SH = PACKAGING / "starten.sh"
START_CMD = PACKAGING / "starten.cmd"
UV_INSTALL_DOCS = "https://docs.astral.sh/uv/getting-started/installation/"

#: Stands in for uv: records its arguments and the environment it got, then creates the console
#: script like ``uv sync`` would (or fails when FAKE_UV_FAIL is 1).
FAKE_UV = """#!/bin/sh
printf '%s\\n' "$*" > "$RECORD/uv-args"
printf '%s\\n' "${UV_PROJECT_ENVIRONMENT-unset}" "${VIRTUAL_ENV-unset}" > "$RECORD/uv-env"
if [ "${FAKE_UV_FAIL-0}" = 1 ]; then
  exit 1
fi
mkdir -p .venv/bin
cat > .venv/bin/gateway-start <<'SCRIPT'
#!/bin/sh
for argument in "$@"; do printf '%s\\n' "$argument"; done > "$RECORD/start-args"
pwd > "$RECORD/start-cwd"
SCRIPT
chmod 755 .venv/bin/gateway-start
"""

SHELLS = [
    pytest.param(("sh",), id="sh"),
    pytest.param(("dash",), id="dash"),
    pytest.param(("bash", "--posix"), id="bash-posix"),
]


def test_packaging_folder_holds_exactly_the_start_files() -> None:
    names = sorted(path.name for path in PACKAGING.iterdir())
    assert names == ["LIESMICH.txt", "starten.cmd", "starten.sh"]


def test_start_sh_is_a_posix_script() -> None:
    lines = START_SH.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "#!/bin/sh"
    assert "set -eu" in lines
    assert "uv sync --frozen --no-dev" in START_SH.read_text(encoding="utf-8")
    assert lines[-1] == 'exec .venv/bin/gateway-start "$@"'
    assert b"\r" not in START_SH.read_bytes()


def test_start_cmd_is_ascii_and_does_the_same_steps() -> None:
    data = START_CMD.read_bytes()
    assert data.isascii()
    # LF in git; the package builder writes CR LF.
    assert b"\r" not in data
    text = data.decode("ascii")
    lines = text.splitlines()
    assert lines[0] == "@echo off"
    assert "setlocal" in lines
    assert 'cd /d "%~dp0"' in lines
    assert "uv sync --frozen --no-dev" in lines
    assert '".venv\\Scripts\\gateway-start.exe" %*' in lines
    assert "if not defined GATEWAY_NO_PAUSE pause" in lines
    assert lines[-1] == "exit /b 1"
    assert (
        'powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"' in text
    )
    assert "winget install --id=astral-sh.uv -e" in text
    assert UV_INSTALL_DOCS in text
    targets = set(re.findall(r"\bgoto (\w+)", text))
    labels = set(re.findall(r"^:(\w+)$", text, flags=re.MULTILINE))
    assert targets == labels


@pytest.mark.parametrize("path", [START_SH, START_CMD, PACKAGING / "LIESMICH.txt"])
def test_texts_use_swiss_spelling(path: Path) -> None:
    assert "\u00df" not in path.read_text(encoding="utf-8")


# --- starten.sh against a fake uv -------------------------------------------------------------


class Package:
    """An unpacked package folder (with a space in its path) and a PATH with a fake uv."""

    def __init__(self, tmp_path: Path, shell: tuple[str, ...], *, with_uv: bool = True) -> None:
        executable = shutil.which(shell[0])
        if executable is None:
            pytest.skip(f"{shell[0]} is not installed")
        self.command = [executable, *shell[1:]]
        self.folder = tmp_path / "gateway ai beta"
        self.folder.mkdir()
        shutil.copy(START_SH, self.folder / "starten.sh")
        (self.folder / "pyproject.toml").write_text("[project]\n", encoding="utf-8")
        (self.folder / "uv.lock").write_text("version = 1\n", encoding="utf-8")
        self.record = tmp_path / "record"
        self.record.mkdir()
        self.tools = tmp_path / "tools"
        self.tools.mkdir()
        for tool in ("dirname", "cat", "mkdir", "chmod"):
            found = shutil.which(tool)
            assert found is not None, tool
            (self.tools / tool).symlink_to(found)
        if with_uv:
            uv = self.tools / "uv"
            uv.write_text(FAKE_UV, encoding="utf-8")
            uv.chmod(0o755)
        self.cwd = tmp_path

    def run(self, *arguments: str, **environment: str) -> subprocess.CompletedProcess[str]:
        env = {"PATH": str(self.tools), "RECORD": str(self.record), **environment}
        return subprocess.run(  # noqa: S603 - a fixed shell runs the script under test
            [*self.command, str(self.folder / "starten.sh"), *arguments],
            cwd=self.cwd,
            env=env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )

    def recorded(self, name: str) -> list[str]:
        return (self.record / name).read_text(encoding="utf-8").splitlines()


@pytest.mark.parametrize("shell", SHELLS)
def test_start_sh_installs_and_hands_every_argument_to_gateway_start(
    shell: tuple[str, ...], tmp_path: Path
) -> None:
    package = Package(tmp_path, shell)
    result = package.run(
        "--port", "8187", "--openai", "zwei Worte", UV_PROJECT_ENVIRONMENT="/x", VIRTUAL_ENV="/y"
    )
    assert result.returncode == 0, result.stderr
    assert package.recorded("uv-args") == ["sync --frozen --no-dev"]
    # uv installs into .venv in the package folder, whatever the environment says.
    assert package.recorded("uv-env") == ["unset", "unset"]
    assert package.recorded("start-args") == ["--port", "8187", "--openai", "zwei Worte"]
    assert Path(package.recorded("start-cwd")[0]).resolve() == package.folder.resolve()
    assert "Erster Start: uv lädt die nötigen Pakete" in result.stdout
    again = package.run()
    assert again.returncode == 0, again.stderr
    assert "Erster Start" not in again.stdout
    assert package.recorded("start-args") == []


@pytest.mark.parametrize("shell", SHELLS)
def test_start_sh_without_uv_explains_the_installation(
    shell: tuple[str, ...], tmp_path: Path
) -> None:
    package = Package(tmp_path, shell, with_uv=False)
    result = package.run()
    assert result.returncode == 1
    assert "curl -LsSf https://astral.sh/uv/install.sh | sh" in result.stderr
    assert "brew install uv" in result.stderr
    assert UV_INSTALL_DOCS in result.stderr
    assert not (package.folder / ".venv").exists()


@pytest.mark.parametrize("shell", SHELLS)
def test_start_sh_stops_when_uv_sync_fails(shell: tuple[str, ...], tmp_path: Path) -> None:
    package = Package(tmp_path, shell)
    result = package.run(FAKE_UV_FAIL="1")
    assert result.returncode == 1
    assert "Internetverbindung" in result.stderr
    assert "uv self update" in result.stderr
    assert not (package.record / "start-args").exists()


@pytest.mark.parametrize("shell", SHELLS)
def test_start_sh_outside_an_unpacked_package_stops(shell: tuple[str, ...], tmp_path: Path) -> None:
    package = Package(tmp_path, shell)
    os.remove(package.folder / "uv.lock")
    result = package.run()
    assert result.returncode == 1
    assert "nicht vollständig entpackt" in result.stderr
    assert not (package.record / "uv-args").exists()
