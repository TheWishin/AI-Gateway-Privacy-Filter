#!/usr/bin/env python3
"""Self-test of the licence and dependency-audit gates (SEC-01).

``licenses`` feeds synthetic SBOMs to check_licenses.py with the repository policy. A
planted copyleft dependency and a planted dependency without licence information must
fail, as shipped (runtime) and as development dependencies; a permissive dependency alone
must pass.

``vulnerabilities`` feeds check_vulnerabilities.py with dependencies that have long-known
advisories (PyYAML 5.3, minimist 1.2.5). Both audits must block. Like the real audit, it
queries the live advisory databases.

The fixtures exist only in a temporary directory. Exit codes: 0 every gate behaved as
expected, 1 a gate did not block a planted finding or blocked the clean control.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
import textwrap
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = REPO_ROOT / "scripts"
POLICY = REPO_ROOT / ".github" / "supply-chain" / "license-policy.toml"

COPYLEFT = "planted-copyleft-fixture"
UNLICENSED = "planted-unlicensed-fixture"
PERMISSIVE = "planted-permissive-fixture"

# A minimal npm project whose lockfile pins a version with a critical advisory.
NPM_PACKAGE = {
    "name": "sca-selftest",
    "version": "0.0.0",
    "private": True,
    "dependencies": {"minimist": "1.2.5"},
}
NPM_LOCK = {
    "name": "sca-selftest",
    "version": "0.0.0",
    "lockfileVersion": 3,
    "requires": True,
    "packages": {
        "": {"name": "sca-selftest", "version": "0.0.0", "dependencies": {"minimist": "1.2.5"}},
        "node_modules/minimist": {"version": "1.2.5", "license": "MIT"},
    },
}


@dataclass(frozen=True)
class Run:
    exit_code: int
    output: str

    def listed(self) -> list[str]:
        """Lines that the checks print for violations and blocking advisories."""
        return [line for line in self.output.splitlines() if line.startswith("  - ")]


def run_script(script: str, *args: str) -> Run:
    result = subprocess.run(
        [sys.executable, str(SCRIPTS / script), *args],
        capture_output=True,
        text=True,
        check=False,
    )
    return Run(result.returncode, result.stdout + result.stderr)


def expect(
    label: str,
    run: Run,
    exit_code: int,
    listed: Sequence[str] = (),
    not_listed: Sequence[str] = (),
) -> bool:
    lines = run.listed()
    missing = [name for name in listed if not any(name in line for line in lines)]
    unexpected = [name for name in not_listed if any(name in line for line in lines)]
    if run.exit_code == exit_code and not missing and not unexpected:
        reported = f", reported: {', '.join(listed)}" if listed else ""
        print(f"  ok: {label}: exit {run.exit_code}{reported}")
        return True
    print(
        f"  FAILED: {label}: exit {run.exit_code} (expected {exit_code}), "
        f"not reported: {missing or 'none'}, wrongly reported: {unexpected or 'none'}"
    )
    print(textwrap.indent(run.output.rstrip(), "    | "))
    return False


def component(ecosystem: str, name: str, version: str, licence: str | None) -> dict[str, Any]:
    entry: dict[str, Any] = {
        "type": "library",
        "name": name,
        "version": version,
        "purl": f"pkg:{ecosystem}/{name}@{version}",
    }
    if licence is not None:
        entry["licenses"] = [{"license": {"id": licence}}]
    return entry


def sbom(components: Sequence[dict[str, Any]]) -> str:
    document = {
        "bomFormat": "CycloneDX",
        "specVersion": "1.6",
        "version": 1,
        "components": list(components),
    }
    return json.dumps(document, indent=2)


def selftest_licenses(policy: Path = POLICY) -> bool:
    print("Licence gate self-test (synthetic SBOMs, repository policy):")
    permissive = component("pypi", PERMISSIVE, "3.0.0", "MIT")
    planted_components = [
        component("pypi", COPYLEFT, "1.0.0", "GPL-3.0-only"),
        component("npm", UNLICENSED, "2.0.0", None),
        permissive,
    ]
    with tempfile.TemporaryDirectory(prefix="licence-selftest-") as workdir:
        planted = Path(workdir) / "planted.cdx.json"
        planted.write_text(sbom(planted_components), encoding="utf-8")
        clean = Path(workdir) / "clean.cdx.json"
        clean.write_text(sbom([permissive]), encoding="utf-8")
        base = ("check_licenses.py", "--policy", str(policy))
        ok = expect(
            "copyleft and unlicensed runtime dependencies",
            run_script(*base, "--runtime-sbom", str(planted)),
            1,
            listed=(COPYLEFT, UNLICENSED),
            not_listed=(PERMISSIVE,),
        )
        ok &= expect(
            "copyleft and unlicensed development dependencies",
            run_script(*base, "--dev-sbom", str(planted)),
            1,
            listed=(COPYLEFT, UNLICENSED),
            not_listed=(PERMISSIVE,),
        )
        ok &= expect(
            "permissive dependency alone (control)",
            run_script(*base, "--runtime-sbom", str(clean)),
            0,
        )
    return ok


def selftest_vulnerabilities(pip_audit: str) -> bool:
    print("Dependency audit self-test (known advisories, live advisory databases):")
    with tempfile.TemporaryDirectory(prefix="sca-selftest-") as workdir:
        base = Path(workdir)
        ignores = base / "ignores.toml"
        ignores.write_text("ignore = []\n", encoding="utf-8")
        requirements = base / "requirements.txt"
        requirements.write_text("pyyaml==5.3\n", encoding="utf-8")
        ok = expect(
            "Python: PyYAML 5.3",
            run_script(
                "check_vulnerabilities.py",
                "python",
                "--requirements",
                str(requirements),
                "--pip-audit",
                pip_audit,
                "--ignores",
                str(ignores),
            ),
            1,
            listed=("pypi pyyaml 5.3",),
        )
        project = base / "npm-project"
        project.mkdir()
        (project / "package.json").write_text(json.dumps(NPM_PACKAGE), encoding="utf-8")
        (project / "package-lock.json").write_text(json.dumps(NPM_LOCK), encoding="utf-8")
        ok &= expect(
            "npm: minimist 1.2.5",
            run_script(
                "check_vulnerabilities.py",
                "npm",
                "--project",
                str(project),
                "--ignores",
                str(ignores),
            ),
            1,
            listed=("npm minimist",),
        )
    return ok


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="gate", required=True)
    sub.add_parser("licenses", help="planted copyleft and unlicensed dependencies must fail")
    vulnerabilities = sub.add_parser("vulnerabilities", help="known advisories must block")
    vulnerabilities.add_argument("--pip-audit", required=True, help="pip-audit executable")
    args = parser.parse_args(argv)
    if args.gate == "licenses":
        ok = selftest_licenses()
    else:
        ok = selftest_vulnerabilities(args.pip_audit)
    print("Self-test passed." if ok else "Self-test FAILED.")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
