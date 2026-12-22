"""Delivery of the web UI (D1-01): only files known at the start are served, and no path from a URL
reaches the file system (INV-11). Synthetic files only."""

from __future__ import annotations

import builtins
import errno
import io
import logging
import mimetypes
import ntpath
import os
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path, PureWindowsPath
from types import ModuleType
from typing import Any, Self, cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from gateway.api.static import _known_files
from gateway.application.services import Services
from gateway.bootstrap import create_app
from gateway.platform.middleware import CONTENT_SECURITY_POLICY

from tests.conftest import TEST_ORIGIN

INDEX = b"<!doctype html><title>Gateway AI</title>"
SCRIPT = "assets/index-a1b2c3.js"
FILES = {
    "index.html": INDEX,
    "favicon.svg": b"<svg xmlns='http://www.w3.org/2000/svg'/>",
    "manifest.json": b"{}\n",
    "icons/app.png": b"\x89PNG\r\n\x1a\n",
    "icons/app.svg": b"<svg xmlns='http://www.w3.org/2000/svg' id='app'/>",
    "no-extension": b"a name without a dot\n",
    ".hidden": b"a name that starts with a dot\n",
    SCRIPT: b"export const ready = true;\n",
    "assets/parts/page-d4e5f6.css": b"body { margin: 0 }\n",
}
#: Name of a file next to the web folder. It is part of every unusual path below, so a file
#: system path made from the URL would contain it.
UNKNOWN = "not-a-known-file"
UNUSUAL_PATHS = {
    "unknown-name": UNKNOWN,
    "leading-slashes": f"//{UNKNOWN}/x",
    "leading-backslashes": f"%5C%5C{UNKNOWN}%5Cx",
    "encoded-dots": f"%2e%2e/{UNKNOWN}",
    "encoded-dots-twice": f"%2e%2e/%2e%2e/{UNKNOWN}",
    "dots-and-backslashes": f"..%5C..%5C{UNKNOWN}",
    "absolute-path": f"{{folder}}/{UNKNOWN}",
    "drive-letter": f"D:{UNKNOWN}",
    "nul-byte": f"{UNKNOWN}%00",
    "long-segment": UNKNOWN.ljust(256, "a"),
    "long-path": UNKNOWN + "/a" * 2100,
}


class WindowsRules:
    """The module ``os`` with the path rules of Windows."""

    path = ntpath
    sep = ntpath.sep

    def __getattr__(self, name: str) -> Any:
        return getattr(os, name)


class WindowsFolder(PureWindowsPath):
    """The web folder of ``FILES`` on Windows."""

    def resolve(self) -> Self:
        return self

    def rglob(self, _pattern: str) -> list[Self]:
        return [self / name for name in FILES]

    def is_file(self) -> bool:
        return True


@pytest.fixture(params=["system", "windows"])
def path_rules(request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch) -> None:
    """The mount under ``/assets`` splits and joins names by the rules of the system."""
    if request.param == "windows":
        for module in ("starlette.staticfiles", "gateway.api.static"):
            monkeypatch.setattr(f"{module}.os", WindowsRules(), raising=False)


@pytest.fixture
def web_dist(tmp_path: Path) -> Path:
    """A built web UI and, next to its folder, a file that does not belong to it."""
    folder = tmp_path / "web"
    for name, content in FILES.items():
        path = folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    (tmp_path / UNKNOWN).write_bytes(b"outside the web folder")
    return folder


def _app(services: Services, web_dist: Path) -> FastAPI:
    return create_app(replace(services.settings, web_dist=web_dist), services=services)


@pytest.fixture
def client(bare_services: Services, web_dist: Path) -> Iterator[TestClient]:
    with TestClient(_app(bare_services, web_dist)) as test_client:
        yield test_client


@contextmanager
def recorded_calls() -> Iterator[list[str]]:
    """The calls that name something in the file system, with their arguments."""
    calls: list[str] = []

    def record(patch: pytest.MonkeyPatch, module: ModuleType, name: str) -> None:
        function = getattr(module, name)

        def recording(*args: Any, **kwargs: Any) -> Any:
            calls.append(f"{name} {args} {kwargs}")
            return function(*args, **kwargs)

        patch.setattr(module, name, recording)

    with pytest.MonkeyPatch.context() as patch:
        for name in ("stat", "lstat", "readlink", "open", "access", "listdir", "scandir"):
            record(patch, os, name)
        record(patch, builtins, "open")
        record(patch, io, "open")  # the one that pathlib calls
        record(patch, ntpath, "realpath")  # asks the file system on Windows
        yield calls


