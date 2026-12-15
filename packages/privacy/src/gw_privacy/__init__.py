"""Gateway AI privacy core.

Pure library: no network, database, logging, file or environment access (ADR-014 R-03).
Enforced by import-linter and ``tests/architecture/test_core_purity.py``.
"""
