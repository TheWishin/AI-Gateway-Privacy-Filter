"""Delivery of the built web UI (D1-01): files under ``/assets`` and an SPA fallback.

API prefixes (``/api``, ``/v1``, ``/health``) never fall back to ``index.html``.

Only files known at the start are served (INV-11): ``mount_web_ui`` lists the web folder once,
and a request finds its file by the exact name in that list. No file system path is built from a
URL. A file that appears after the start is not served: restart the gateway after a new build of
the web UI. A known file counts as unknown when it was removed, or when it or a folder above it was
replaced by a link.
"""

from __future__ import annotations

import logging
import mimetypes
import os
from collections.abc import Mapping
from contextlib import suppress
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.staticfiles import StaticFiles

logger = logging.getLogger("gateway.web_ui")

API_PREFIXES = ("api/", "v1/", "health/", "api", "v1", "health")

#: Content types of the web UI. The table of the system can differ, for example when a program
#: on Windows changed it, and a browser does not run a script that is delivered as text.
MEDIA_TYPES = {
    ".css": "text/css",
    ".html": "text/html",
    ".js": "text/javascript",
    ".json": "application/json",
    ".png": "image/png",
    ".svg": "image/svg+xml",
}


def mount_web_ui(app: FastAPI, web_dist: Path | None) -> None:
    if web_dist is None or not (web_dist / "index.html").is_file():
        return
    files = _known_files(web_dist)
    index = files.get("index.html")
    if index is None or not any(name.startswith("assets/") for name in files):
        # The page cannot work, for example because ``assets`` is a link or cannot be listed.
        logger.warning("component_unavailable", extra={"component": "web_ui"})
    if index is None:
        return
    for suffix, media_type in MEDIA_TYPES.items():
        mimetypes.add_type(media_type, suffix)
    assets = web_dist / "assets"
    if assets.is_dir():
        app.mount("/assets", _KnownAssets(assets, files), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str) -> FileResponse:
        if path.startswith(API_PREFIXES):
            raise StarletteHTTPException(status_code=404)
        known = files.get(path)
        if known is not None and _in_place(known):
            return FileResponse(known)
        if not _in_place(index):
            raise StarletteHTTPException(status_code=404)  # as without a web UI
        return FileResponse(index, media_type="text/html")


def _known_files(web_dist: Path) -> dict[str, Path]:
    """Name and resolved path of every regular file in the web folder. The name is relative to
    the folder, with ``/`` on every system. An entry that resolves to a place outside the folder
    or cannot be checked is left out, and links to folders are not followed."""
    root = web_dist.resolve()
    files: dict[str, Path] = {}
    for entry in root.rglob("*"):
        with suppress(OSError):
            if entry.is_file() and (path := entry.resolve()).is_relative_to(root):
                files[entry.relative_to(root).as_posix()] = path
    return files


def _in_place(known: Path) -> bool:
    """Whether a known file is still there and neither it nor a folder above it is a link."""
    return known.is_file() and known.resolve() == known


class _KnownAssets(StaticFiles):
    """``StaticFiles`` that looks a name up in the list of known files, not in the file system."""

    def __init__(self, directory: Path, files: Mapping[str, Path]) -> None:
        super().__init__(directory=directory)
        self._files = files

    def lookup_path(self, path: str) -> tuple[str, os.stat_result | None]:
        # ``get_path`` returns the name with the separator of the system.
        known = self._files.get("assets/" + path.replace(os.sep, "/"))
        if known is None or not _in_place(known):
            return "", None
        return str(known), known.stat()
