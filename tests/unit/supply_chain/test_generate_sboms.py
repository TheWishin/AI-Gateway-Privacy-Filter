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

    def run(
        command: Sequence[str],
        *,
        cwd: Path = sboms.REPO_ROOT,
        env: Mapping[str, str] | None = None,
        stdout_path: Path | None = None,
    ) -> None:
        if command[0] == "uv":
            assert env is not None
            syncs.append((Path(env["UV_PROJECT_ENVIRONMENT"]).name, list(command)))
            return
        # cyclonedx-py writes to its -o argument, npm sbom to standard output.
        output = stdout_path or Path(command[list(command).index("-o") + 1])
        output.write_text(MINIMAL_SBOM, encoding="utf-8")

    monkeypatch.setattr(sboms, "_run", run)
    counts = sboms.generate(tmp_path / "tools", tmp_path / "sbom")
    uv_sync = ["uv", "sync", "--locked", "--quiet"]
    # The runtime environment is the one of the container image.
    assert syncs == [
        ("runtime", [*uv_sync, "--no-dev"]),
        ("dev", [*uv_sync, "--all-packages", "--all-extras", "--all-groups"]),
    ]
    assert counts == {
        "python-runtime.cdx.json": 1,
        "python-dev.cdx.json": 1,
        "python-ci-tools.cdx.json": 1,
        "web.cdx.json": 1,
    }
