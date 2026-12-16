"""Fake provider for integration tests (ticket D1-07, owner: team C).

Runs as its own process (``python -m fake_provider``) or in-process via ``create_app``. Records
what it receives so tests can assert that only transformed text leaves the gateway.
"""
