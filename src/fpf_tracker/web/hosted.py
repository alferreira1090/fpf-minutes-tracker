"""Hosted configuration and HTTP privacy. Vercel handles authentication before ASGI."""
from __future__ import annotations

import os
import re

from fastapi import FastAPI, Request
from psycopg import ProgrammingError
from psycopg.conninfo import conninfo_to_dict
from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse, PlainTextResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from ..storage.postgres import PostgresDatabase, PostgresReportStore
from .app import create_app

_CACHE_CONTROL = "private, no-store"
_SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
_DOMAIN_LABEL = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
_HTTPS_ORIGIN = re.compile(rf"https://{_DOMAIN_LABEL}(?:\.{_DOMAIN_LABEL})+")


def _required(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"Hosted mode requires {name}")
    return value


def _database_url() -> str:
    value = _required("FPF_DATABASE_URL")
    try:
        parameters = conninfo_to_dict(value)
    except ProgrammingError:
        parameters = {}
    if not all(parameters.get(key) for key in ("host", "dbname", "user")):
        raise RuntimeError("FPF_DATABASE_URL must be a PostgreSQL connection string with a host, database and user")
    return value


def _allowed_origins() -> frozenset[str]:
    configured = os.environ.get("FPF_ALLOWED_ORIGINS", "").strip()
    origins = frozenset(origin.strip() for origin in configured.split(",")) if configured else frozenset()
    if any(not _HTTPS_ORIGIN.fullmatch(origin) for origin in origins):
        raise RuntimeError("FPF_ALLOWED_ORIGINS must contain exact HTTPS origins without a port, path or wildcard")
    if deployment_host := os.environ.get("VERCEL_URL"):
        deployment_origin = f"https://{deployment_host}"
        if not _HTTPS_ORIGIN.fullmatch(deployment_origin):
            raise RuntimeError("VERCEL_URL must contain only the generated deployment hostname")
        origins |= {deployment_origin}
    if not origins:
        raise RuntimeError("Hosted mode requires FPF_ALLOWED_ORIGINS or VERCEL_URL")
    return origins


class _HostedPrivacy:
    def __init__(self, app: ASGIApp, *, origins: frozenset[str]):
        self.app = app
        self.origins = origins

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_private(message: Message) -> None:
            if message["type"] == "http.response.start":
                MutableHeaders(scope=message)["Cache-Control"] = _CACHE_CONTROL
            await send(message)

        if scope["method"] not in _SAFE_METHODS:
            headers = Headers(scope=scope)
            origins = headers.getlist("origin")
            hosts = headers.getlist("host")
            # Both checks matter: an approved alias can't initiate writes to another alias.
            # Do not infer the destination or authenticate from forwarding headers.
            if (len(origins) != 1 or len(hosts) != 1 or origins[0] not in self.origins
                    or origins[0] != f"https://{hosts[0].lower()}"):
                response = JSONResponse({"detail": "Origem do pedido não autorizada"}, status_code=403)
                await response(scope, receive, send_private)
                return
        await self.app(scope, receive, send_private)


def _server_error(_request: Request, _exc: Exception) -> PlainTextResponse:
    # Starlette's ServerErrorMiddleware sends this response outside user middleware.
    return PlainTextResponse("Erro interno do servidor", status_code=500, headers={"Cache-Control": _CACHE_CONTROL})


def create_hosted_app() -> FastAPI:
    url = _database_url()
    origins = _allowed_origins()
    db = PostgresDatabase(url)
    app = create_app(db=db, sources=PostgresReportStore(), hosted=True)
    app.add_middleware(_HostedPrivacy, origins=origins)
    app.add_exception_handler(500, _server_error)
    return app
