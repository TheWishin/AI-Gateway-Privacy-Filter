"""Opaque page cursors (contract parameter ``Cursor``) and keyset pagination helpers.

A cursor carries the sort key of the last delivered item and an HMAC over that position plus
the endpoint and filter scope, keyed per process. A manipulated or foreign cursor, or one
reused with other filters, is rejected with 400 (D1 reason ``INVALID_VALUE``; the contract's
``INVALID_CURSOR`` is not in the frozen reason list). Cursors expire with the process.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import re
import secrets
from collections.abc import Callable, Sequence
from typing import Final

from gateway.platform.errors import ErrorCode, ErrorReason, GatewayError

CursorValue = str | int
CursorKey = tuple[CursorValue, ...]
_MAC_CHARS: Final = 22  # 16 bytes, base64url without padding
_MAX_CURSOR_LENGTH: Final = 512
_CURSOR_FORMAT: Final = re.compile(r"[A-Za-z0-9_-]{23,512}")


def invalid_cursor() -> GatewayError:
    return GatewayError(ErrorCode.INVALID_REQUEST, reason=ErrorReason.INVALID_VALUE)


def _b64encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64decode(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


class CursorCodec:
    """Signs and verifies cursor positions. The key lives in process memory only."""

    def __init__(self, key: bytes | None = None) -> None:
        self._key = key if key is not None else secrets.token_bytes(32)

    def _mac(self, scope: str, body: str) -> str:
        digest = hmac.new(self._key, f"{scope}\x00{body}".encode(), hashlib.sha256).digest()
        return _b64encode(digest[:16])

    def encode(self, scope: str, position: Sequence[CursorValue]) -> str:
        body = _b64encode(json.dumps(list(position), separators=(",", ":")).encode())
        cursor = self._mac(scope, body) + body
        if len(cursor) > _MAX_CURSOR_LENGTH:
            raise ValueError("cursor too long")
        return cursor

    def decode(self, scope: str, cursor: str, *, types: Sequence[type]) -> list[CursorValue]:
        """Verify ``cursor`` for ``scope`` and return its position with the expected ``types``."""
        if _CURSOR_FORMAT.fullmatch(cursor) is None:
            raise invalid_cursor()
        mac, body = cursor[:_MAC_CHARS], cursor[_MAC_CHARS:]
        if not hmac.compare_digest(mac, self._mac(scope, body)):
            raise invalid_cursor()
        try:
            position = json.loads(_b64decode(body))
        except (binascii.Error, UnicodeDecodeError, ValueError):
            raise invalid_cursor() from None
        if not isinstance(position, list) or len(position) != len(types):
            raise invalid_cursor()
        values: list[CursorValue] = []
        for value, expected in zip(position, types, strict=True):
            # ``type`` instead of ``isinstance``: ``True`` must not pass as an int.
            if type(value) is not expected or not isinstance(value, str | int):
                raise invalid_cursor()
            values.append(value)
        return values

    def __repr__(self) -> str:
        return "CursorCodec()"


def keyset_page[T](
    items: Sequence[T], key: Callable[[T], CursorKey], *, limit: int, after: CursorKey | None
) -> tuple[list[T], CursorKey | None]:
    """Sort ``items`` newest first by ``key`` and return the page after ``after``.

    The second value is the key of the last item when more items follow, else ``None``.
    """
    ordered = sorted(items, key=key, reverse=True)
    if after is not None:
        ordered = [item for item in ordered if key(item) < after]
    page = ordered[:limit]
    next_key = key(page[-1]) if len(ordered) > limit and page else None
    return page, next_key
