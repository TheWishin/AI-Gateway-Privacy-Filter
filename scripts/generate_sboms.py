#!/usr/bin/env python3
"""Generate the CycloneDX SBOMs of the supply-chain gate (SEC-01).

Writes four SBOMs (CycloneDX JSON) into the output directory:

* ``python-runtime.cdx.json``: the locked runtime dependencies (``uv sync --no-dev``, the
  command of the container image);
* ``python-dev.cdx.json``: everything else that uv.lock installs on Linux: every workspace
  member with all its extras and every dependency group (``dev``, ``supply-chain`` and any
  group added later), so that no locked package escapes the licence check by its group;
* ``python-ci-tools.cdx.json``: the ``supply-chain`` group (pip-audit, cyclonedx-bom) as
  installed for the CI jobs;
* ``web.cdx.json``: apps/web from package-lock.json; npm marks development packages with
  the property ``cdx:npm:package:development``.

The Python SBOMs describe environments that uv installs from uv.lock into a temporary
directory. Packages needed on other platforms only (for example colorama on Windows) are
missing there: the dependency audit still covers them, because it audits the whole lock,
but the licence check does not see them (docs/infrastructure/lieferketten-gate.md, 10).
Exit codes: 0 all SBOMs written, 2 a tool failed or wrote an empty SBOM.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from collections.abc import Mapping, Sequence
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
WEB = REPO_ROOT / "apps" / "web"
CYCLONEDX_PY = ("environment", "--output-reproducible", "--of", "JSON")
# The development environment: every member, extra and dependency group of uv.lock.
DEV_SYNC = ("--all-packages", "--all-extras", "--all-groups")
NPM_SBOM = (
    "npm",
    "sbom",
    "--package-lock-only",
    "--sbom-format",
    "cyclonedx",
    "--sbom-type",
    "application",
)


class ToolError(Exception):
    """A tool failed or wrote an unusable SBOM; exit code 2."""


def _run(
    command: Sequence[str],
    *,
    cwd: Path = REPO_ROOT,
    env: Mapping[str, str] | None = None,
    stdout_path: Path | None = None,
) -> None:
    try:
        if stdout_path is None:
            result = subprocess.run(command, cwd=cwd, env=env, check=False)
        else:
            with stdout_path.open("w", encoding="utf-8") as handle:
                result = subprocess.run(command, cwd=cwd, env=env, stdout=handle, check=False)
    except OSError as error:
        raise ToolError(f"cannot run {command[0]}: {error}") from error
    if result.returncode != 0:
        raise ToolError(f"{' '.join(command[:2])} failed with exit code {result.returncode}")


def sync_environment(environment: Path, *options: str) -> Path:
    """Install the locked dependencies into ``environment`` and return its interpreter."""
    env = {**os.environ, "UV_PROJECT_ENVIRONMENT": str(environment)}
    _run(["uv", "sync", "--locked", "--quiet", *options], env=env)
    return environment / "bin" / "python"


def python_sbom(tools: Path, python: Path, output: Path, *, with_project: bool) -> None:
    command = [str(tools / "bin" / "cyclonedx-py"), *CYCLONEDX_PY, "-o", str(output)]
    if with_project:
        command += ["--pyproject", str(REPO_ROOT / "pyproject.toml")]
    _run([*command, str(python)])


def component_count(path: Path) -> int:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ToolError(f"{path.name}: {error}") from error
    components = data.get("components") if isinstance(data, dict) else None
    if data.get("bomFormat") != "CycloneDX" or not isinstance(components, list) or not components:
        raise ToolError(f"{path.name}: not a CycloneDX SBOM with components")
    return len(components)


def generate(tools: Path, output: Path) -> dict[str, int]:
    output.mkdir(parents=True, exist_ok=True)
    targets = {
        "python-runtime": output / "python-runtime.cdx.json",
        "python-dev": output / "python-dev.cdx.json",
        "python-ci-tools": output / "python-ci-tools.cdx.json",
        "web": output / "web.cdx.json",
    }
    with tempfile.TemporaryDirectory(prefix="sbom-env-") as workdir:
        runtime = sync_environment(Path(workdir) / "runtime", "--no-dev")
        python_sbom(tools, runtime, targets["python-runtime"], with_project=True)
        dev = sync_environment(Path(workdir) / "dev", *DEV_SYNC)
        python_sbom(tools, dev, targets["python-dev"], with_project=True)
    python_sbom(tools, tools / "bin" / "python", targets["python-ci-tools"], with_project=False)
    _run(NPM_SBOM, cwd=WEB, stdout_path=targets["web"])
    return {path.name: component_count(path) for path in targets.values()}


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "--tools",
        type=Path,
        required=True,
        help="environment of the supply-chain group (uv sync --locked --only-group supply-chain)",
    )
    parser.add_argument("--output", type=Path, required=True, help="directory for the SBOMs")
    args = parser.parse_args(argv)
    try:
        counts = generate(args.tools.resolve(), args.output.resolve())
    except ToolError as error:
        print(f"SBOM generation failed: {error}")
        return 2
    for name, count in counts.items():
        print(f"{name}: {count} components")
    return 0


if __name__ == "__main__":
    sys.exit(main())
