"""ADR-014 R-03: the privacy core has no network, database, logging, file or environment access.

Complements the import-linter contracts with checks import-linter cannot express.
"""

from __future__ import annotations

import ast
from pathlib import Path

CORE = Path(__file__).resolve().parents[2] / "packages" / "privacy" / "src" / "gw_privacy"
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
