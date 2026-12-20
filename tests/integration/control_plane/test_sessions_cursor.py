"""Session store, cursor codec and keyset paging (D1-10). Property tests with Hypothesis."""

from __future__ import annotations

import threading
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from gateway.application.control import cursor as cursor_module
from gateway.application.control.cursor import CursorCodec, keyset_page
from gateway.application.control.sessions import SessionStore, is_well_formed_token
from gateway.platform.errors import ErrorCode, ErrorReason, GatewayError
from hypothesis import given, settings
from hypothesis import strategies as st

NOW = datetime(2026, 12, 15, 9, 0, tzinfo=UTC)


# --- Sessions -------------------------------------------------------------------------------------


def test_session_ids_and_tokens_are_random_and_hidden() -> None:
    store = SessionStore()
    sessions = [store.create(actor_ref="act_demoadmin01", now=NOW) for _ in range(50)]
    ids = {s.session_id for s in sessions}
    tokens = {s.csrf_token for s in sessions}
    assert len(ids) == 50
    assert len(tokens) == 50
    assert ids.isdisjoint(tokens)
    for session in sessions:
        assert is_well_formed_token(session.session_id)
        assert session.session_id not in repr(session)
        assert session.csrf_token not in repr(session)
    assert repr(store) == "SessionStore()"


def test_idle_and_absolute_expiry() -> None:
    store = SessionStore(idle_timeout=timedelta(minutes=30), absolute_lifetime=timedelta(hours=8))
    session = store.create(actor_ref="act_demoadmin01", now=NOW)
    assert store.get(session.session_id, now=NOW + timedelta(minutes=29)) is not None
    assert store.get(session.session_id, now=NOW + timedelta(minutes=58)) is not None
    assert store.get(session.session_id, now=NOW + timedelta(minutes=89)) is None
    assert store.count() == 0  # expired sessions are removed


def test_revoke_and_unknown_ids() -> None:
    store = SessionStore()
    session = store.create(actor_ref="act_demoadmin01", now=NOW)
    assert store.get("A" * 43, now=NOW) is None
    assert store.get("short", now=NOW) is None
    assert store.revoke("short") is False
    assert store.revoke(session.session_id) is True
    assert store.revoke(session.session_id) is False
    assert store.get(session.session_id, now=NOW) is None


def test_store_is_bounded() -> None:
    store = SessionStore(max_sessions=3)
    first = store.create(actor_ref="act_demoadmin01", now=NOW)
    for minute in range(1, 4):
        store.create(actor_ref="act_demoadmin01", now=NOW + timedelta(minutes=minute))
    assert store.count() == 3
    assert store.get(first.session_id, now=NOW + timedelta(minutes=5)) is None


def test_csrf_comparison() -> None:
    session = SessionStore().create(actor_ref="act_demoadmin01", now=NOW)
    assert session.csrf_matches(session.csrf_token)
    assert not session.csrf_matches(session.csrf_token[:-1] + "x")
    assert not session.csrf_matches("")
    assert not session.csrf_matches("é" * 43)


def test_invalid_settings_are_rejected() -> None:
    with pytest.raises(ValueError, match="invalid session settings"):
        SessionStore(idle_timeout=timedelta(0))


