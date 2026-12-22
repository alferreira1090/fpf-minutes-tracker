from base64 import urlsafe_b64encode
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from time import time
from urllib.parse import parse_qs, urlencode, urlsplit

import httpx
import pytest
from authlib.integrations.starlette_client import OAuth
from joserfc import jwt
from joserfc.jwk import RSAKey
from starlette.testclient import TestClient

from fpf_tracker.storage.members import MemberStorage
from fpf_tracker.storage.postgres import PostgresDatabase
from fpf_tracker.web.member_sessions import MEMBER_COOKIE, OIDC_COOKIE
from .test_member_web import ISSUER, MEMBER_ORIGIN, member_app


@pytest.fixture
def oidc_provider(monkeypatch):
    key = RSAKey.generate_key(2048, {"kid": "test-key"}, private=True)
    identity = {"issuer": ISSUER, "audience": "test-client", "subject": "user_1", "nonce": "", "verifier": "",
                "email": "member@example.org", "verified": True, "marker": None, "profile_sub": "user_1", "exchanges": 0}

    def reply(request):
        path = request.url.path
        assert request.url.host == urlsplit(ISSUER).hostname
        if path == "/.well-known/openid-configuration":
            return httpx.Response(200, json={
                "issuer": ISSUER, "authorization_endpoint": ISSUER + "/oauth/authorize",
                "token_endpoint": ISSUER + "/oauth/token", "jwks_uri": ISSUER + "/jwks",
                "userinfo_endpoint": ISSUER + "/oauth/userinfo", "id_token_signing_alg_values_supported": ["RS256"],
            })
        if path == "/jwks":
            return httpx.Response(200, json={"keys": [key.as_dict(private=False)]})
        if path == "/oauth/token":
            identity["exchanges"] += 1
            fields = parse_qs(request.content.decode())
            assert fields["redirect_uri"] == [MEMBER_ORIGIN + "/auth/callback"]
            assert fields["code"] == ["test-code"] and len(fields["code_verifier"][0]) >= 43
            challenge = urlsafe_b64encode(sha256(fields["code_verifier"][0].encode()).digest()).decode().rstrip("=")
            assert challenge == identity["verifier"]
            id_token = jwt.encode({"alg": "RS256", "kid": "test-key"}, {
                "iss": identity["issuer"], "aud": identity["audience"], "sub": identity["subject"],
                "nonce": identity["nonce"], "iat": int(time()), "exp": int(time()) + 60,
            }, key)
            return httpx.Response(200, json={"id_token": id_token, "access_token": "verified-at-provider", "token_type": "Bearer"})
        assert path == "/oauth/userinfo" and request.headers["authorization"] == "Bearer verified-at-provider"
        return httpx.Response(200, json={"sub": identity["profile_sub"], "email": identity["email"],
                                         "email_verified": identity["verified"], "public_metadata": {"fpf_invitation": identity["marker"]}})

    register = OAuth.register

    def register_transport(self, name, **kwargs):
        kwargs["client_kwargs"]["transport"] = httpx.MockTransport(reply)
        return register(self, name, **kwargs)

    monkeypatch.setattr(OAuth, "register", register_transport)
    return identity


def _authorization(client, identity):
    start = client.get("/auth/start?next=https://not-our-site.example")
    assert start.status_code == 302
    url = urlsplit(start.headers["location"])
    assert url.hostname == urlsplit(ISSUER).hostname
    args = parse_qs(url.query)
    assert args["redirect_uri"] == [MEMBER_ORIGIN + "/auth/callback"]
    assert args["code_challenge_method"] == ["S256"]
    assert OIDC_COOKIE in start.cookies
    identity["nonce"], identity["verifier"] = args["nonce"][0], args["code_challenge"][0]
    return "/auth/callback?" + urlencode({"code": "test-code", "state": args["state"][0]})


def _issued(owner, identity):
    cid = owner.db.get_or_create_club("Teste FC")
    mid = owner.begin_invitation("member@example.org", [cid], datetime.now(timezone.utc) + timedelta(days=1))
    assert mid is not None and owner.mark_invitation_sent(mid, "inv_test")
    identity["marker"] = str(mid)
    return mid, cid


def test_member_login_logout_and_revocation(monkeypatch, member_urls, oidc_provider):
    owner = MemberStorage(PostgresDatabase(member_urls[0]))
    mid, cid = _issued(owner, oidc_provider)
    with TestClient(member_app(monkeypatch, member_urls[1]), base_url=MEMBER_ORIGIN, follow_redirects=False) as client:
        bad = client.get("/auth/callback?code=test-code&state=unknown")
        assert bad.status_code == 403 and oidc_provider["exchanges"] == 0
        callback = _authorization(client, oidc_provider)
        logged_in = client.get(callback)
        assert logged_in.status_code == 303 and logged_in.headers["location"] == "/"
        cookie = next(value for value in logged_in.headers.get_list("set-cookie") if value.startswith(MEMBER_COOKIE))
        assert "HttpOnly" in cookie and "Secure" in cookie and "SameSite=lax" in cookie and "Domain=" not in cookie
        previous = client.cookies.get(MEMBER_COOKIE)
        assert [club["id"] for club in client.get("/api/clubs").json()] == [cid]
        assert client.get(callback).status_code == 403 and oidc_provider["exchanges"] == 1
        assert client.post("/auth/logout", headers={"Origin": "https://elsewhere.example"}).status_code == 403
        assert client.post("/auth/logout", headers={"Origin": MEMBER_ORIGIN}).status_code == 303
        assert client.get("/api/clubs", headers={"Cookie": f"{MEMBER_COOKIE}={previous}"}).status_code == 401
        # Password recovery at the provider retains the same subject without needing the invitation a second time.
        oidc_provider["marker"] = None
        assert client.get(_authorization(client, oidc_provider)).status_code == 303
        assert client.get("/api/clubs").status_code == 200
        assert owner.revoke(mid)
        assert client.get("/api/clubs").status_code == 401
        assert client.get(_authorization(client, oidc_provider)).status_code == 403


@pytest.mark.parametrize("case", ["expired", "cancelled", "other-email", "unverified", "no-invite", "other-issuer", "other-audience", "other-subject", "wrong-nonce"])
def test_bad_callback_cannot_open_a_session(case, monkeypatch, member_urls, oidc_provider):
    owner = MemberStorage(PostgresDatabase(member_urls[0]))
    mid, _ = _issued(owner, oidc_provider)
    if case == "expired":
        with owner.db.connect() as c:
            c.execute("UPDATE fpf_member.memberships SET expires_at=now() WHERE id=?", (mid,))
    elif case == "cancelled":
        assert owner.cancel_invitation(mid) == "inv_test"
    else:
        fields = {
            "other-email": ("email", "unknown@example.org"), "unverified": ("verified", False),
            "no-invite": ("marker", None), "other-issuer": ("issuer", "https://prod.example.org"),
            "other-audience": ("audience", "other-project"), "other-subject": ("profile_sub", "user_2"),
        }
        if case in fields:
            field, value = fields[case]
            oidc_provider[field] = value
    with TestClient(member_app(monkeypatch, member_urls[1]), base_url=MEMBER_ORIGIN, follow_redirects=False) as client:
        callback = _authorization(client, oidc_provider)
        if case == "wrong-nonce":
            oidc_provider["nonce"] = "incorrect"
        failed = client.get(callback)
        assert failed.status_code == 403 and MEMBER_COOKIE not in failed.cookies, failed.text
        assert client.get("/api/clubs").status_code == 401
