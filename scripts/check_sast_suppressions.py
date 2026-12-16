#!/usr/bin/env python3
"""Suppressions of the Python security rules name a reason (SEC-01, SAST gate).

ruff honours ``# noqa: S...`` on a line and ``# ruff: noqa: S...`` for a whole file, with
or without an explanation. The gate requires:

* a line suppression of a security rule (``S`` followed by digits) names the rule and a
  reason after the codes: ``# noqa: S105 - recognizer id, not a secret``;
* no file-level suppression of a security rule and no file-level suppression without
  rule codes; a file-wide exception belongs in the reviewed per-file-ignores of
  pyproject.toml.

Blanket ``# noqa`` comments without rule codes are refused by ruff itself (rule PGH004,
selected in the SAST job). Only comments count, never text in strings. The files are the
ones ruff checks: Python sources (``.py``), stubs (``.pyi``) and the code cells of Jupyter
notebooks (``.ipynb``; IPython magics and shell escapes at the start of a logical line are
left out, a continuation line that begins with ``%`` or ``!`` is Python). Default scope: the
tracked files and new ones that git does not ignore; explicit paths replace it (used by
the self-test). The output names file, line (in a notebook: cell and line) and rule codes
only. Exit codes: 0 compliant, 1 violations, 2 the files cannot be listed or there are none.
"""

from __future__ import annotations

import argparse
import io
import json
import re
import subprocess
import sys
import tokenize
from collections.abc import Iterator, Sequence
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
MIN_REASON_LENGTH = 10
_CODE = r"[A-Z]+[0-9]+"
_CODES = rf"{_CODE}(?:\s*,\s*{_CODE}|\s+{_CODE})*"
FILE_LEVEL = re.compile(rf"#\s*(?:ruff|flake8)\s*:\s*noqa\b(?:\s*:\s*(?P<codes>{_CODES}))?", re.I)
LINE_LEVEL = re.compile(rf"#\s*noqa\s*:\s*(?P<codes>{_CODES})(?P<rest>.*)$", re.I)
REASON = re.compile(r"^\s*[-:]\s*(?P<reason>\S.*?)\s*$")
SECURITY_CODE = re.compile(r"S[0-9]+")
# The file types that ruff checks (its default "include").
PATTERNS = ("*.py", "*.pyi", "*.ipynb")
# IPython syntax in notebook cells that is not Python: magics, shell escapes, help. Such a
# line counts only where it begins a logical line (see _begins_logical_line).
_IPYTHON_LINE = re.compile(r"^\s*[%!?]")


class SetupError(Exception):
    """The files to check cannot be listed; exit code 2."""


def repository_python_files() -> list[Path]:
    """Tracked Python, stub and notebook files and new ones that git does not ignore."""
    command = ["git", "-C", str(REPO_ROOT), "ls-files", "-z", "--cached", "--others"]
    command += ["--exclude-standard", "--", *PATTERNS]
    try:
        result = subprocess.run(command, capture_output=True, check=False)
    except OSError as error:
        raise SetupError(f"cannot run git ({error})") from error
    if result.returncode != 0:
        raise SetupError(f"git ls-files failed with exit code {result.returncode}")
    names = sorted({name for name in result.stdout.decode().split("\0") if name})
    # A tracked file deleted in the checkout has nothing left to check.
    return [REPO_ROOT / name for name in names if (REPO_ROOT / name).is_file()]


def _comments(text: str) -> Iterator[tuple[int, str]]:
    for token in tokenize.generate_tokens(io.StringIO(text).readline):
        if token.type == tokenize.COMMENT:
            yield token.start[0], token.string


def _security_codes(codes: str | None) -> list[str]:
    return [code for code in re.split(r"[\s,]+", codes or "") if SECURITY_CODE.fullmatch(code)]


