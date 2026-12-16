#!/usr/bin/env python3
"""Suppressions of the Python security rules name a reason (SEC-01, SAST gate).

ruff honours ``# noqa: S...`` on a line, ``# ruff: noqa: S...`` and ``# flake8: noqa: S...``
for a whole file, its own syntax ``# ruff: ignore[S...]`` for a line (on a line of its own:
the next line), ``# ruff: file-ignore[S...]`` for a whole module (at module scope, at the
top or the bottom) and the range comments ``# ruff: disable[S...]`` ... ``# ruff:
enable[S...]`` (an unmatched disable lasts to the end of the file), with or without an
explanation, and also the old codes that it redirects to a security rule (``# noqa:
PGH001`` silences S307). The gate requires:

* a line suppression of a security rule (``S`` followed by digits, or a redirected code
  of one) names the rule and a reason after the codes:
  ``# noqa: S105 - recognizer id, not a secret``;
* no blanket line suppression (``# noqa`` without rule codes); ruff reports it too (rule
  PGH004, selected in the SAST job), but this check does not depend on the configuration;
* no file-level suppression and no suppression in ruff's own syntax of a protected rule,
  and none without rule codes; protected are the security rules, their redirected codes,
  PGH004 (which reports a blanket ``# noqa``), ``ALL`` and every prefix of one of them
  (``S``, ``S6``, ``PGH``). A security rule is suppressed with ``# noqa`` and a reason
  only; a file-wide exception belongs in the reviewed per-file-ignores of pyproject.toml.

The check fails closed instead of listing spellings. Every ``ruff: <keyword>`` directive
counts, in any case and spacing; for the keywords with codes in brackets that ``ruff rule
RUF106`` names (ignore, file-ignore, disable, enable) every item must be a plain code
(``[A-Z]+[0-9]+``: no rule names, which ruff accepts with preview, no empty items), and an
unknown keyword followed by a bracket or a code is refused. A code list after ``noqa:``
(line, ``ruff:`` or ``flake8:``) must be canonical, ``CODE`` or ``CODE, CODE``: ruff also
reads codes after a space (a plain delimiter for ruff, no warning), after an empty item or
joined to the last code (with a mere warning) and honours them, so such a list is refused
whatever the codes. The check is stricter than ruff here: it also refuses a word that starts
with letters followed by a digit right after the codes, such as ``py3`` or ``md5``, which
ruff does not read as a code.

Every directive in a comment counts: ruff honours ``# noqa: S307`` also after another
text, such as a misplaced ``# ruff: noqa: E501``. The check reads more than ruff honours:
range comments in any letter case and after other text, prefixes and codes that ruff does
not accept. The files are the ones ruff checks: Python sources (``.py``), stubs (``.pyi``)
and the code cells of Jupyter notebooks (``.ipynb``). In sources and stubs only comments
count, never text in strings. In a notebook cell every line counts, IPython magics, shell
escapes and strings included: IPython syntax such as ``x = %time \'\'\'`` makes Python's
tokenizer read the next lines as a string, while ruff reads them as code and honours their
noqa comments. The check may therefore report more than ruff honours in a notebook. Cells
are split into lines at LF, CR LF and CR only, as ruff does (``str.splitlines`` would also
split at a form feed or U+2028). Default scope: the tracked files and new ones that git
does not ignore; explicit paths replace it (used by the self-test). The output names file,
line (in a notebook: cell and line) and rule codes only. Exit codes: 0 compliant, 1
violations, 2 the files cannot be listed or there are none.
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
# A canonical code list: codes separated by a comma with optional spaces. ruff also reads
# codes after a space ("E501 S307", no warning), after an empty item ("T201,,S307") and
# joined to the last code ("T201S307"), the last two with a mere warning, and honours them;
# such a list is refused, whatever the codes. _MORE_CODES is stricter than ruff: it also
# refuses a word that starts with letters followed by a digit right after the codes, such
# as "py3" or "md5".
_CODES = rf"{_CODE}(?: *, *{_CODE})*"
_MORE_CODES = re.compile(r"[\s,]*[A-Za-z]+[0-9]")
FILE_LEVEL = re.compile(rf"#\s*(?:ruff|flake8)\s*:\s*noqa\b(?:\s*:\s*(?P<codes>{_CODES}))?", re.I)
LINE_LEVEL = re.compile(rf"#\s*noqa\s*:\s*(?P<codes>{_CODES})(?P<rest>.*)$", re.I)
# Where a line suppression may begin; each one is checked. One without a list of codes
# after it is a blanket suppression.
_LINE_DIRECTIVE = re.compile(r"#\s*noqa", re.I)
# Every directive in ruff's own syntax, "ruff: <keyword>", in any case and spacing and
# after other text (fail closed): the keywords that take codes in brackets are the ones
# that "ruff rule RUF106" names (a unit test asks ruff); "noqa" is read by FILE_LEVEL; any
# other keyword is refused if a bracket or a code follows it.
RUFF_DIRECTIVE = re.compile(r"#\s*ruff\s*:\s*(?P<kind>[\w-]*)", re.I)
RUFF_CODE_DIRECTIVES = ("ignore", "file-ignore", "disable", "enable")
_BRACKET = re.compile(r"\s*\[(?P<codes>[^\]]*)")
_PLAIN_CODE = re.compile(_CODE)
_ANY_CODE = re.compile(r"[A-Za-z]+[0-9]+")
REASON = re.compile(r"^\s*[-:]\s*(?P<reason>\S.*?)\s*$")
SECURITY_CODE = re.compile(r"S[0-9]+")
# Old codes that ruff redirects to a security rule and honours in a noqa comment, in the
# pinned ruff 0.17.6 (every selector that enables an S rule without starting with S; a unit
# test asks ruff). RUF101, selected in the project lint, reports any redirected code too.
SECURITY_ALIASES = {"PGH001": "S307", "RUF035": "S704"}
# The rule that reports a blanket noqa comment; switched off for a file or a range, such a
# comment there would silence every security rule.
BLANKET_NOQA_RULE = "PGH004"
_PROTECTED = (*SECURITY_ALIASES, BLANKET_NOQA_RULE)
# The file types that ruff checks (its default "include").
PATTERNS = ("*.py", "*.pyi", "*.ipynb")
# The line breaks of ruff and of Python's tokenizer.
_LINE_BREAK = re.compile(r"\r\n|\r|\n")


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
    """The security rules among ``codes``; a redirected code names its rule too."""
    return [
        f"{code} ({SECURITY_ALIASES[code]})" if code in SECURITY_ALIASES else code
        for code in re.split(r"[\s,]+", codes or "")
        if SECURITY_CODE.fullmatch(code) or code in SECURITY_ALIASES
    ]


def _protected_codes(codes: str | None) -> list[str]:
    """The tokens of ``codes`` that name or cover a protected rule (see the docstring)."""
    found: list[str] = []
    for token in re.split(r"[\s,]+", codes or ""):
        code = token.upper()
        if not code:
            continue
        if code == "ALL" or re.fullmatch(r"S[0-9]*", code):
            found.append(code)
        elif any(protected.startswith(code) for protected in _PROTECTED):
            found.append(f"{code} ({SECURITY_ALIASES[code]})" if code in SECURITY_ALIASES else code)
    return found


def _irregular(rest: str) -> bool:
    """Whether ruff reads more codes after a canonical list (empty item, space, joined)."""
    return _MORE_CODES.match(rest) is not None


def _ruff_problem(name: str, line: int, kind: str, after: str) -> str | None:
    """The violation of one "ruff: <kind>" directive, if any (fail closed)."""
    bracket = _BRACKET.match(after)
    if kind not in RUFF_CODE_DIRECTIVES:
        if bracket is None and _ANY_CODE.search(after) is None:
            return None
        return (
            f"{name}:{line}: ruff: directive with an unknown keyword and rule codes; use "
            f'"# noqa: <code> - <reason of at least {MIN_REASON_LENGTH} characters>"'
        )
    codes = bracket["codes"] if bracket else ""
    items = [item.strip() for item in codes.split(",")]
    protected = _protected_codes(codes)
    if protected or not codes.strip():
        rules = ", ".join(protected) or "all rules"
        what = f"suppression of {rules}"
    elif any(_PLAIN_CODE.fullmatch(item) is None for item in items):
        what = "suppression with an item that is not a plain rule code"
    else:
        return None
    return (
        f"{name}:{line}: ruff: {kind} {what}; use "
        f'"# noqa: <code> - <reason of at least {MIN_REASON_LENGTH} characters>"'
    )


def _directive_problems(name: str, line: int, text: str) -> list[str]:
    """Violations in ``text``, a comment or a line of a notebook cell.

    File-level, ruff's own and line suppressions are checked independently, and every
    line suppression in the text counts (ruff honours ``# noqa: S307`` after other text).
    """
    problems: list[str] = []
    for file_level in FILE_LEVEL.finditer(text):
        protected = _protected_codes(file_level["codes"])
        if _irregular(text[file_level.end() :]):
            problems.append(
                f"{name}:{line}: file-level suppression with a code list that is not "
                'canonical; write "CODE, CODE" (an empty item or joined codes are refused)'
            )
        elif file_level["codes"] is None or protected:
            rules = ", ".join(protected) or "all rules"
            problems.append(
                f"{name}:{line}: file-level suppression of {rules}; use a line "
                "suppression with a reason or the reviewed per-file-ignores"
            )
    for directive in RUFF_DIRECTIVE.finditer(text):
        kind = directive["kind"].lower()
        if kind == "noqa":
            continue
        problem = _ruff_problem(name, line, kind, text[directive.end() :])
        if problem is not None:
            problems.append(problem)
    for start in _LINE_DIRECTIVE.finditer(text):
        line_level = LINE_LEVEL.match(text, start.start())
        if line_level is None:
            problems.append(
                f"{name}:{line}: blanket suppression without rule codes; name the rule and "
                f'a reason: "# noqa: <code> - <reason of at least {MIN_REASON_LENGTH} characters>"'
            )
            continue
        if _irregular(line_level["rest"]):
            problems.append(
                f"{name}:{line}: suppression with a code list that is not canonical; write "
                f'"# noqa: <code>, <code> - <reason of at least {MIN_REASON_LENGTH} characters>"'
            )
            continue
        security = _security_codes(line_level["codes"])
        reason = REASON.match(line_level["rest"])
        if security and (reason is None or len(reason["reason"]) < MIN_REASON_LENGTH):
            rule = security[0].split()[-1].strip("()")
            problems.append(
                f"{name}:{line}: suppression of {', '.join(security)} without a reason; "
                f'write "# noqa: {rule} - <reason of at least {MIN_REASON_LENGTH} characters>"'
            )
    return problems


def check_text(name: str, text: str) -> list[str]:
    """Violations in one source or stub as ``name:line: message`` (no comment is echoed)."""
    try:
        comments = list(_comments(text))
    except (tokenize.TokenError, SyntaxError) as error:
        return [f"{name}: cannot read the comments ({type(error).__name__})"]
    problems: list[str] = []
    for line, comment in comments:
        problems.extend(_directive_problems(name, line, comment))
    return problems


def check_cell(name: str, source: str) -> list[str]:
    """Violations in one notebook cell: every line counts, not only comments."""
    problems: list[str] = []
    for line, text in enumerate(_LINE_BREAK.split(source), start=1):
        problems.extend(_directive_problems(name, line, text))
    return problems


def notebook_cells(text: str) -> list[str]:
    """The sources of the code cells of a notebook.

    Raises ValueError if the text is not a notebook.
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
        sources.append(text_of_cell)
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
        problems.extend(check_cell(f"{name}[code cell {number}]", source))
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
