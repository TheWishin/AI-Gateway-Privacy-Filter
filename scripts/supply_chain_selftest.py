#!/usr/bin/env python3
"""Self-test of the licence and dependency-audit gates (SEC-01).

``licenses`` feeds synthetic SBOMs to check_licenses.py with the repository policy. A
planted copyleft dependency, a planted dependency without licence information and one
that declares MIT next to a GPL classifier must fail, as shipped (runtime) and as
development dependencies; a permissive dependency alone must pass.

``vulnerabilities`` feeds check_vulnerabilities.py with dependencies that have long-known
advisories (PyYAML 5.3, minimist 1.2.5). Both audits must block. Like the real audit, it
queries the live advisory databases.

``sast`` plants findings for the SAST gate: ruff with the rule selection of the SAST job
and the repository configuration must report a shell call and eval() on paths with
shipped code, scripts and tests (so a per-file ignore or an exclusion that hides the
security rules there fails), and a blanket noqa (PGH004); the suppression check must
refuse a suppression without a reason (in a module, with a code that ruff redirects to a
security rule, in a stub and in two notebook cells, one behind IPython syntax that Python's
tokenizer reads as a string), a file-level one, a blanket noqa, a range of security rules
in ruff's own syntax (disable ... enable), an ignore and a file-ignore comment in that
syntax and code lists with an empty item or joined codes; the web
rules (check.mjs) must report each of their rules in a planted component. Clean controls
must pass.
Needs ruff and node (22.18 or newer) and the installed web dependencies.

The fixtures exist only in a temporary directory or on standard input. Exit codes: 0 every
gate behaved as expected, 1 a gate did not block a planted finding or blocked the clean
control.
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

WEB_SAST = REPO_ROOT / "apps" / "web" / "sast" / "check.mjs"

# The ruff rule selection of the SAST job in .github/workflows/ci.yml; a unit test keeps
# both in step.
RUFF_SELECT = "S,PGH004"
# One path per area with shipped code, scripts and tests. The probes read the repository
# configuration, so an ignore or exclusion that hides the security rules there fails.
RUFF_PROBE_PATHS = (
    "apps/gateway/src/gateway/_sast_probe.py",
    "packages/privacy/src/gw_privacy/_sast_probe.py",
    "packages/inference/src/gw_inference/_sast_probe.py",
    "tools/fake_provider/src/fake_provider/_sast_probe.py",
    "scripts/_sast_probe.py",
    "tests/_sast_probe.py",
)
PLANTED_PYTHON = """\
import subprocess


def run(command: str) -> int:
    return subprocess.call(command, shell=True)


def calculate(expression: str) -> object:
    return eval(expression)
"""
PLANTED_PYTHON_RULES = ("S602", "S307")
CLEAN_PYTHON = "def add(left: int, right: int) -> int:\n    return left + right\n"
# A notebook whose code cells suppress S307 without a reason; ruff would honour both. In the
# second cell, IPython syntax after "=" opens a string for Python's tokenizer, not for ruff.
NOTEBOOK = {
    "cells": [
        {"cell_type": "markdown", "metadata": {}, "source": ["# Planted notebook\n"]},
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": ["%load_ext autoreload\n", "value = eval(expression)  # noqa: S307\n"],
        },
        {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": [
                'start = %time """\n',
                "value = eval(expression)  # noqa: S307\n",
                'end = %time """\n',
            ],
        },
    ],
    "metadata": {},
    "nbformat": 4,
    "nbformat_minor": 5,
}
PLANTED_WEB = """\
export function Planted({ html }: { html: string }) {
  localStorage.setItem("draft", html);
  setTimeout("refresh()", 10);
  return <a href="javascript:void(0)" dangerouslySetInnerHTML={{ __html: html }} />;
}
"""
PLANTED_WEB_RULES = ("browser-storage", "code-execution", "javascript-url", "html-injection")
CLEAN_WEB = "export function Clean({ text }: { text: string }) {\n  return <p>{text}</p>;\n}\n"

COPYLEFT = "planted-copyleft-fixture"
UNLICENSED = "planted-unlicensed-fixture"
CONFLICT = "planted-conflict-fixture"
PERMISSIVE = "planted-permissive-fixture"
# A classifier without version, which neither cyclonedx-py nor the policy maps to an SPDX id.
GPL_CLASSIFIER = "License :: OSI Approved :: GNU General Public License (GPL)"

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
    # The checks print violations, advisories and findings as "  - ..." lines.
    list_prefix: str = "  - "

    def listed(self) -> list[str]:
        """Lines that name violations, blocking advisories or findings."""
        return [line for line in self.output.splitlines() if line.startswith(self.list_prefix)]