def test_the_recorder_sees_the_usual_ways_to_reach_a_file(tmp_path: Path) -> None:
    path = tmp_path / UNKNOWN
    path.write_bytes(b"")
    for access in (
        lambda: open(path, "rb").close(),
        lambda: os.close(os.open(path, os.O_RDONLY)),
        lambda: path.open("rb").close(),
        path.read_bytes,
        path.is_file,
        path.resolve,
        lambda: os.path.exists(path),
    ):
        with recorded_calls() as calls:
            access()
        assert any(UNKNOWN in call for call in calls), access


@pytest.mark.usefixtures("path_rules")
@pytest.mark.parametrize("below", ["/", "/assets/"])
@pytest.mark.parametrize("path", UNUSUAL_PATHS.values(), ids=UNUSUAL_PATHS)
def test_no_path_from_the_url_reaches_the_file_system(
    client: TestClient, tmp_path: Path, below: str, path: str
) -> None:
    raw_path = below + path.format(folder=tmp_path.as_posix())
    with recorded_calls() as calls:
        response = client.get(TEST_ORIGIN + raw_path)
    assert response.request.url.raw_path.decode() == raw_path  # sent exactly as written
    assert [call for call in calls if UNKNOWN in call] == []
    if below == "/":  # SPA fallback, as for every unknown name
        assert (response.status_code, response.content) == (200, INDEX)
    else:
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "NOT_FOUND"


def test_a_known_file_is_read_from_its_stored_path(client: TestClient, web_dist: Path) -> None:
    """The counterpart: the recorder sees the access to a file of the web UI."""
    with recorded_calls() as calls:
        assert client.get(f"/{SCRIPT}").content == FILES[SCRIPT]
        assert client.get("/favicon.svg").content == FILES["favicon.svg"]
    for name in (SCRIPT, "favicon.svg"):
        assert any(str(web_dist / name) in call for call in calls)


@pytest.mark.usefixtures("path_rules")
@pytest.mark.parametrize(
    ("path", "name", "media_type"),
    [
        ("/", "index.html", "text/html; charset=utf-8"),
        ("/index.html", "index.html", "text/html; charset=utf-8"),
        ("/settings/keys", "index.html", "text/html; charset=utf-8"),
        ("/assets", "index.html", "text/html; charset=utf-8"),
        ("/favicon.svg", "favicon.svg", "image/svg+xml"),
        ("/icons/app.svg", "icons/app.svg", "image/svg+xml"),
        (f"/{SCRIPT}", SCRIPT, "text/javascript; charset=utf-8"),
        (
            "/assets/parts/page-d4e5f6.css",
            "assets/parts/page-d4e5f6.css",
            "text/css; charset=utf-8",
        ),
    ],
)
def test_known_files_and_the_fallback(
    client: TestClient, path: str, name: str, media_type: str
) -> None:
    response = client.get(path)
    assert (response.status_code, response.content) == (200, FILES[name])
    assert response.headers["content-type"] == media_type
    assert response.headers["content-length"] == str(len(FILES[name]))
    assert response.headers["etag"]
    assert response.headers["last-modified"]
    assert response.headers["content-security-policy"] == CONTENT_SECURITY_POLICY
    assert response.headers["cache-control"] == "no-store"


def test_content_types_do_not_depend_on_the_system(
    bare_services: Services, web_dist: Path, request: pytest.FixtureRequest
) -> None:
    """A program can change the table of the system on Windows; then no script would run."""
    expected = {
        "index.html": "text/html; charset=utf-8",
        "favicon.svg": "image/svg+xml",
        "manifest.json": "application/json",
        "icons/app.png": "image/png",
        SCRIPT: "text/javascript; charset=utf-8",
        "assets/parts/page-d4e5f6.css": "text/css; charset=utf-8",
    }
    request.addfinalizer(mimetypes.init)  # back to the table of the system
    for name in expected:
        mimetypes.add_type("text/plain", Path(name).suffix)
    client = TestClient(_app(bare_services, web_dist))
    sent = {name: client.get(f"/{name}").headers["content-type"] for name in expected}
    assert sent == expected


def test_the_list_has_every_regular_file(web_dist: Path) -> None:
    (web_dist / "empty").mkdir()
    assert _known_files(web_dist) == {name: web_dist / name for name in FILES}


def test_names_in_the_list_are_the_same_on_windows() -> None:
    """Paths have backslashes there; the name in the list is the one in the URL."""
    files = _known_files(cast(Path, WindowsFolder("C:/gateway/web")))
    assert list(files) == list(FILES)
    assert str(files[SCRIPT]) == r"C:\gateway\web\assets\index-a1b2c3.js"


