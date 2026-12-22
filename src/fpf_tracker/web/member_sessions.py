"""Hosted member sign-in; database grants are not stored in the browser."""
from __future__ import annotations

import secrets
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from urllib.parse import urlsplit

import httpx
from authlib.integrations.base_client import OAuthError
from authlib.integrations.starlette_client import OAuth
from fastapi import APIRouter, HTTPException, Request
from starlette.concurrency import run_in_threadpool
from starlette.responses import RedirectResponse
from starlette.templating import Jinja2Templates

from ..storage.members import MemberStorage

MEMBER_COOKIE = "__Host-fpf_member"
OIDC_COOKIE = "__Host-fpf_oidc"
OIDC_MAX_AGE = 600
_SESSION_AGE = timedelta(hours=8)
_LOGIN = "/auth/login"
_CALLBACK = "/auth/callback"


def _digest(token: str) -> str:
    return sha256(token.encode()).hexdigest()


def _https_endpoint(value: object) -> bool:
    if not isinstance(value, str):
        return False
    try:
        url = urlsplit(value)
        return url.scheme == "https" and bool(url.hostname) and url.username is None and not url.fragment
    except ValueError:
        return False


class MemberSessions:
    def __init__(self, storage: MemberStorage, *, origin: str, issuer: str, client_id: str, client_secret: str):
        self.storage = storage
        self.issuer = issuer
        self.callback = origin + _CALLBACK
        self.oauth = OAuth().register(
            "members", client_id=client_id, client_secret=client_secret,
            server_metadata_url=f"{issuer}/.well-known/openid-configuration",
            client_kwargs={
                "scope": "openid email public_metadata", "code_challenge_method": "S256",
                "token_endpoint_auth_method": "client_secret_basic", "timeout": 8,
            },
        )

    async def _check_provider(self) -> None:
        metadata = await self.oauth.load_server_metadata()
        endpoints = ("authorization_endpoint", "token_endpoint", "jwks_uri", "userinfo_endpoint")
        if metadata.get("issuer") != self.issuer or not all(_https_endpoint(metadata.get(key)) for key in endpoints):
            raise OAuthError(error="invalid_discovery")

    def stats_for_request(self, request: Request):
        token = request.cookies.get(MEMBER_COOKIE)
        if token and (member_id := self.storage.session_member(_digest(token))) is not None:
            return self.storage.stats_for(member_id)
        if request.url.path.startswith("/api/"):
            raise HTTPException(401, "Inicie sessão para continuar")
        raise HTTPException(303, headers={"Location": _LOGIN})

    def router(self, templates: Jinja2Templates) -> APIRouter:
        router = APIRouter(prefix="/auth")

        def login_page(request: Request, *, message: str = "", status_code: int = 200):
            return templates.TemplateResponse(request, "member_login.html", {"message": message, "sign_in_page": True},
                                              status_code=status_code, headers={"Referrer-Policy": "no-referrer"})

        @router.get("/login")
        def login(request: Request):
            return login_page(request)

        @router.get("/start")
        async def start(request: Request):
            request.session.clear()
            try:
                await self._check_provider()
                return await self.oauth.authorize_redirect(request, self.callback, ui_locales="pt-PT")
            except (OAuthError, httpx.HTTPError, ValueError):
                return login_page(request, message="Não foi possível iniciar sessão. Tente novamente.", status_code=503)

        @router.get("/callback")
        async def callback(request: Request):
            try:
                await self._check_provider()
                token = await self.oauth.authorize_access_token(request, leeway=30)
                claims = token.get("userinfo")  # Authlib sets this only after validating the ID token and nonce.
                if not claims or claims.get("iss") != self.issuer or not isinstance(claims.get("sub"), str) or not claims["sub"]:
                    raise OAuthError(error="invalid_identity")
                profile = await self.oauth.userinfo(token=token)
                if profile.get("sub") != claims["sub"]:
                    raise OAuthError(error="invalid_identity")
            except (OAuthError, httpx.HTTPError, ValueError):
                return login_page(request, message="Não foi possível confirmar a sua identidade. Tente novamente.", status_code=403)
            finally:
                request.session.clear()

            email = profile.get("email")
            verified_email = email if isinstance(email, str) and profile.get("email_verified") is True else None
            metadata = profile.get("public_metadata")
            marker = metadata.get("fpf_invitation") if isinstance(metadata, dict) else None
            invitation_id = int(marker) if isinstance(marker, str) and marker.isascii() and marker.isdecimal() and len(marker) < 19 else None
            session_token = secrets.token_urlsafe(32)
            if not await run_in_threadpool(
                self.storage.open_session, issuer=self.issuer, subject=claims["sub"], verified_email=verified_email,
                invitation_id=invitation_id, digest=_digest(session_token),
                expires_at=datetime.now(timezone.utc) + _SESSION_AGE,
            ):
                return login_page(request, message="Não tem acesso a esta aplicação. Contacte o responsável pelo clube.", status_code=403)

            if previous := request.cookies.get(MEMBER_COOKIE):
                await run_in_threadpool(self.storage.close_session, _digest(previous))
            response = RedirectResponse("/", status_code=303, headers={"Referrer-Policy": "no-referrer"})
            response.set_cookie(MEMBER_COOKIE, session_token, secure=True, httponly=True, samesite="lax",
                                max_age=int(_SESSION_AGE.total_seconds()))
            return response

        @router.post("/logout")
        def logout(request: Request):
            if token := request.cookies.get(MEMBER_COOKIE):
                self.storage.close_session(_digest(token))
            request.session.clear()
            response = RedirectResponse(_LOGIN, status_code=303)
            response.delete_cookie(MEMBER_COOKIE, secure=True, httponly=True, samesite="lax")
            return response

        return router