def run_command(command: Sequence[str], stdin: str | None = None) -> Run:
    try:
        result = subprocess.run(
            command, input=stdin, cwd=REPO_ROOT, capture_output=True, text=True, check=False
        )
    except OSError as error:
        return Run(127, f"cannot run {command[0]}: {error}")
    return Run(result.returncode, result.stdout + result.stderr)


def run_script(script: str, *args: str) -> Run:
    return run_command([sys.executable, str(SCRIPTS / script), *args])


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
        reported = f", reported: {', '.join(name.strip() for name in listed)}" if listed else ""
        print(f"  ok: {label}: exit {run.exit_code}{reported}")
        return True
    print(
        f"  FAILED: {label}: exit {run.exit_code} (expected {exit_code}), "
        f"not reported: {missing or 'none'}, wrongly reported: {unexpected or 'none'}"
    )
    print(textwrap.indent(run.output.rstrip(), "    | "))
    return False


def component(
    ecosystem: str, name: str, version: str, licence: str | None, classifier: str | None = None
) -> dict[str, Any]:
    entry: dict[str, Any] = {
        "type": "library",
        "name": name,
        "version": version,
        "purl": f"pkg:{ecosystem}/{name}@{version}",
    }
    licenses = [{"license": {"id": licence}}] if licence is not None else []
    if classifier is not None:
        licenses.append({"license": {"name": classifier}})
    if licenses:
        entry["licenses"] = licenses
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
        component("pypi", CONFLICT, "1.5.0", "MIT", classifier=GPL_CLASSIFIER),
        permissive,
    ]
    with tempfile.TemporaryDirectory(prefix="licence-selftest-") as workdir:
        planted = Path(workdir) / "planted.cdx.json"
        planted.write_text(sbom(planted_components), encoding="utf-8")
        clean = Path(workdir) / "clean.cdx.json"
        clean.write_text(sbom([permissive]), encoding="utf-8")
        base = ("check_licenses.py", "--policy", str(policy))
        ok = expect(
            "copyleft, unlicensed and conflicting runtime dependencies",
            run_script(*base, "--runtime-sbom", str(planted)),
            1,
            listed=(COPYLEFT, UNLICENSED, CONFLICT),
            not_listed=(PERMISSIVE,),
        )
        ok &= expect(
            "copyleft, unlicensed and conflicting development dependencies",
            run_script(*base, "--dev-sbom", str(planted)),
            1,
            listed=(COPYLEFT, UNLICENSED, CONFLICT),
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


def ruff_probe(ruff: str, path: str, source: str) -> Run:
    """ruff with the SAST job's selection on ``source``, checked as if it were ``path``.

    --force-exclude applies the exclusions of the configuration to the probe path, as the
    job's "ruff check ." does for every file it finds.
    """
    command = [ruff, "check", "--select", RUFF_SELECT, "--force-exclude"]
    command += ["--output-format", "concise", "--stdin-filename", path, "-"]
    run = run_command(command, stdin=source)
    return Run(run.exit_code, run.output, list_prefix=f"{path}:")


def _codes(*codes: str) -> tuple[str, ...]:
    """Rule codes as they appear in a concise ruff line ("path:5:12: S602 ...")."""
    return tuple(f" {code} " for code in codes)


def selftest_sast(ruff: str, node: str) -> bool:
    print("SAST self-test (planted findings, repository configuration):")
    ok = True
    for path in RUFF_PROBE_PATHS:
        ok &= expect(
            f"Python: shell call and eval() in {path}",
            ruff_probe(ruff, path, PLANTED_PYTHON),
            1,
            listed=_codes(*PLANTED_PYTHON_RULES),
        )
    blanket = PLANTED_PYTHON.replace("shell=True)", "shell=True)  # noqa")
    ok &= expect(
        "Python: blanket noqa",
        ruff_probe(ruff, RUFF_PROBE_PATHS[0], blanket),
        1,
        listed=_codes("PGH004"),
    )
    ok &= expect(
        "Python: clean module (control)", ruff_probe(ruff, RUFF_PROBE_PATHS[0], CLEAN_PYTHON), 0
    )
    with tempfile.TemporaryDirectory(prefix="sast-selftest-") as workdir:
        base = Path(workdir)
        reasonless = base / "reasonless.py"
        reasonless.write_text("TOKEN_NAME = 'api'  # noqa: S105\n", encoding="utf-8")
        # ruff redirects PGH001 to S307 and honours it in a noqa comment.
        redirected = base / "redirected.py"
        redirected.write_text("VALUE = eval(expression)  # noqa: PGH001\n", encoding="utf-8")
        file_level = base / "file_level.py"
        file_level.write_text("# ruff: noqa: S602\nVALUE = 1\n", encoding="utf-8")
        # ruff also checks stubs and notebooks and honours their noqa comments.
        stub = base / "reasonless_stub.pyi"
        stub.write_text("def calculate(expression: str) -> object: ...  # noqa: S307\n", "utf-8")
        notebook = base / "reasonless_notebook.ipynb"
        notebook.write_text(json.dumps(NOTEBOOK), encoding="utf-8")
        # ruff honours a range in its own syntax around a whole module (third review of
        # 8299e34), and an ignore comment in that syntax; the comments are built here.
        ruff_comment = "# ruff" + ": {}[S602, S307]\n"
        ranged = base / "ranged.py"
        ranged.write_text(
            ruff_comment.format("disable") + PLANTED_PYTHON + ruff_comment.format("enable"),
            encoding="utf-8",
        )
        ignored = base / "ignored.py"
        ignored.write_text(
            "VALUE = eval(expression)  " + ruff_comment.format("ignore"), encoding="utf-8"
        )
        # ruff honours a whole-module ignore in its own syntax and code lists with an empty
        # item or joined codes (fourth review of 67f5a4e).
        file_ignored = base / "file_ignored.py"
        file_ignored.write_text(
            ruff_comment.format("file-ignore") + PLANTED_PYTHON, encoding="utf-8"
        )
        irregular = base / "irregular.py"
        irregular.write_text(
            "VALUE = eval(expression)  # noqa: T201,,S307\n# ruff" + ": noqa: E501S602\n",
            encoding="utf-8",
        )
        blanket_noqa = base / "blanket_noqa.py"
        blanket_noqa.write_text(blanket, encoding="utf-8")
        explained = base / "explained.py"
        explained.write_text(
            "TOKEN_NAME = 'api'  # noqa: S105 - field name, not a secret\n", encoding="utf-8"
        )
        ok &= expect(
            "Python: suppression without a reason (module, redirected code, stub, notebook "
            "cells), file-level, blanket, range, ignore and file-ignore suppressions, code "
            "lists that are not canonical",
            run_script(
                "check_sast_suppressions.py",
                str(reasonless),
                str(redirected),
                str(file_level),
                str(stub),
                str(notebook),
                str(ranged),
                str(ignored),
                str(file_ignored),
                str(irregular),
                str(blanket_noqa),
            ),
            1,
            listed=(
                "reasonless.py:1",
                "redirected.py:1",
                "file_level.py:1",
                "reasonless_stub.pyi:1",
                "reasonless_notebook.ipynb[code cell 1]:2",
                "reasonless_notebook.ipynb[code cell 2]:2",
                "ranged.py:1",
                "ranged.py:11",
                "ignored.py:1",
                "file_ignored.py:1",
                "irregular.py:1",
                "irregular.py:2",
                "blanket_noqa.py:5",
            ),
        )
        ok &= expect(
            "Python: suppression with a reason (control)",
            run_script("check_sast_suppressions.py", str(explained)),
            0,
        )
        planted = base / "planted" / "src"
        planted.mkdir(parents=True)
        (planted / "Planted.tsx").write_text(PLANTED_WEB, encoding="utf-8")
        ok &= expect(
            "web: planted component",
            run_command([node, str(WEB_SAST), "--source", str(planted)]),
            1,
            listed=PLANTED_WEB_RULES,
        )
        clean = base / "clean" / "src"
        clean.mkdir(parents=True)
        (clean / "Clean.tsx").write_text(CLEAN_WEB, encoding="utf-8")
        ok &= expect(
            "web: clean component (control)",
            run_command([node, str(WEB_SAST), "--source", str(clean)]),
            0,
        )
    return ok


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="gate", required=True)
    sub.add_parser("licenses", help="planted licence violations must fail")
    vulnerabilities = sub.add_parser("vulnerabilities", help="known advisories must block")
    vulnerabilities.add_argument("--pip-audit", required=True, help="pip-audit executable")
    sast = sub.add_parser("sast", help="planted Python and web findings must be reported")
    sast.add_argument("--ruff", default="ruff", help="ruff executable (default: from PATH)")
    sast.add_argument("--node", default="node", help="node executable (default: from PATH)")
    args = parser.parse_args(argv)
    if args.gate == "licenses":
        ok = selftest_licenses()
    elif args.gate == "vulnerabilities":
        ok = selftest_vulnerabilities(args.pip_audit)
    else:
        ok = selftest_sast(args.ruff, args.node)
    print("Self-test passed." if ok else "Self-test FAILED.")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