@pytest.mark.parametrize(
    "path",
    ["/favicon.svg/", "//favicon.svg", "/%2e/favicon.svg", "/FAVICON.SVG", "/favicon.svg%20"],
)
def test_only_the_exact_name_finds_a_file(client: TestClient, path: str) -> None:
    assert client.get(TEST_ORIGIN + path).content == INDEX


@pytest.mark.parametrize(
    "path",
    [
        "/assets/",
        "/assets/parts",
        "/assets/favicon.svg",
        "/assets/INDEX-A1B2C3.JS",
        "/assets/index-a1b2c3.js%20",
        "/assets/parts%5Cpage-d4e5f6.css",
    ],
)
def test_only_the_exact_name_finds_an_asset(client: TestClient, path: str) -> None:
    assert client.get(path).status_code == 404


@pytest.mark.parametrize(
    "path", ["/api", "/v1", "/health", "/api/v1/unknown", "/v1/unknown", "/health/unknown"]
)
def test_api_prefixes_never_fall_back(client: TestClient, path: str) -> None:
    response = client.get(path)
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


@pytest.mark.parametrize("prefix", ["api", "v1", "health"])
def test_a_file_below_an_api_prefix_is_not_served(
    bare_services: Services, web_dist: Path, prefix: str
) -> None:
    (web_dist / prefix).mkdir()
    (web_dist / prefix / "note.txt").write_bytes(b"note")
    client = TestClient(_app(bare_services, web_dist))
    assert client.get(f"/{prefix}/note.txt").status_code == 404


def test_head_of_an_asset_has_the_headers_of_get(client: TestClient) -> None:
    get, head = client.get(f"/{SCRIPT}"), client.head(f"/{SCRIPT}")
    assert (head.status_code, head.content) == (200, b"")
    for name in ("content-type", "content-length", "etag", "last-modified"):
        assert head.headers[name] == get.headers[name]


def test_conditional_requests_for_an_asset(client: TestClient) -> None:
    first = client.get(f"/{SCRIPT}").headers
    for condition in (
        {"If-None-Match": first["etag"]},
        {"If-Modified-Since": first["last-modified"]},
    ):
        response = client.get(f"/{SCRIPT}", headers=condition)
        assert (response.status_code, response.content) == (304, b"")
        assert response.headers["etag"] == first["etag"]
    changed = client.get(f"/{SCRIPT}", headers={"If-None-Match": '"other"'})
    assert (changed.status_code, changed.content) == (200, FILES[SCRIPT])


def test_assets_allow_reading_only(client: TestClient) -> None:
    response = client.post(f"/{SCRIPT}")
    assert response.status_code == 405
    assert response.headers["allow"] == "GET, HEAD"


def test_a_file_that_appears_after_the_start_is_not_served(
    client: TestClient, web_dist: Path
) -> None:
    (web_dist / "later.svg").write_bytes(b"later")
    (web_dist / "assets" / "later.js").write_bytes(b"later")
    assert client.get("/later.svg").content == INDEX
    assert client.get("/assets/later.js").status_code == 404


@pytest.mark.parametrize("name", ["favicon.svg", SCRIPT])
def test_a_file_that_changes_in_place_is_served_as_it_is_now(
    client: TestClient, web_dist: Path, name: str
) -> None:
    etag = client.get(f"/{name}").headers["etag"]
    (web_dist / name).write_bytes(FILES[name] * 2)
    response = client.get(f"/{name}", headers={"If-None-Match": etag})
    assert (response.status_code, response.content) == (200, FILES[name] * 2)
    assert response.headers["content-length"] == str(len(FILES[name] * 2))
    assert response.headers["etag"] != etag


@pytest.mark.parametrize(
    "change", ["file-removed", "file-is-a-link", "folder-is-a-link", "folder-is-a-file"]
)
def test_a_known_file_that_is_gone_is_an_unknown_name(
    client: TestClient, web_dist: Path, tmp_path: Path, change: str
) -> None:
    for name in ("icons/app.svg", "assets/parts/page-d4e5f6.css"):
        path = web_dist / name
        moved = path.parent.rename(tmp_path / path.parent.name)  # out of the web folder
        if change == "folder-is-a-link":
            path.parent.symlink_to(moved)
        elif change == "folder-is-a-file":
            path.parent.write_bytes(FILES[name])
        else:
            path.parent.mkdir()
        if change == "file-is-a-link":
            path.symlink_to(moved / path.name)
    assert client.get("/icons/app.svg").content == INDEX
    assert client.get("/assets/parts/page-d4e5f6.css").status_code == 404


