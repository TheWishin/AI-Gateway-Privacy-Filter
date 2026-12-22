"""Start scripts of the beta package (``packaging/beta``).

``starten.sh`` runs in every POSIX sh (dash, bash in POSIX mode as ``/bin/sh`` on macOS): it refuses
Git Bash, MSYS and Cygwin on Windows, changes into its folder, refuses to run outside an unpacked
package, explains how to install uv, clears the Python paths of the environment and the uv settings
that stop ``uv sync`` here, makes uv use its own Python, runs ``uv sync --frozen --no-dev`` and
hands every argument unchanged to ``gateway-start``. Here it runs against a fake ``uv`` and a fake
``gateway-start``; nothing is installed. ``starten.cmd`` is checked as text (ASCII, LF in git, the
same steps, its settings on every start); it runs in the smoke test on Windows.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.conftest import REPO_ROOT
from tests.unit.supply_chain.support import load_script

beta_smoke = load_script("beta_smoke")

PACKAGING = REPO_ROOT / "packaging" / "beta"
START_SH = PACKAGING / "starten.sh"
START_CMD = PACKAGING / "starten.cmd"
UV_INSTALL_DOCS = "https://docs.astral.sh/uv/getting-started/installation/"
UV_SYNC = "uv sync --frozen --no-dev"
#: uv settings of a tester that make ``uv sync --frozen --no-dev`` stop at its arguments under the
#: settings of the start scripts (measured with uv 0.11.32 and 0.13.17): UV_MANAGED_PYTHON and
#: UV_NO_MANAGED_PYTHON contradict UV_PYTHON_PREFERENCE; UV_NO_SOURCES (any value) and, in uv 0.11,
#: UV_LOCKED contradict ``--frozen``.
UV_CONFLICTS = ("UV_MANAGED_PYTHON", "UV_NO_MANAGED_PYTHON", "UV_LOCKED", "UV_NO_SOURCES")
#: The variables whose value uv gets is recorded: the ones the smoke test drops from the
#: environment of its children (``scripts/beta_smoke.py``), the uv settings above, the Python
#: preference of uv and the Python version request.
WATCHED = (*beta_smoke.DROPPED_VARIABLES, *UV_CONFLICTS, "UV_PYTHON_PREFERENCE", "UV_PYTHON")

#: Stands in for uv: records its arguments and the environment it got, then creates the console
#: script like ``uv sync`` would (or fails when FAKE_UV_FAIL is 1).
FAKE_UV = """#!/bin/sh
printf '%s\\n' "$*" > "$RECORD/uv-args"
printf '%s\\n' WATCHED > "$RECORD/uv-env"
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
""".replace("WATCHED", " ".join(f'"${{{name}-unset}}"' for name in WATCHED))

#: Stands in for ``uname`` of Git for Windows, MSYS2 or Cygwin (prints the value of FAKE_UNAME).
FAKE_UNAME = """#!/bin/sh
printf '%s\\n' "$FAKE_UNAME"
"""

SHELLS = [
    pytest.param(("sh",), id="sh"),
    pytest.param(("dash",), id="dash"),
    pytest.param(("bash", "--posix"), id="bash-posix"),
]


def test_packaging_folder_holds_exactly_the_files_of_the_package() -> None:
    names = sorted(path.name for path in PACKAGING.iterdir())
    assert names == ["LIESMICH.txt", "README.md", "starten.cmd", "starten.sh"]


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
    # pushd also works from a UNC path (a folder on a network share), where cd /d fails.
    assert 'pushd "%~dp0" || goto no_folder' in lines
    assert "cd /d" not in text
    # popd frees the temporary drive letter of a UNC path, but only after pushd succeeded (a
    # failed pushd must not pop a directory of the calling window).
    pushd = lines.index('pushd "%~dp0" || goto no_folder')
    assert lines[pushd - 1] == 'set "GATEWAY_FOLDER_PUSHED="'
    assert lines[pushd + 1] == 'set "GATEWAY_FOLDER_PUSHED=1"'
    assert lines[lines.index("exit /b 0") - 1] == "popd"
    failed = lines.index(":failed")
    assert lines[failed + 1 : failed + 4] == [
        "if defined GATEWAY_FOLDER_PUSHED popd",
        "if not defined GATEWAY_NO_PAUSE pause",
        "exit /b 1",
    ]
    assert [line for line in lines if "popd" in line and not line.startswith("rem ")] == [
        "popd",
        "if defined GATEWAY_FOLDER_PUSHED popd",
    ]
    assert UV_SYNC in lines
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
    # Each label once and in this order. cmd finds a label in any case and after leading blanks, so
    # a second one with the same name could take over a goto.
    assert [line for line in lines if line.lstrip(" \t,;=").startswith(":")] == [
        ":no_folder",
        ":not_extracted",
        ":no_uv",
        ":sync_failed",
        ":failed",
    ]


def label_lines(text: str, label: str) -> list[str]:
    """The lines of a ``starten.cmd`` label up to its ``goto``."""
    lines = text.splitlines()
    start = lines.index(f":{label}") + 1
    end = next(index for index in range(start, len(lines)) if lines[index].startswith("goto "))
    return lines[start : end + 1]


def test_start_cmd_messages() -> None:
    # Only messages and the way to the end: the checks of the folder and of uv jump here before the
    # settings, so a command here could start Gateway AI without them.
    text = START_CMD.read_text(encoding="ascii")
    assert label_lines(text, "no_folder") == [
        "echo Gateway AI kann den eigenen Ordner nicht oeffnen.",
        "echo Entpacken Sie das Archiv auf ein lokales Laufwerk, zum Beispiel in den Ordner "
        "Downloads, und starten Sie dort starten.cmd.",
        "goto failed",
    ]
    assert label_lines(text, "not_extracted") == [
        "echo Gateway AI ist nicht vollstaendig entpackt.",
        "echo Entpacken Sie zuerst das ganze ZIP-Archiv: Rechtsklick auf die Datei, dann "
        '"Alle extrahieren".',
        "echo Starten Sie danach starten.cmd im entpackten Ordner.",
        "goto failed",
    ]
    assert label_lines(text, "no_uv") == [
        "echo Gateway AI braucht das Programm uv. Es ist auf diesem Rechner nicht installiert.",
        "echo.",
        "echo Installieren Sie uv in PowerShell mit:",
        'echo   powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"',
        "echo oder mit:",
        "echo   winget install --id=astral-sh.uv -e",
        "echo.",
        f"echo Anleitung: {UV_INSTALL_DOCS}",
        "echo Oeffnen Sie nach der Installation ein neues Fenster und starten Sie starten.cmd "
        "erneut.",
        "goto failed",
    ]
    assert label_lines(text, "sync_failed") == [
        "echo.",
        "echo Die Pakete liessen sich nicht installieren. Pruefen Sie die Internetverbindung und",
        "echo starten Sie erneut. Hilft das nicht, aktualisieren Sie uv mit: uv self update",
        "echo (bei einer Installation mit winget: winget upgrade --id=astral-sh.uv -e)",
        "goto failed",
    ]
    assert (
        'if not exist ".venv\\Scripts\\gateway-start.exe" echo Erster Start: uv laedt Python und '
        "die noetigen Pakete aus dem Internet. Das dauert etwa 1 bis 2 Minuten."
    ) in text.splitlines()


def lines_before_sync(path: Path) -> list[str]:
    lines = path.read_text(encoding="utf-8").splitlines()
    syncs = [index for index, line in enumerate(lines) if UV_SYNC in line]
    assert len(syncs) == 1, path.name
    return [line.strip() for line in lines[: syncs[0]]]


def cleared_before_sync(path: Path) -> set[str]:
    """The variables a start script clears before ``uv sync`` (``unset`` or ``set "NAME="``)."""
    lines = lines_before_sync(path)
    if path.suffix == ".sh":
        return {name for line in lines if line.startswith("unset ") for name in line.split()[1:]}
    return {
        match.group(1)
        for line in lines
        if (match := re.fullmatch(r'set "([A-Z_]+)="', line)) is not None
    }


def test_both_start_scripts_clear_what_the_smoke_test_drops_before_uv_sync() -> None:
    # The smoke test starts the package without these variables; a tester's start script has to
    # clear them itself, or CI would not see what they break (a foreign PYTHONHOME or PYTHONPATH).
    assert set(beta_smoke.DROPPED_VARIABLES) <= cleared_before_sync(START_SH)
    assert set(beta_smoke.DROPPED_VARIABLES) <= cleared_before_sync(START_CMD)


def test_both_start_scripts_clear_uv_settings_that_stop_uv_sync() -> None:
    # With one of them set, uv stops before it installs anything, and the start ends with the
    # message about the internet connection.
    assert set(UV_CONFLICTS) <= cleared_before_sync(START_SH)
    assert set(UV_CONFLICTS) <= cleared_before_sync(START_CMD)


def test_both_start_scripts_make_uv_use_its_own_python_before_uv_sync() -> None:
    # Never an installed system Python: CPython 3.12.0 to 3.12.3 on Windows cannot read the
    # package paths that uv writes when the folder name has an umlaut.
    assert "export UV_PYTHON_PREFERENCE=only-managed" in lines_before_sync(START_SH)
    assert 'set "UV_PYTHON_PREFERENCE=only-managed"' in lines_before_sync(START_CMD)
    # only-managed alone would reuse an older managed 3.12.0 to 3.12.3 that is installed already.
    assert "export UV_PYTHON='>=3.12.4,<3.13'" in lines_before_sync(START_SH)
    assert 'set "UV_PYTHON=>=3.12.4,<3.13"' in lines_before_sync(START_CMD)
    # On every start, not only on the first one: the lines are not indented into a block.
    sh_lines = START_SH.read_text(encoding="utf-8").splitlines()
    assert "export UV_PYTHON_PREFERENCE=only-managed" in sh_lines
    assert "export UV_PYTHON='>=3.12.4,<3.13'" in sh_lines


# From the first line that sets a watched variable up to the start of Gateway AI, starten.cmd may
# hold, besides blank and ``rem`` lines, only the watched settings (in any order, each once with its
# value) and, in this order, the one-line note on the first start, ``uv sync`` and right after it
# its error check. A block, a label, a goto or a further setting could change later starts. CI
# would not notice: its second start runs without the variables a tester may have set. Before the
# first setting come, besides blank and ``rem`` lines, exactly the commands of CMD_BEFORE_SETTINGS
# in this order: ``setlocal`` and the checks of the folder and of uv, whose gotos lead to an error
# message. Only the start line runs gateway-start, and exactly the lines of CMD_AFTER_START follow
# it, so a failed start ends at ``:failed`` with ``pause``.
CMD_SETTING = re.compile(r'\s*set "([A-Z_]+)=')
CMD_COMMENT = re.compile(r"|rem [^%!^]*")
CMD_FIRST_START_NOTE = re.compile(
    r'if not exist "\.venv\\Scripts\\gateway-start\.exe" echo [^%!^&|<>()]*'
)
CMD_AFTER_SETTINGS = (UV_SYNC, "if errorlevel 1 goto sync_failed")
CMD_BEFORE_SETTINGS = (
    "@echo off",
    "setlocal",
    'set "GATEWAY_FOLDER_PUSHED="',
    'pushd "%~dp0" || goto no_folder',
    'set "GATEWAY_FOLDER_PUSHED=1"',
    'if not exist "pyproject.toml" goto not_extracted',
    'if not exist "uv.lock" goto not_extracted',
    "where uv >nul 2>nul",
    "if errorlevel 1 goto no_uv",
)
CMD_GATEWAY_START = '".venv\\Scripts\\gateway-start.exe" %*'
CMD_AFTER_START = ("if errorlevel 1 goto failed", "popd", "exit /b 0")
CMD_WATCHED_VALUES = {
    **dict.fromkeys((*beta_smoke.DROPPED_VARIABLES, *UV_CONFLICTS), ""),
    "UV_PYTHON_PREFERENCE": "only-managed",
    "UV_PYTHON": ">=3.12.4,<3.13",
}


def test_start_cmd_applies_its_settings_on_every_start() -> None:
    # cmd ends a line only at LF: split there, and allow nothing but printable ASCII and LF.
    text = START_CMD.read_bytes().decode("ascii")
    assert re.fullmatch(r"[ -~\n]*", text) is not None
    lines = text.split("\n")
    # The note on the first start only names gateway-start; no other line may.
    assert [
        line
        for line in lines
        if "gateway-start" in line.lower() and CMD_FIRST_START_NOTE.fullmatch(line) is None
    ] == [CMD_GATEWAY_START]
    start = lines.index(CMD_GATEWAY_START)
    assert lines[start + 1 : start + 1 + len(CMD_AFTER_START)] == list(CMD_AFTER_START)
    first = min(
        index
        for index, line in enumerate(lines[:start])
        if (match := CMD_SETTING.match(line)) is not None and match.group(1) in WATCHED
    )
    assert [line for line in lines[:first] if CMD_COMMENT.fullmatch(line) is None] == list(
        CMD_BEFORE_SETTINGS
    )
    others = [
        line
        for line in lines[first:start]
        if CMD_COMMENT.fullmatch(line) is None
        and ((match := CMD_SETTING.match(line)) is None or match.group(1) not in WATCHED)
    ]
    assert len(others) == 1 + len(CMD_AFTER_SETTINGS)
    assert CMD_FIRST_START_NOTE.fullmatch(others[0]) is not None
    assert others[1:] == list(CMD_AFTER_SETTINGS)
    # Without the check right after it, a failed uv sync would go on to the start.
    assert lines[lines.index(UV_SYNC) + 1] == "if errorlevel 1 goto sync_failed"
    # Each watched variable once, with the value the start needs: a second line would override
    # the first on every start.
    settings = sorted(
        line
        for line in lines[:start]
        if (match := CMD_SETTING.match(line)) is not None and match.group(1) in WATCHED
    )
    assert settings == sorted(f'set "{name}={value}"' for name, value in CMD_WATCHED_VALUES.items())


@pytest.mark.parametrize(
    "path", [START_SH, START_CMD, PACKAGING / "LIESMICH.txt", PACKAGING / "README.md"]
)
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
        for tool in ("dirname", "cat", "mkdir", "chmod", "uname"):
            found = shutil.which(tool)
            assert found is not None, tool
            (self.tools / tool).symlink_to(found)
        if with_uv:
            self.add_tool("uv", FAKE_UV)
        self.cwd = tmp_path

    def add_tool(self, name: str, script: str) -> None:
        """Put a stand-in for ``name`` on the PATH of the script (in place of the real one)."""
        tool = self.tools / name
        tool.unlink(missing_ok=True)
        tool.write_text(script, encoding="utf-8")
        tool.chmod(0o755)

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
    foreign = {name: f"/fremd/{name.lower()}" for name in beta_smoke.DROPPED_VARIABLES}
    tester_uv = {
        "UV_PYTHON_PREFERENCE": "system",
        "UV_PYTHON": "3.12.3",
        **dict.fromkeys(UV_CONFLICTS, "1"),
    }
    # uv installs into .venv in the package folder with its own Python, whatever the
    # environment says, and the Python paths of the environment do not reach the gateway.
    expected_env = [
        *(["unset"] * (len(beta_smoke.DROPPED_VARIABLES) + len(UV_CONFLICTS))),
        "only-managed",
        ">=3.12.4,<3.13",
    ]
    result = package.run("--port", "8187", "--openai", "zwei Worte", **tester_uv, **foreign)
    assert result.returncode == 0, result.stderr
    assert package.recorded("uv-args") == ["sync --frozen --no-dev"]
    assert package.recorded("uv-env") == expected_env
    assert package.recorded("start-args") == ["--port", "8187", "--openai", "zwei Worte"]
    assert Path(package.recorded("start-cwd")[0]).resolve() == package.folder.resolve()
    assert result.stdout == (
        "Erster Start: uv lädt Python und die nötigen Pakete aus dem Internet. Das dauert etwa "
        "1 bis 2 Minuten.\n"
    )
    # The next start, with .venv in place, gets the same settings.
    (package.record / "uv-env").unlink()
    again = package.run(**tester_uv, **foreign)
    assert again.returncode == 0, again.stderr
    assert "Erster Start" not in again.stdout
    assert package.recorded("uv-args") == ["sync --frozen --no-dev"]
    assert package.recorded("uv-env") == expected_env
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
    assert result.stderr.endswith(
        "\nDie Pakete liessen sich nicht installieren. Prüfen Sie die Internetverbindung und\n"
        "starten Sie erneut. Hilft das nicht, aktualisieren Sie uv mit: uv self update\n"
        "(bei einer Installation mit Homebrew: brew upgrade uv)\n"
    )
    assert not (package.record / "start-args").exists()


@pytest.mark.parametrize("shell", SHELLS)
def test_start_sh_outside_an_unpacked_package_stops(shell: tuple[str, ...], tmp_path: Path) -> None:
    package = Package(tmp_path, shell)
    os.remove(package.folder / "uv.lock")
    result = package.run()
    assert result.returncode == 1
    assert "nicht vollständig entpackt" in result.stderr
    assert not (package.record / "uv-args").exists()


@pytest.mark.parametrize(
    "system", ["MINGW64_NT-10.0", "MINGW32_NT-10.0-19045", "MSYS_NT-10.0-22631", "CYGWIN_NT-10.0"]
)
@pytest.mark.parametrize("shell", SHELLS)
def test_start_sh_on_windows_points_to_starten_cmd(
    shell: tuple[str, ...], system: str, tmp_path: Path
) -> None:
    # Explorer hides the file extensions, and Git for Windows opens .sh files with Git Bash.
    package = Package(tmp_path, shell)
    package.add_tool("uname", FAKE_UNAME)
    result = package.run("--port", "8187", FAKE_UNAME=system)
    assert result.returncode == 1
    assert result.stderr == (
        "Unter Windows starten Sie Gateway AI mit starten.cmd (Doppelklick auf starten.cmd).\n"
        "Drücken Sie Enter, um dieses Fenster zu schliessen.\n"
    )
    assert result.stdout == ""
    assert not (package.record / "uv-args").exists()
    assert not (package.folder / ".venv").exists()
