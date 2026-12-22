from datetime import datetime, timedelta, timezone

import httpx
from starlette.testclient import TestClient

from fpf_tracker.storage.members import MemberStorage
from fpf_tracker.storage.postgres import PostgresDatabase
from fpf_tracker.web.hosted import create_hosted_app
from fpf_tracker.web import member_admin

ADMIN = "https://admin.example.org"
PAGE = "/admin/members"


def _admin(monkeypatch, url, provider):
    monkeypatch.setenv("FPF_HOSTED_SURFACE", "admin")
    monkeypatch.setenv("FPF_DATABASE_URL", url)
    monkeypatch.setenv("FPF_ALLOWED_ORIGINS", ADMIN)
    monkeypatch.setenv("FPF_CLERK_ADMIN_SECRET", "test-admin-secret")
    monkeypatch.setattr(member_admin, "httpx", provider)
    return TestClient(create_hosted_app(), base_url=ADMIN, follow_redirects=False)


class Provider:
    HTTPError = httpx.HTTPError

    def __init__(self):
        self.send_status = 200
        self.cancel_status = 200
        self.requests = []

    def post(self, url, *, headers, timeout, json=None):
        assert headers == {"Authorization": "Bearer test-admin-secret"} and timeout > 0
        request = httpx.Request("POST", url)
        self.requests.append((url, json))
        status = self.send_status if json is not None else self.cancel_status
        return httpx.Response(status, json={"id": "inv_Test", "secret": "do not display"}, request=request)


def test_invite_requires_valid_clubs_and_cancels_locally_on_provider_error(monkeypatch, member_urls):
    db = PostgresDatabase(member_urls[0])
    owner = MemberStorage(db)
    club = db.get_or_create_club("Teste FC")
    provider = Provider()
    owner_headers = {"Origin": ADMIN}
    data = {"email": "member@example.org", "club_ids": club}
    with _admin(monkeypatch, member_urls[0], provider) as client:
        assert "Gerir membros" in client.get("/").text
        assert client.post(PAGE, data=data, headers={"Origin": "https://members.example.org"}).status_code == 403
        assert client.post(PAGE, data={"email": data["email"]}, headers=owner_headers).status_code == 422
        assert client.post(PAGE, data={**data, "club_ids": 900}, headers=owner_headers).status_code == 422
        assert provider.requests == [] and owner.list_members() == []
        provider.send_status = 503
        failed = client.post(PAGE, data=data, headers=owner_headers)
        assert failed.status_code == 502 and "O acesso não foi concedido" in failed.text
        assert "do not display" not in failed.text and "test-admin-secret" not in failed.text
        assert owner.list_members()[0]["status"] == "cancelled"
        provider.send_status = 200
        assert client.post(PAGE, data=data, headers=owner_headers).status_code == 303
        pending = owner.list_members()[0]
        assert pending["status"] == "pending" and pending["club_ids"] == [club]
        assert provider.requests[-1][1]["public_metadata"] == {"fpf_invitation": str(pending["id"])}
        assert client.post(PAGE, data=data, headers=owner_headers).status_code == 409
        provider.cancel_status = 503
        failed = client.post(f"{PAGE}/{pending['id']}/cancel", headers=owner_headers)
        assert failed.status_code == 502 and "O acesso foi bloqueado" in failed.text
        assert owner.list_members()[0]["status"] == "cancelled"


def test_owner_changes_active_grants_and_revokes_without_provider(monkeypatch, member_urls):
    db = PostgresDatabase(member_urls[0])
    owner, runtime = MemberStorage(db), MemberStorage(PostgresDatabase(member_urls[1]))
    club = db.get_or_create_club("Teste FC")
    second = db.get_or_create_club("Outro FC")
    expires = datetime.now(timezone.utc) + timedelta(days=1)
    invited = owner.begin_invitation("member@example.org", [club], expires)
    assert invited is not None and owner.mark_invitation_sent(invited, "inv_existing")
    assert runtime.open_session(issuer="https://accounts.example", subject="user_1", verified_email="member@example.org",
                                invitation_id=invited, digest="session", expires_at=expires)
    provider = Provider()
    provider.send_status = provider.cancel_status = 503
    headers = {"Origin": ADMIN}
    with _admin(monkeypatch, member_urls[0], provider) as client:
        assert client.post(f"{PAGE}/{invited}/clubs", headers=headers, data={"club_ids": second}).status_code == 303
        assert [r["id"] for r in runtime.stats_for(invited).clubs()] == [second]
        assert client.post(f"{PAGE}/{invited}/clubs", headers=headers).status_code == 303
        assert runtime.stats_for(invited).clubs() == []
        assert client.post(f"{PAGE}/{invited}/revoke", headers=headers).status_code == 303
        assert runtime.session_member("session") is None
        assert provider.requests == []
