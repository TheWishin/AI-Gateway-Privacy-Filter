"""Provider secrets in process memory only (ADR-023 AB-4; INV-28 not met in D1, documented).

Values never leave this object except through ``get`` for the adapter that sends the request.
"""

from __future__ import annotations

import threading
from collections.abc import Mapping

from gateway.platform.config import ProviderEnv


class InMemoryProviderSecrets:
    def __init__(self) -> None:
        self._values: dict[str, str] = {}
        self._lock = threading.Lock()

    @classmethod
    def from_env(cls, providers: Mapping[str, ProviderEnv]) -> InMemoryProviderSecrets:
        store = cls()
        for provider_id, env in providers.items():
            if env.api_key is not None:
                store.set(provider_id, env.api_key.reveal())
        return store

    def set(self, provider_id: str, secret: str) -> None:
        with self._lock:
            self._values[provider_id] = secret

    def get(self, provider_id: str) -> str | None:
        with self._lock:
            return self._values.get(provider_id)

    def has(self, provider_id: str) -> bool:
        with self._lock:
            return provider_id in self._values

    def clear(self, provider_id: str) -> None:
        with self._lock:
            self._values.pop(provider_id, None)

    def __repr__(self) -> str:
        return f"InMemoryProviderSecrets(providers={sorted(self._values)})"
