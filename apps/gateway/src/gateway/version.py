"""Product version of Gateway AI: the version testers see.

It appears in the start banner of ``gateway-start`` (``gateway.launcher``), in the name of the
beta package (``gateway-ai-<version>``, ``scripts/build_release.py``) and, read from
``apps/web/package.json`` at build time, in the dialog «Über Gateway AI» of the console. The
Python packages of the workspace carry the same version in PEP 440 form (``0.1.0b1`` for
``0.1.0-beta.1``); ``tests/unit/release/test_version_consistency.py`` keeps them all equal.

Not the version of the API contract: that stays ``0.1.0-d1`` in ``gateway.bootstrap`` and in the
generated OpenAPI file, and changes only with the contract.

Standard library only: ``gateway.launcher`` imports this module before it switches core dumps
off (INV-20).
"""

from __future__ import annotations

from typing import Final

#: Semantic version with an optional pre-release part (``-alpha.N``, ``-beta.N``, ``-rc.N``).
PRODUCT_VERSION: Final = "0.1.0-beta.1"
