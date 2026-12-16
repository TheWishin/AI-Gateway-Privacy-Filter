"""scripts/generate_sboms.py (SEC-01): the environments that the Python SBOMs describe.

uv, cyclonedx-py and npm do not run: a stand-in for the command runner records the uv
commands and writes a minimal SBOM wherever a tool would write one.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from pathlib import Path

import pytest

from tests.unit.supply_chain.support import load_script

sboms = load_script("generate_sboms")

MINIMAL_SBOM = json.dumps(
    {"bomFormat": "CycloneDX", "components": [{"type": "library", "name": "synthetic"}]}
)


def test_dev_sbom_covers_every_member_extra_and_group(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Everything uv.lock installs on Linux, so that no locked package escapes the licence
    # check by its group or extra (docs/infrastructure/lieferketten-gate.md, section 5).
    assert sboms.DEV_SYNC == ("--all-packages", "--all-extras", "--all-groups")
    syncs: list[tuple[str, list[str]]] = []
    environments: dict[str, Path] = {}
    # The interpreter whose environment each cyclonedx-py call describes, by SBOM file.
    interpreters: dict[str, Path] = {}

    def run(
        command: Sequence[str],
        *,
        cwd: Path = sboms.REPO_ROOT,
        env: Mapping[str, str] | None = None,
        stdout_path: Path | None = None,
    ) -> None:
        if command[0] == "uv":
            assert env is not None
            environment = Path(env["UV_PROJECT_ENVIRONMENT"])
            syncs.append((environment.name, list(command)))
            environments[environment.name] = environment
            return
        if stdout_path is None:
            # cyclonedx-py writes to its -o argument; the interpreter is the last argument.
            output = Path(command[list(command).index("-o") + 1])
            interpreters[output.name] = Path(command[-1])
        output = stdout_path or output
        output.write_text(MINIMAL_SBOM, encoding="utf-8")

    monkeypatch.setattr(sboms, "_run", run)
    tools = tmp_path / "tools"
    counts = sboms.generate(tools, tmp_path / "sbom")
    uv_sync = ["uv", "sync", "--locked", "--quiet"]
    # The runtime environment is the one of the container image.
    assert syncs == [
        ("runtime", [*uv_sync, "--no-dev"]),
        ("dev", [*uv_sync, "--all-packages", "--all-extras", "--all-groups"]),
    ]
    # Each SBOM describes the environment synced for it, the dev SBOM the one with DEV_SYNC.
    assert interpreters == {
        "python-runtime.cdx.json": environments["runtime"] / "bin" / "python",
        "python-dev.cdx.json": environments["dev"] / "bin" / "python",
        "python-ci-tools.cdx.json": tools / "bin" / "python",
    }
    assert counts == {
        "python-runtime.cdx.json": 1,
        "python-dev.cdx.json": 1,
        "python-ci-tools.cdx.json": 1,
        "web.cdx.json": 1,
    }
