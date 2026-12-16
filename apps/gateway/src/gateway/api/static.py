"""Delivery of the built web UI (D1-01): files under ``/assets`` and an SPA fallback.

API prefixes (``/api``, ``/v1``, ``/health``) never fall back to ``index.html``.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.staticfiles import StaticFiles

API_PREFIXES = ("api/", "v1/", "health/", "api", "v1", "health")


def mount_web_ui(app: FastAPI, web_dist: Path | None) -> None:
    if web_dist is None:
        return
    index = web_dist / "index.html"
    if not index.is_file():
        return
    assets = web_dist / "assets"
    if assets.is_dir():
        app.mount("/assets", StaticFiles(directory=assets), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str) -> FileResponse:
        if path.startswith(API_PREFIXES):
            raise StarletteHTTPException(status_code=404)
        candidate = (web_dist / path).resolve()
        if path and candidate.is_file() and candidate.is_relative_to(web_dist.resolve()):
            return FileResponse(candidate)
        return FileResponse(index, media_type="text/html")