def test_concurrent_creation_is_safe() -> None:
    store = SessionStore(max_sessions=10_000)
    created: list[str] = []
    lock = threading.Lock()

    def worker() -> None:
        for _ in range(100):
            session = store.create(actor_ref="act_demoadmin01", now=NOW)
            with lock:
                created.append(session.session_id)

    threads = [threading.Thread(target=worker) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert store.count() == 800
    assert len(set(created)) == 800


# --- Cursor codec ---------------------------------------------------------------------------------

# A cursor holds at most 512 characters: a 22-character MAC and the position as base64url-encoded
# JSON, which leaves room for 367 bytes of JSON, or 121 bytes for each of three values besides the
# brackets and commas. json.dumps escapes a control or non-ASCII character to at most 6 bytes
# (\uXXXX) and a character outside the BMP to a surrogate pair of 12 bytes. The longest values
# drawn below stay within 121 bytes, so every drawn position fits
# (test_drawn_positions_fit_the_cursor_limit).
ANY_TEXT_MAX_SIZE = 9  # 2 quotes + 9 * 12 = 110 bytes
BMP_TEXT_MAX_SIZE = 19  # 2 + 19 * 6 = 116 bytes
ASCII_TEXT_MAX_SIZE = 40  # quote and backslash take 2 bytes: 2 + 40 * 2 = 82 bytes

bmp_characters = st.characters(codec="utf-8", max_codepoint=0xFFFF)  # without surrogates
printable_ascii = st.characters(min_codepoint=0x20, max_codepoint=0x7E)
positions = st.lists(
    st.one_of(
        st.integers(min_value=-(2**53), max_value=2**53),  # at most 17 bytes
        st.text(max_size=ANY_TEXT_MAX_SIZE),  # any character, also outside the BMP
        st.text(bmp_characters, max_size=BMP_TEXT_MAX_SIZE),
        st.text(printable_ascii, max_size=ASCII_TEXT_MAX_SIZE),
    ),
    min_size=1,
    max_size=3,
)


@settings(max_examples=60, deadline=None)
@given(position=positions, scope=st.text(max_size=30))
def test_cursor_round_trip(position: list[int | str], scope: str) -> None:
    codec = CursorCodec()
    cursor = codec.encode(scope, position)
    types = [type(value) for value in position]
    assert codec.decode(scope, cursor, types=types) == position


@settings(max_examples=60, deadline=None)
@given(position=positions, index=st.integers(min_value=0), replacement=st.sampled_from("AQw_-9"))
def test_cursor_tampering_is_detected(
    position: list[int | str], index: int, replacement: str
) -> None:
    codec = CursorCodec()
    cursor = codec.encode("scope", position)
    index %= len(cursor)
    if cursor[index] == replacement:
        return
    tampered = cursor[:index] + replacement + cursor[index + 1 :]
    with pytest.raises(GatewayError):
        codec.decode("scope", tampered, types=[type(v) for v in position])


@pytest.mark.parametrize(
    "value",
    [
        pytest.param(-(2**53), id="integer"),
        pytest.param("\U0010ffff" * ANY_TEXT_MAX_SIZE, id="any-text"),
        pytest.param("\x00" * BMP_TEXT_MAX_SIZE, id="bmp-text"),
        pytest.param('"' * ASCII_TEXT_MAX_SIZE, id="ascii-text"),
    ],
)
def test_drawn_positions_fit_the_cursor_limit(value: int | str) -> None:
    """Three of the longest values of each kind that ``positions`` draws still encode.

    JSON lengths add up, so no mix of kinds is longer than three values of the longest kind.
    """
    assert len(CursorCodec().encode("scope", [value, value, value])) <= 512


@pytest.mark.parametrize(
    ("character", "longest"),
    [
        pytest.param("x", 363, id="ascii"),  # 1 byte of JSON per character
        pytest.param("\x1f", 60, id="control"),  # 6 bytes
        pytest.param("\U00010000", 30, id="astral"),  # 12 bytes
    ],
)
def test_cursor_encode_refuses_more_than_512_characters(character: str, longest: int) -> None:
    """A text of ``longest`` characters still fits in a cursor, one character more does not."""
    codec = CursorCodec()
    assert len(codec.encode("scope", [character * longest])) <= 512
    with pytest.raises(ValueError, match="cursor too long"):
        codec.encode("scope", [character * (longest + 1)])


def test_cursor_decode_refuses_more_than_512_characters() -> None:
    codec = CursorCodec()
    longest = codec.encode("scope", ["x" * 363])
    assert len(longest) == 512
    assert codec.decode("scope", longest, types=[str]) == ["x" * 363]
    # encode signs nothing longer, so its limit is lifted for one call: the cursor of 513
    # characters carries a valid MAC, and decode has to refuse it for its length alone.
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(cursor_module, "_MAX_CURSOR_LENGTH", 513)
        too_long = codec.encode("scope", ["x" * 364])
    assert len(too_long) == 513
    with pytest.raises(GatewayError) as caught:
        codec.decode("scope", too_long, types=[str])
    assert caught.value.code is ErrorCode.INVALID_REQUEST
    assert caught.value.reason is ErrorReason.INVALID_VALUE


def test_cursor_rejects_other_scope_key_and_types() -> None:
    codec = CursorCodec()
    cursor = codec.encode("policies|", [3, "abc"])
    with pytest.raises(GatewayError):
        codec.decode("policies|draft", cursor, types=[int, str])
    with pytest.raises(GatewayError):
        CursorCodec().decode("policies|", cursor, types=[int, str])
    with pytest.raises(GatewayError):
        codec.decode("policies|", cursor, types=[str, str])
    with pytest.raises(GatewayError):
        codec.decode("policies|", cursor, types=[int])
    bool_cursor = codec.encode("s", [True])
    with pytest.raises(GatewayError):
        codec.decode("s", bool_cursor, types=[int])
    assert repr(codec) == "CursorCodec()"


# --- Keyset paging --------------------------------------------------------------------------------


@settings(max_examples=60, deadline=None)
@given(
    items=st.lists(st.integers(min_value=0, max_value=50), unique=True, max_size=30),
    limit=st.integers(min_value=1, max_value=7),
)
def test_keyset_pages_cover_everything_once(items: list[int], limit: int) -> None:
    collected: list[int] = []
    after = None
    for _ in range(len(items) + 2):
        page, after = keyset_page(items, lambda v: (v,), limit=limit, after=after)
        assert len(page) <= limit
        collected.extend(page)
        if after is None:
            break
    assert collected == sorted(items, reverse=True)


# --- Readiness stays free of configuration details ------------------------------------------------


def test_ready_reveals_no_details(client: TestClient) -> None:
    response = client.get("/health/ready")
    assert response.status_code == 503  # providers and detector are not wired in these tests
    assert response.json() == {"status": "unavailable"}
