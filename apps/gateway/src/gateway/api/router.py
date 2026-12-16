"""Router registration (foundation, D1-02). Tickets add routes to their own router modules;
this file does not change in wave 1."""

from __future__ import annotations

from fastapi import FastAPI

from gateway.api import health
from gateway.api.bff import auth as bff_auth
from gateway.api.control import routes as control_routes
from gateway.api.data import routes as data_routes


def include_routers(app: FastAPI) -> None:
    app.include_router(health.router)
    app.include_router(bff_auth.router)
    app.include_router(control_routes.router)
    app.include_router(data_routes.router)
