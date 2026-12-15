"""Fake provider application (ticket D1-07). Frozen signature (D1-02)."""

from __future__ import annotations

from fastapi import FastAPI


def create_app() -> FastAPI:
    """App serving ``/v1/chat/completions`` (OpenAI), ``/v1/messages`` (Anthropic) and
    ``/v1beta/models/{model}:generateContent`` (Gemini) with scriptable behaviour."""
    raise NotImplementedError("D1-07")
