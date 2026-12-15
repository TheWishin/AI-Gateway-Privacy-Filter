"""Control plane use cases (ticket D1-10, owner: team A).

Modules: ``sessions`` (in-memory demo admin sessions), ``cursor`` (signed page cursors),
``state`` (process-local control plane state held by ``Services``), ``login`` (password check
and login throttling), ``use_cases`` (policies, audit, usage, keys, provider configs).
"""