@pytest.mark.parametrize("linked", [False, True], ids=["removed", "replaced-by-a-link"])
def test_the_fallback_is_404_without_index_html(
    client: TestClient, web_dist: Path, tmp_path: Path, linked: bool
) -> None:
    (web_dist / "index.html").unlink()
    if linked:
        (web_dist / "index.html").symlink_to(tmp_path / UNKNOWN)
    for path in ("/", "/index.html", "/settings/keys"):
        response = client.get(path)
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "NOT_FOUND"


def test_links_that_leave_the_web_folder_are_left_out(
    bare_services: Services, web_dist: Path, tmp_path: Path
) -> None:
    (web_dist / "inside.svg").symlink_to(web_dist / "favicon.svg")
    (web_dist / "outside.svg").symlink_to(tmp_path / UNKNOWN)
    (web_dist / "outside").symlink_to(tmp_path)
    (web_dist / "loop.svg").symlink_to(web_dist / "loop.svg")
    (web_dist / "assets" / "outside.js").symlink_to(tmp_path / UNKNOWN)
    client = TestClient(_app(bare_services, web_dist))
    assert client.get("/inside.svg").content == FILES["favicon.svg"]
    for path in ("/outside.svg", f"/outside/{UNKNOWN}", "/outside/web/favicon.svg", "/loop.svg"):
        assert client.get(path).content == INDEX
    assert client.get("/assets/outside.js").status_code == 404


@pytest.mark.parametrize("given_as", ["link", "relative-path"])
def test_the_web_folder_may_be_a_link_or_a_relative_path(
    bare_services: Services,
    web_dist: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    given_as: str,
) -> None:
    monkeypatch.chdir(tmp_path)
    folder = Path(web_dist.name)
    if given_as == "link":
        folder = tmp_path / "current"
        folder.symlink_to(web_dist)
    client = TestClient(_app(bare_services, folder))
    for name in ("index.html", "favicon.svg", SCRIPT):
        assert client.get(f"/{name}").content == FILES[name]


def test_an_entry_that_cannot_be_checked_is_left_out(
    bare_services: Services, web_dist: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The gateway starts, and the other files are served."""
    stat = os.stat

    def refusing(path: Any, *args: Any, **kwargs: Any) -> os.stat_result:
        if str(path).endswith("favicon.svg"):
            raise PermissionError(errno.EACCES, "Permission denied")
        return stat(path, *args, **kwargs)

    monkeypatch.setattr(os, "stat", refusing)
    client = TestClient(_app(bare_services, web_dist))
    assert client.get("/favicon.svg").content == INDEX
    assert client.get(f"/{SCRIPT}").content == FILES[SCRIPT]


def _logged(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    return [record for record in caplog.records if record.name == "gateway.web_ui"]


@pytest.mark.parametrize("linked", ["assets", "index.html"])
def test_a_web_ui_that_cannot_work_is_logged_at_the_start(
    bare_services: Services,
    web_dist: Path,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    linked: str,
) -> None:
    """``assets`` or ``index.html`` is only a link to another place. The API starts anyway."""
    (web_dist / linked).rename(tmp_path / linked)
    (web_dist / linked).symlink_to(tmp_path / linked)
    client = TestClient(_app(bare_services, web_dist))
    (record,) = _logged(caplog)
    assert (record.levelname, record.getMessage()) == ("WARNING", "component_unavailable")
    assert vars(record)["component"] == "web_ui"
    assert str(tmp_path) not in str(vars(record))  # no path
    assert client.get("/").status_code == (200 if linked == "assets" else 404)
    assert client.get(f"/{SCRIPT}").status_code == 404
    assert client.get("/health/live").status_code == 200


def test_a_complete_web_ui_starts_without_a_warning(
    bare_services: Services, web_dist: Path, caplog: pytest.LogCaptureFixture
) -> None:
    _app(bare_services, web_dist)
    assert _logged(caplog) == []


def test_a_folder_without_index_html_is_no_web_ui(
    bare_services: Services, web_dist: Path, caplog: pytest.LogCaptureFixture
) -> None:
    (web_dist / "index.html").unlink()
    client = TestClient(_app(bare_services, web_dist))
    assert _logged(caplog) == []
    for path in ("/", "/favicon.svg", f"/{SCRIPT}"):
        assert client.get(path).status_code == 404
