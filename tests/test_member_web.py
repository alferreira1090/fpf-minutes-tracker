from datetime import datetime, timedelta, timezone
from hashlib import sha256

import pytest
from psycopg.errors import InsufficientPrivilege
from starlette.testclient import TestClient

from .fpf_fixture import scenario_basic
from fpf_tracker.services.ingest import IngestService
from fpf_tracker.storage.members import MemberStorage
from fpf_tracker.storage.postgres import PostgresDatabase, PostgresReportStore
from fpf_tracker.web.app import create_app
from fpf_tracker.web.hosted import create_hosted_app
from fpf_tracker.web.member_sessions import MEMBER_COOKIE

MEMBER_ORIGIN = "https://members.example.org"
GENERATED_ORIGIN = "https://generated.vercel.app"
ISSUER = "https://accounts.example.org"


def member_app(monkeypatch, url):
    for key, value in {
        "FPF_HOSTED_SURFACE": "member", "FPF_DATABASE_URL": url,
        "FPF_ALLOWED_ORIGINS": MEMBER_ORIGIN, "FPF_MEMBER_ORIGIN": MEMBER_ORIGIN,
        "FPF_MEMBER_OIDC_ISSUER": ISSUER, "FPF_MEMBER_OIDC_CLIENT_ID": "test-client",
        "FPF_MEMBER_OIDC_CLIENT_SECRET": "test-secret", "FPF_MEMBER_SESSION_KEY": "s" * 32,
        "VERCEL_URL": "generated.vercel.app",
    }.items():
        monkeypatch.setenv(key, value)
    monkeypatch.delenv("FPF_CLERK_ADMIN_SECRET", raising=False)
    return create_hosted_app()


def seed_member(owner, runtime, club, token):
    expires = datetime.now(timezone.utc) + timedelta(days=1)
    email = f"{token}@example.org"
    member = owner.begin_invitation(email, [club], expires)
    assert member is not None and owner.mark_invitation_sent(member, f"inv_{token}")
    assert runtime.open_session(issuer=ISSUER, subject=f"user_{token}", verified_email=email, invitation_id=member,
                                digest=sha256(token.encode()).hexdigest(), expires_at=expires)
    return member


def test_member_application_has_no_correction_routes():
    from fpf_tracker.web.app import create_member_app

    with TestClient(create_member_app(lambda request: None)) as client:
        assert client.get("/matches/1").status_code == 404
        for path in ("", "/apply", "/discard", "/abc/delete"):
            assert client.post(f"/matches/1/corrections{path}", data={}).status_code == 404


def test_member_dashboard_matches_owner_without_exposing_other_clubs(monkeypatch, member_urls):
    admin_db, member_db = map(PostgresDatabase, member_urls)
    owner, runtime = MemberStorage(admin_db), MemberStorage(member_db)
    club = admin_db.get_or_create_club("Beta FC")
    other = admin_db.get_or_create_club("Alfa Clube")
    sources = PostgresReportStore()
    ingest = IngestService(admin_db, sources)
    first = ingest.import_file(club, "first.html", scenario_basic(), league_label="Sub-16")
    assert first.status == "imported"
    assert ingest.import_file(other, "second.html", scenario_basic(match_id="2"), league_label="Sub-16").status == "imported"
    first_member = seed_member(owner, runtime, club, "one")
    seed_member(owner, runtime, other, "two")
    app = member_app(monkeypatch, member_urls[1])
    with (TestClient(app, base_url=MEMBER_ORIGIN, follow_redirects=False) as one,
          TestClient(app, base_url=MEMBER_ORIGIN, follow_redirects=False) as two,
          TestClient(create_app(db=admin_db, sources=sources, hosted=True)) as admin):
        assert one.get("/").headers["location"] == "/auth/login"
        assert one.get("/api/clubs").status_code == 401
        one.cookies.set(MEMBER_COOKIE, "one")
        two.cookies.set(MEMBER_COOKIE, "two")
        assert [row["id"] for row in one.get("/api/clubs").json()] == [club]
        assert [row["id"] for row in two.get("/api/clubs").json()] == [other]
        assert "Alfa Clube" not in one.get("/").text and "Beta FC" not in two.get("/").text
        for suffix in ("", "/global", "/league?name=Sub-16"):
            page = one.get(f"/clubs/{club}{suffix}")
            assert page.status_code == 200 and page.headers["cache-control"] == "private, no-store"
            assert "/upload" not in page.text and "/identity" not in page.text and "/matches/" not in page.text
            assert two.get(f"/clubs/{club}{suffix}").json() == two.get(f"/clubs/99999{suffix}").json()
            assert two.get(f"/clubs/{club}{suffix}").status_code == 404
        for suffix in ("summary", "league?name=Sub-16", "indicators?league=Sub-16"):
            uri = f"/api/clubs/{club}/{suffix}"
            assert one.get(uri).json() == admin.get(uri).json()
            assert one.get(f"/api/clubs/{other}/{suffix}").json() == one.get(f"/api/clubs/99999/{suffix}").json()
        for path in (f"/clubs/{club}/identity", f"/clubs/{club}/matches", "/matches/1", "/admin/members"):
            assert one.get(path).status_code == 404
        for method, path in (("POST", "/clubs"), ("POST", f"/clubs/{club}/resolve"),
                             ("POST", f"/clubs/{club}/upload/batches"), ("PUT", f"/clubs/{club}/upload/batches/1/files/1/chunks/0"),
                             ("POST", "/matches/1/duration"), ("POST", "/matches/1/duration/clear")):
            assert one.request(method, path, headers={"Origin": MEMBER_ORIGIN}).status_code == 404
        # The previously deployed members' code still calls the old functions, so they must keep answering.
        with member_db.connect() as c:
            assert c.execute("SELECT * FROM fpf_member.metric_rows(?, ?, ?)", (first_member, club, None)).fetchall()
            assert c.execute("SELECT * FROM fpf_member.match_infos(?, ?, ?)", (first_member, club, None)).fetchall()
        # The new ones are not executable by everyone: the admin role was never granted them.
        for function in ("metric_rows_v2", "match_infos_v2"):
            with pytest.raises(InsufficientPrivilege), admin_db.connect() as c:
                c.execute(f"SELECT * FROM fpf_member.{function}(?, ?, ?)", (first_member, club, None))
        ingest.correct_duration(admin_db.matches(club)[0]["id"], 90, 0, 5)
        stats = one.get(f"/api/clubs/{club}/summary").json()
        assert sum(p["minutes"] for p in stats["players"]) == 1045
        assert owner.replace_clubs(first_member, [other])
        assert one.get(f"/api/clubs/{club}/summary").status_code == 404
        assert [row["id"] for row in one.get("/api/clubs").json()] == [other]
        assert owner.revoke(first_member)
        assert one.get("/api/clubs").status_code == 401


def test_generated_url_redirect_drops_query_and_never_uses_forwarded_hosts(monkeypatch, member_urls):
    with TestClient(member_app(monkeypatch, member_urls[1]), base_url=GENERATED_ORIGIN, follow_redirects=False) as client:
        redirected = client.get("/auth/callback?code=secret&state=value", headers={"X-Forwarded-Host": "other.example.org"})
        assert redirected.status_code == 303 and redirected.headers["location"] == MEMBER_ORIGIN + "/"
        assert redirected.headers["cache-control"] == "private, no-store"
        assert client.get("https://other.example.org/api/clubs").status_code == 404
        assert client.post("/auth/logout", headers={"Origin": GENERATED_ORIGIN}).status_code == 404
