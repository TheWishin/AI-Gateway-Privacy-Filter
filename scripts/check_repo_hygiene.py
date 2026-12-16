#!/usr/bin/env python3
"""Repository hygiene checks that run in CI on every push and pull request.

The checks protect two project rules that are easy to violate by accident:

1. Only synthetic data may live in this repository. Any e-mail address outside
   reserved test domains is rejected.
2. Documentation uses Swiss German spelling ("ss" instead of the sharp s).
3. No symbolic link is tracked (git mode 120000): ruff does not follow a linked
   directory, so a link under a source root could hide code from the SAST gate.

The script only reports file, line number and rule name. It never echoes the
offending text, so a real address that slipped in is not copied into CI logs.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

MAX_FILE_BYTES = 1_000_000

TEXT_SUFFIXES = {
    ".md",
    ".py",
    ".toml",
    ".yaml",
    ".yml",
    ".json",
    ".jsonl",
    ".txt",
    ".cfg",
    ".ini",
    ".sql",
    ".sh",
    ".ts",
    ".tsx",
    ".js",
    ".jsx",
    ".mjs",
    ".css",
    ".html",
    ".env",
    ".example",
    ".tf",
    ".conf",
    "",
}

# Lock files and generated artefacts are not authored by us.
SKIPPED_NAMES = {"uv.lock", "package-lock.json", "pnpm-lock.yaml", "yarn.lock"}
# Benchmark fixtures and raw outputs may exceed the size limit on purpose.
SIZE_EXEMPT_PREFIXES = ("spikes/", "tests/fixtures/")

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,})")

ALLOWED_EMAIL_DOMAIN_SUFFIXES = (
    "example.test",
    "example.com",
    "example.org",
    "example.net",
    ".example",
    ".test",
    ".invalid",
    ".localhost",
    ".internal",
    ".local",
)
ALLOWED_EMAIL_ADDRESSES = {
    "noreply@anthropic.com",  # commit trailer
    "git@github.com",  # SSH remote syntax, not a mailbox
}

SHARP_S = "ß"


def tracked_files() -> list[Path]:
    result = subprocess.run(
        ["git", "ls-files", "-z"], cwd=REPO_ROOT, check=True, capture_output=True
    )
    return [REPO_ROOT / name for name in result.stdout.decode().split("\0") if name]


def tracked_symlinks() -> list[str]:
    """The tracked symbolic links (git mode 120000), as paths relative to the root."""
    result = subprocess.run(
        ["git", "ls-files", "-s", "-z"], cwd=REPO_ROOT, check=True, capture_output=True
    )
    entries = result.stdout.decode().split("\0")
    return [entry.split("\t", 1)[1] for entry in entries if entry.startswith("120000 ")]


def is_allowed_email(address: str, domain: str) -> bool:
    lowered = address.lower()
    domain = domain.lower()
    if lowered in ALLOWED_EMAIL_ADDRESSES or lowered.endswith("@users.noreply.github.com"):
        return True
    return any(
        domain == suffix.lstrip(".") or domain.endswith(suffix)
        for suffix in ALLOWED_EMAIL_DOMAIN_SUFFIXES
    )


def check_file(path: Path) -> list[str]:
    relative = path.relative_to(REPO_ROOT).as_posix()
    problems: list[str] = []

    if path.name in SKIPPED_NAMES or path.suffix.lower() not in TEXT_SUFFIXES:
        return problems

    size = path.stat().st_size
    if size > MAX_FILE_BYTES and not relative.startswith(SIZE_EXEMPT_PREFIXES):
        problems.append(f"{relative}: file larger than {MAX_FILE_BYTES} bytes")

    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        problems.append(f"{relative}: not valid UTF-8")
        return problems

    is_documentation = path.suffix.lower() == ".md"
    for line_number, line in enumerate(text.splitlines(), start=1):
        for match in EMAIL_RE.finditer(line):
            if not is_allowed_email(match.group(0), match.group(1)):
                problems.append(
                    f"{relative}:{line_number}: e-mail address outside reserved test domains"
                )
        if is_documentation and SHARP_S in line:
            problems.append(
                f"{relative}:{line_number}: sharp s found, use Swiss spelling with 'ss'"
            )
    return problems


def main() -> int:
    problems: list[str] = [
        f"{name}: tracked symbolic link; ruff does not follow a linked directory (SAST gate)"
        for name in tracked_symlinks()
    ]
    for path in tracked_files():
        if path.is_file() and not path.is_symlink():
            problems.extend(check_file(path))

    if problems:
        print(f"Repository hygiene check failed with {len(problems)} problem(s):")
        for problem in problems:
            print(f"  - {problem}")
        return 1

    print("Repository hygiene check passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
