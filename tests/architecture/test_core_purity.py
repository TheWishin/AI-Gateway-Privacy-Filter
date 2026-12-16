"""ADR-014 R-03: the privacy core has no network, database, logging, file or environment access.

Complements the import-linter contracts with checks import-linter cannot express. INV-13 and
threat model LP-20: neither the privacy core nor the inference adapter memoizes (ruff TID251
checks the same; this test does not depend on the linter configuration).
"""

from __future__ import annotations

import ast
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CORE = REPO / "packages" / "privacy" / "src" / "gw_privacy"
INFERENCE = REPO / "packages" / "inference" / "src" / "gw_inference"
#: Process-wide caches would keep request text across requests (INV-13, LP-20).
MEMOIZERS = {"lru_cache", "cache"}
FORBIDDEN_MODULES = {
    "os",
    "sys",
    "io",
    "pathlib",
    "shutil",
    "tempfile",
    "socket",
    "ssl",
    "http",
    "urllib",
    "httpx",
    "requests",
    "aiohttp",
    "sqlite3",
    "sqlalchemy",
    "logging",
    "subprocess",
    "asyncio",
    "threading",
    "multiprocessing",
    "pickle",
    "shelve",
    "fastapi",
    "starlette",
    "pydantic",
    "gateway",
    "gw_inference",
    "random",
    "secrets",
    "time",
    "datetime",
}
FORBIDDEN_CALLS = {"open", "print", "eval", "exec", "compile", "input", "__import__"}


def _modules() -> list[Path]:
    files = sorted(CORE.rglob("*.py"))
    assert files, "privacy core not found"
    return files


def test_core_imports_only_pure_modules() -> None:
    offenders: list[str] = []
    for path in _modules():
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            names: list[str] = []
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                names = [node.module]
            for name in names:
                if name.split(".")[0] in FORBIDDEN_MODULES:
                    offenders.append(f"{path.relative_to(CORE)}: import {name}")
    assert offenders == []


def test_core_has_no_io_calls() -> None:
    offenders: list[str] = []
    for path in _modules():
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id in FORBIDDEN_CALLS
            ):
                offenders.append(f"{path.relative_to(CORE)}:{node.lineno} {node.func.id}()")
    assert offenders == []


def test_core_and_inference_do_not_memoize() -> None:
    files = sorted(INFERENCE.rglob("*.py"))
    assert files, "inference adapter not found"
    offenders: list[str] = []
    for path in [*_modules(), *files]:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module == "functools":
                names = [alias.name for alias in node.names if alias.name in MEMOIZERS]
            elif (
                isinstance(node, ast.Attribute)
                and isinstance(node.value, ast.Name)
                and node.value.id == "functools"
                and node.attr in MEMOIZERS
            ):
                names = [node.attr]
            else:
                continue
            offenders.extend(f"{path.relative_to(REPO)}:{node.lineno} {name}" for name in names)
    assert offenders == []
