"""Helpers for provider adapter tests (D1-07). Synthetic values only."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Literal

import httpx
from gateway.domain.providers import CanonicalMessage, CanonicalRequest, Role
from gateway.domain.stores import AdapterType, ProviderConfigRecord, StoreError

Status = Literal["pending_review", "approved", "disabled"]
NOW = datetime(2026, 12, 15, 12, 0, tzinfo=UTC)

DEFAULT_TEXT = "Bitte schreibe an Frau [PERSON_1] ([EMAIL_1])."


def synthetic_key(name: str) -> str:
    """Obviously fake provider key, assembled at runtime."""
    return "-".join(("test", name, "key", "0" * 16))


def make_request(
    *messages: tuple[Role, str], model: str = "test-model-a", max_tokens: int = 64
) -> CanonicalRequest:
    pairs = messages or (("user", DEFAULT_TEXT),)
    return CanonicalRequest(
        request_id="req_test0001",
        provider_model=model,
        messages=tuple(CanonicalMessage(role=role, content=content) for role, content in pairs),
        max_tokens=max_tokens,
    )


@dataclass
class Recorder:
    """Keeps what a mock transport received."""

    requests: list[httpx.Request] = field(default_factory=list)

    @property
    def count(self) -> int:
        return len(self.requests)


def config(
    name: str,
    adapter_type: AdapterType,
    *,
    status: Status = "approved",
    model: str | None = "config-model-1",
) -> ProviderConfigRecord:
    return ProviderConfigRecord(
        config_id=f"00000000-0000-4000-8000-00000000000{len(name)}",
        name=name,
        adapter_type=adapter_type,
        endpoint_ref="demo-endpoint",
        region_claim="CH",
        status=status,
        model=model,
        created_at=NOW,
    )


class FakeConfigs:
    """In-memory ``ProviderConfigStore``."""

    def __init__(self, *records: ProviderConfigRecord) -> None:
        self.records = {record.name: record for record in records}
        self.fail = False

    def list(self) -> Sequence[ProviderConfigRecord]:
        if self.fail:
            raise StoreError()
        return list(self.records.values())

    def get(self, name: str) -> ProviderConfigRecord | None:
        if self.fail:
            raise StoreError()
        return self.records.get(name)

    def upsert(
        self,
        *,
        name: str,
        adapter_type: AdapterType,
        endpoint_ref: str,
        region_claim: str,
        status: Status,
        model: str | None,
        actor: str,
    ) -> ProviderConfigRecord:
        record = config(name, adapter_type, status=status, model=model)
        self.records[name] = record
        return record
