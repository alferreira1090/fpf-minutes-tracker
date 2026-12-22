"""Configure the Vercel-protected admin or app-authenticated member surface."""
from __future__ import annotations

import os
import re

from fastapi import FastAPI, Request
from psycopg import ProgrammingError
from psycopg.conninfo import conninfo_to_dict
from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse, PlainTextResponse, RedirectResponse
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
    def __init__(self, app: ASGIApp, *, origins: frozenset[str], canonical: str | None = None):
        self.app = app
        self.origins = origins
        self.canonical = canonical

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_private(message: Message) -> None:
            if message["type"] == "http.response.start":
                MutableHeaders(scope=message)["Cache-Control"] = _CACHE_CONTROL
            await send(message)

        if self.canonical or scope["method"] not in _SAFE_METHODS:
            headers = Headers(scope=scope)
            hosts = headers.getlist("host")
            destination = f"https://{hosts[0].lower()}" if len(hosts) == 1 else None
            if self.canonical and destination != self.canonical:
                if destination in self.origins and scope["method"] in {"GET", "HEAD"}:
                    # Do not forward alias paths, return URLs, or authorization codes.
                    response = RedirectResponse(self.canonical + "/", status_code=303)
                else:
                    response = JSONResponse({"detail": "Endereço não autorizado"}, status_code=404)
                await response(scope, receive, send_private)
                return
            if scope["method"] not in _SAFE_METHODS:
                origins = headers.getlist("origin")
                # An approved alias cannot write to another alias. Ignore forwarding headers.
                if len(origins) != 1 or origins[0] != destination or origins[0] not in self.origins:
                    response = JSONResponse({"detail": "Origem do pedido não autorizada"}, status_code=403)
                    await response(scope, receive, send_private)
                    return
        await self.app(scope, receive, send_private)


def _server_error(_request: Request, _exc: Exception) -> PlainTextResponse:
    # Starlette's ServerErrorMiddleware sends this response outside user middleware.
    return PlainTextResponse("Erro interno do servidor", status_code=500, headers={"Cache-Control": _CACHE_CONTROL})


def _members_app(db: PostgresDatabase, origin: str) -> FastAPI:
    from starlette.middleware.sessions import SessionMiddleware

    from ..storage.members import MemberStorage
    from .app import create_member_app
    from .member_sessions import OIDC_COOKIE, OIDC_MAX_AGE, MemberSessions

    issuer = _required("FPF_MEMBER_OIDC_ISSUER")
    if not _HTTPS_ORIGIN.fullmatch(issuer):
        raise RuntimeError("FPF_MEMBER_OIDC_ISSUER must be an exact HTTPS origin")
    session_key = _required("FPF_MEMBER_SESSION_KEY")
    if len(session_key) < 32:
        raise RuntimeError("FPF_MEMBER_SESSION_KEY must have at least 32 characters")
    if os.environ.get("FPF_CLERK_ADMIN_SECRET"):
        raise RuntimeError("The member surface must not have FPF_CLERK_ADMIN_SECRET")
    sessions = MemberSessions(
        MemberStorage(db), origin=origin, issuer=issuer, client_id=_required("FPF_MEMBER_OIDC_CLIENT_ID"),
        client_secret=_required("FPF_MEMBER_OIDC_CLIENT_SECRET"),
    )
    app = create_member_app(sessions.stats_for_request)
    app.include_router(sessions.router(app.state.templates))
    app.add_middleware(SessionMiddleware, secret_key=session_key, session_cookie=OIDC_COOKIE,
                       max_age=OIDC_MAX_AGE, https_only=True)
    return app


def create_hosted_app() -> FastAPI:
    surface = _required("FPF_HOSTED_SURFACE")
    if surface not in {"admin", "member"}:
        raise RuntimeError("FPF_HOSTED_SURFACE must be admin or member")
    db = PostgresDatabase(_database_url())
    origins = _allowed_origins()
    canonical = None
    if surface == "admin":
        app = create_app(db=db, sources=PostgresReportStore(), hosted=True)
        if secret := os.environ.get("FPF_CLERK_ADMIN_SECRET", "").strip():
            from ..storage.members import MemberStorage
            from .member_admin import ClerkInvitations, member_admin_router

            templates = app.state.templates
            templates.env.globals["manage_members"] = True
            app.include_router(member_admin_router(MemberStorage(db), ClerkInvitations(secret), templates))
    else:
        canonical = _required("FPF_MEMBER_ORIGIN")
        if canonical not in origins:
            raise RuntimeError("FPF_MEMBER_ORIGIN must be an approved HTTPS origin")
        app = _members_app(db, canonical)
    app.add_middleware(_HostedPrivacy, origins=origins, canonical=canonical)
    app.add_exception_handler(500, _server_error)
    return app
