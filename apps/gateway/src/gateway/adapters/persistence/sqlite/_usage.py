"""UsageStore on SQLite: daily counters with atomic upserts, no cost (ADR-023)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date
from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from gateway.adapters.persistence.sqlite import _schema as s
from gateway.adapters.persistence.sqlite._db import (
    TENANT,
    Db,
    enc_day,
    invalid,
    non_negative,
    req_text,
)
from gateway.domain.stores import UsageDay


class SqliteUsageStore:
    def __init__(self, db: Db) -> None:
        self._db = db

    def record(
        self,
        *,
        day: date,
        route: str,
        decision: str,
        category_counts: Mapping[str, int],
        tokens_in: int,
        tokens_out: int,
    ) -> None:
        key = {"tenant_id": TENANT, "day": enc_day(day), "route": req_text(route)}
        decision = req_text(decision)
        t_in, t_out = non_negative(tokens_in), non_negative(tokens_out)
        cats: dict[str, int] = {}
        for name, hits in category_counts.items():
            if non_negative(hits) is None:
                raise invalid()
            cats[req_text(name)] = hits
        with self._db.tx() as conn:
            stmt = sqlite_insert(s.usage_daily).values(
                **key, decision=decision, requests=1, tokens_in=t_in, tokens_out=t_out
            )
            conn.execute(
                stmt.on_conflict_do_update(
                    index_elements=["tenant_id", "day", "route", "decision"],
                    set_={
                        "requests": s.usage_daily.c.requests + 1,
                        "tokens_in": s.usage_daily.c.tokens_in + t_in,
                        "tokens_out": s.usage_daily.c.tokens_out + t_out,
                    },
                )
            )
            for name, hits in cats.items():
                cstmt = sqlite_insert(s.usage_categories_daily).values(
                    **key, category=name, hits=hits
                )
                conn.execute(
                    cstmt.on_conflict_do_update(
                        index_elements=["tenant_id", "day", "route", "category"],
                        set_={"hits": s.usage_categories_daily.c.hits + hits},
                    )
                )

    def report(self, *, start: date, end: date) -> Sequence[UsageDay]:
        """Inclusive range, newest day first, then route."""
        lo, hi = enc_day(start), enc_day(end)
        days: dict[tuple[str, str], dict[str, Any]] = {}
        with self._db.tx(read_only=True) as conn:
            for row in conn.execute(
                select(s.usage_daily).where(
                    s.usage_daily.c.tenant_id == TENANT, s.usage_daily.c.day.between(lo, hi)
                )
            ):
                entry = days.setdefault(
                    (row.day, row.route),
                    {"requests": 0, "in": 0, "out": 0, "decisions": {}, "cats": {}},
                )
                entry["requests"] += row.requests
                entry["in"] += row.tokens_in
                entry["out"] += row.tokens_out
                entry["decisions"][row.decision] = row.requests
            for row in conn.execute(
                select(s.usage_categories_daily).where(
                    s.usage_categories_daily.c.tenant_id == TENANT,
                    s.usage_categories_daily.c.day.between(lo, hi),
                )
            ):
                known = days.get((row.day, row.route))
                if known is not None:
                    known["cats"][row.category] = row.hits
        ordered = sorted(days, key=lambda k: k[1])
        ordered.sort(key=lambda k: k[0], reverse=True)
        return [
            UsageDay(
                day=date.fromisoformat(day),
                route=route,
                requests=days[(day, route)]["requests"],
                tokens_in=days[(day, route)]["in"],
                tokens_out=days[(day, route)]["out"],
                decision_counts=days[(day, route)]["decisions"],
                category_counts=days[(day, route)]["cats"],
            )
            for day, route in ordered
        ]
