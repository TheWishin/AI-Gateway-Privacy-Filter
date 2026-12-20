"""TLS context of the deadline transport: no key log from the environment (threat model LP-17).

Python's ``ssl.create_default_context`` reads ``SSLKEYLOGFILE``, and ``trust_env=False`` in httpx
does not change that. With the variable set, every TLS connection to a provider would write its
session keys to that file, and anyone who can read the file could decrypt recorded traffic.
"""

from __future__ import annotations

import pathlib

import httpx
import pytest
from gw_inference.transport import DeadlineTransport


@pytest.mark.parametrize("verify", [True, False])
def test_tls_session_keys_are_not_logged(
    verify: bool, monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
) -> None:
    monkeypatch.setenv("SSLKEYLOGFILE", str(tmp_path / "keys.log"))
    transport = DeadlineTransport(limits=httpx.Limits(max_connections=1), verify=verify)
    try:
        context = transport._pool._ssl_context
        assert context is not None
        assert context.keylog_filename is None
    finally:
        transport.close()