def check_text(name: str, text: str) -> list[str]:
    """Violations in one file as ``name:line: message`` (no comment text is echoed)."""
    problems: list[str] = []
    try:
        comments = list(_comments(text))
    except (tokenize.TokenError, SyntaxError) as error:
        return [f"{name}: cannot read the comments ({type(error).__name__})"]
    for line, comment in comments:
        file_level = FILE_LEVEL.search(comment)
        if file_level:
            security = _security_codes(file_level["codes"])
            if file_level["codes"] is None or security:
                rules = ", ".join(security) or "all rules"
                problems.append(
                    f"{name}:{line}: file-level suppression of {rules}; use a line "
                    "suppression with a reason or the reviewed per-file-ignores"
                )
            continue
        line_level = LINE_LEVEL.search(comment)
        if line_level is None:
            continue
        security = _security_codes(line_level["codes"])
        reason = REASON.match(line_level["rest"])
        if security and (reason is None or len(reason["reason"]) < MIN_REASON_LENGTH):
            problems.append(
                f"{name}:{line}: suppression of {', '.join(security)} without a reason; "
                f'write "# noqa: {security[0]} - <reason of at least {MIN_REASON_LENGTH} '
                'characters>"'
            )
    return problems


def _begins_logical_line(python: str) -> bool:
    """Whether a line after ``python``, the cell's Python lines so far, begins a logical line.

    IPython reads ``%``, ``!`` and ``?`` as magic, shell escape or help only there, and so
    does ruff. Inside brackets, after a backslash or inside a multi-line string, a line
    such as ``% value`` or ``!= other`` is Python, and ruff honours its noqa comment. At
    such a place, tokenize fails at the end of ``python``.
    """
    try:
        for _ in tokenize.generate_tokens(io.StringIO(python).readline):
            pass
    except (tokenize.TokenError, SyntaxError):
        return False
    return True


def notebook_cells(text: str) -> list[str]:
    """The sources of the code cells of a notebook, IPython-only lines blanked out.

    Blank lines keep the line numbers of the cell. Raises ValueError if the text is not
    a notebook.
    """
    notebook = json.loads(text)
    cells = notebook.get("cells") if isinstance(notebook, dict) else None
    if not isinstance(cells, list):
        raise ValueError("no list of cells")
    sources: list[str] = []
    for cell in cells:
        if not isinstance(cell, dict) or cell.get("cell_type") != "code":
            continue
        source = cell.get("source", "")
        text_of_cell = "".join(source) if isinstance(source, list) else source
        if not isinstance(text_of_cell, str):
            raise ValueError("a code cell without text source")
        kept: list[str] = []
        for line in text_of_cell.splitlines():
            ipython = _IPYTHON_LINE.match(line) and _begins_logical_line("".join(kept))
            kept.append("\n" if ipython else f"{line}\n")
        sources.append("".join(kept))
    return sources


def check_file(name: str, text: str) -> list[str]:
    """Violations in a Python source, stub or notebook (``name[code cell N]:line`` there)."""
    if not name.endswith(".ipynb"):
        return check_text(name, text)
    try:
        cells = notebook_cells(text)
    except ValueError as error:
        return [f"{name}: cannot read the notebook ({type(error).__name__})"]
    problems: list[str] = []
    for number, source in enumerate(cells, start=1):
        problems.extend(check_text(f"{name}[code cell {number}]", source))
    return problems


def check_files(paths: Sequence[Path]) -> list[str]:
    problems: list[str] = []
    for path in paths:
        name = path.relative_to(REPO_ROOT) if path.is_relative_to(REPO_ROOT) else path
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as error:
            problems.append(f"{name}: cannot read ({type(error).__name__})")
            continue
        problems.extend(check_file(str(name), text))
    return problems


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("paths", nargs="*", type=Path, help="files (default: the repository)")
    args = parser.parse_args(argv)
    try:
        paths = [path.resolve() for path in args.paths] or repository_python_files()
    except SetupError as error:
        print(f"Suppression check could not run: {error}")
        return 2
    if not paths:
        print("Suppression check could not run: no Python files.")
        return 2
    problems = check_files(paths)
    if problems:
        print(f"Suppression check: {len(problems)} violation(s) in {len(paths)} files:")
        for problem in problems:
            print(f"  - {problem}")
        print("Docs: docs/infrastructure/lieferketten-gate.md, section 7.")
        return 1
    print(f"Suppression check: {len(paths)} files; every security suppression names a reason.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
