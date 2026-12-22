"""Manage member access from the Vercel-authenticated admin deployment only."""
from datetime import datetime, timedelta, timezone
import re

import httpx
from fastapi import APIRouter, Form, HTTPException, Request
from starlette.responses import RedirectResponse
from starlette.templating import Jinja2Templates

from ..storage.members import MemberStorage

_INVITE_DAYS = 7
_API = "https://api.clerk.com/v1/invitations"
_PAGE = "/admin/members"
_PROVIDER_ID = re.compile(r"inv_[a-zA-Z0-9]+")
_EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


class InvitationError(Exception):
    """The provider did not confirm the requested operation."""


class ClerkInvitations:
    def __init__(self, secret: str):
        self._authorization = {"Authorization": f"Bearer {secret}"}

    def send(self, email: str, member_id: int) -> str:
        try:
            response = httpx.post(_API, headers=self._authorization, timeout=8, json={
                "email_address": email, "expires_in_days": _INVITE_DAYS,
                "public_metadata": {"fpf_invitation": str(member_id)},
            })
            response.raise_for_status()
            payload = response.json()
        except (httpx.HTTPError, ValueError):
            raise InvitationError from None
        identifier = payload.get("id") if isinstance(payload, dict) else None
        if not isinstance(identifier, str) or not _PROVIDER_ID.fullmatch(identifier):
            raise InvitationError
        return identifier

    def cancel(self, invitation_id: str) -> None:
        if not _PROVIDER_ID.fullmatch(invitation_id):
            raise InvitationError
        try:
            httpx.post(f"{_API}/{invitation_id}/revoke", headers=self._authorization, timeout=8).raise_for_status()
        except httpx.HTTPError:
            raise InvitationError from None


def member_admin_router(storage: MemberStorage, provider: ClerkInvitations, templates: Jinja2Templates) -> APIRouter:
    router = APIRouter(prefix=_PAGE)

    def render(request: Request, error: str = "", status_code: int = 200):
        return templates.TemplateResponse(request, "members_admin.html", {
            "members": storage.list_members(), "clubs": storage.db.clubs(), "error": error,
        }, status_code=status_code)

    @router.get("")
    def index(request: Request):
        return render(request)

    @router.post("")
    def invite(request: Request, email: str = Form(...), club_ids: list[int] | None = Form(None)):
        email = email.strip().lower()
        if len(email) > 254 or not _EMAIL.fullmatch(email) or not club_ids:
            return render(request, "Indique um e-mail válido e selecione pelo menos um clube.", 422)
        try:
            member_id = storage.begin_invitation(email, club_ids, datetime.now(timezone.utc) + timedelta(days=_INVITE_DAYS))
        except ValueError:
            return render(request, "Selecione apenas clubes existentes.", 422)
        if member_id is None:
            return render(request, "Já existe um convite ou acesso ativo para este e-mail.", 409)
        try:
            provider_id = provider.send(email, member_id)
        except InvitationError:
            storage.cancel_invitation(member_id)
            return render(request, "Não foi possível enviar o convite. O acesso não foi concedido.", 502)
        if not storage.mark_invitation_sent(member_id, provider_id):
            try:
                provider.cancel(provider_id)
            except InvitationError:
                return render(request, "O acesso não foi concedido, mas não foi possível anular o convite no serviço de autenticação.", 502)
            return render(request, "O convite já não estava disponível e foi cancelado.", 409)
        return RedirectResponse(_PAGE, status_code=303)

    @router.post("/{member_id}/cancel")
    def cancel(request: Request, member_id: int):
        if provider_id := storage.cancel_invitation(member_id):
            try:
                provider.cancel(provider_id)
            except InvitationError:
                return render(request, "O acesso foi bloqueado, mas não foi possível anular a ligação no serviço de autenticação.", 502)
        return RedirectResponse(_PAGE, status_code=303)

    @router.post("/{member_id}/clubs")
    def clubs(request: Request, member_id: int, club_ids: list[int] | None = Form(None)):
        try:
            changed = storage.replace_clubs(member_id, club_ids or [])
        except ValueError:
            return render(request, "Selecione apenas clubes existentes.", 422)
        if not changed:
            raise HTTPException(404, "Membro ativo não encontrado")
        return RedirectResponse(_PAGE, status_code=303)

    @router.post("/{member_id}/revoke")
    def revoke(member_id: int):
        if not storage.revoke(member_id):
            raise HTTPException(404, "Membro ativo não encontrado")
        return RedirectResponse(_PAGE, status_code=303)

    return router
