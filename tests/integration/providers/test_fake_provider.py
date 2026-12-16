"""Fake provider app (D1-07): wire formats, auth checks, recording in memory only."""

from __future__ import annotations

from fake_provider.app import CANARY, create_app
from fastapi.testclient import TestClient


def test_gemini_route_answers_in_its_wire_format() -> None:
    app = create_app()
    with TestClient(app, base_url="https://generativelanguage.googleapis.com") as client:
        response = client.post(
            "/v1beta/models/fake-ok:generateContent",
            headers={"x-goog-api-key": "test-gemini-key-0000"},
            json={"contents": [{"role": "user", "parts": [{"text": "Hallo [PERSON_1]"}]}]},
        )
    assert response.status_code == 200
    candidate = response.json()["candidates"][0]
    assert candidate["finishReason"] == "STOP"
    assert "[PERSON_1]" in candidate["content"]["parts"][0]["text"]
    assert app.state.received[0].api == "gemini"


def test_missing_credentials_are_rejected() -> None:
    app = create_app()
    with TestClient(app) as client:
        assert client.post("/v1/chat/completions", json={"model": "fake-ok"}).status_code == 401
        assert (
            client.post(
                "/v1/messages", headers={"anthropic-version": "x"}, json={"model": "fake-ok"}
            ).status_code
            == 401
        )
        assert client.post("/v1/messages", json={"model": "fake-ok"}).status_code == 400
        gemini = client.post("/v1beta/models/fake-ok:generateContent", json={})
        assert gemini.status_code == 401


def test_error_answers_carry_the_canary_and_unknown_paths_are_recorded() -> None:
    app = create_app()
    with TestClient(app, follow_redirects=False) as client:
        response = client.post(
            "/v1/chat/completions",
            headers={"authorization": "Bearer test-openai-key-0000"},
            json={"model": "fake-429"},
        )
        assert response.status_code == 429
        assert CANARY in response.text
        assert response.headers["retry-after"] == "7"
        assert client.get("/somewhere").status_code == 404
    assert [r.api for r in app.state.received] == ["openai", "other"]
    assert "Bearer" not in repr(app.state.received[0])
