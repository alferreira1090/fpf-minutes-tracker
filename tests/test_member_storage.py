from datetime import datetime, timedelta, timezone
from importlib.resources import files

import psycopg
import pytest
from psycopg import sql
from psycopg.conninfo import make_conninfo
from psycopg.errors import InsufficientPrivilege

from .fpf_fixture import scenario_basic
from fpf_tracker.services.ingest import IngestService
from fpf_tracker.storage.members import MemberStorage
from fpf_tracker.storage.migrate import migrate
from fpf_tracker.storage.postgres import PostgresDatabase, PostgresReportStore


def _migrate_existing(owner_url, admin_role):
    with psycopg.connect(owner_url) as c:
        c.execute("CREATE TABLE fpf_schema_migrations (version text PRIMARY KEY)")
        root = files("fpf_tracker.storage") / "migrations"
        for name in ("001_baseline.sql", "002_uploads.sql"):
            c.execute(sql.SQL((root / name).read_text()), prepare=False)
            c.execute("INSERT INTO fpf_schema_migrations VALUES (%s)", (name,))
    db = PostgresDatabase(owner_url)
    cid = db.get_or_create_club("Beta FC")
    outcome = IngestService(db, PostgresReportStore()).import_file(cid, "synthetic.html", scenario_basic())
    assert outcome.status == "imported"
    return PostgresDatabase(make_conninfo(owner_url, user=admin_role)), cid, _match_rows(db)


def _match_rows(db):
    with db.connect() as c:   # raw rows: repository queries expect the newest schema
        return c.execute("SELECT * FROM public.matches ORDER BY id").fetchall()


def test_member_migration_preserves_existing_matches_and_limits_direct_sql(member_database):
    owner_url, admin_role, member_role = member_database
    admin_db, cid, matches = _migrate_existing(owner_url, admin_role)
    migrate(owner_url, admin_role, member_role=member_role)
    migrate(owner_url, admin_role, member_role=member_role)
    assert _match_rows(admin_db) == matches
    member_url = make_conninfo(owner_url, user=member_role)
    denied = [
        "SELECT data FROM public.reports", "SELECT * FROM public.identity_events",
        "SELECT * FROM public.upload_batches", "SELECT * FROM public.matches",
        "SELECT * FROM public.match_corrections",
        "UPDATE public.matches SET s2=5", "DELETE FROM fpf_member.club_grants",
        "UPDATE fpf_member.memberships SET status='active'", "SELECT * FROM fpf_member.sessions",
        "CREATE TABLE public.extra (id bigint)", "SET ROLE " + admin_role,
    ]
    for query in denied:
        with psycopg.connect(member_url) as c, pytest.raises(InsufficientPrivilege):
            c.execute(query)


def test_member_identity_binding_and_current_scope(member_urls):
    owner = MemberStorage(PostgresDatabase(member_urls[0]))
    member = MemberStorage(PostgresDatabase(member_urls[1]))
    club = owner.db.get_or_create_club("Beta FC")
    second = owner.db.get_or_create_club("Outro Clube")
    IngestService(owner.db, PostgresReportStore()).import_file(club, "synthetic.html", scenario_basic())
    expires = datetime.now(timezone.utc) + timedelta(days=1)
    issuer = "https://accounts.example"
    pending = owner.begin_invitation("MEMBER@example.org", [club], expires)
    assert pending is not None

    def connect(digest, *, subject="user_1", email: str | None = "member@example.org", invitation: int | None = pending):
        return member.open_session(issuer=issuer, subject=subject, verified_email=email, invitation_id=invitation,
                                   digest=digest, expires_at=expires)

    assert not connect("unsent")
    assert owner.mark_invitation_sent(pending, "inv_test")
    assert not connect("no-marker", invitation=None)
    assert not connect("no-verified-email", email=None)
    assert not connect("other-email", email="other@example.org")
    assert connect("accepted")
    assert not connect("cannot-rebind", subject="user_2")
    assert connect("same-identity", invitation=None, email=None)
    assert member.session_member("accepted") == pending
    stats = member.stats_for(pending)
    assert [row["id"] for row in stats.clubs()] == [club]
    assert stats.match_infos(club) == owner.db.match_infos(club)
    assert stats.metric_rows(club) == owner.db.metric_rows(club)
    assert stats.club(second) is None
    assert owner.replace_clubs(pending, [second])
    assert stats.match_infos(club) == []
    assert [row["id"] for row in stats.clubs()] == [second]
    assert owner.revoke(pending)
    assert member.session_member("accepted") is None
    assert member.session_member("same-identity") is None
    assert not connect("after-revoke")


def test_migration_rejects_reuse_of_admin_role(member_database):
    owner_url, admin_role, _ = member_database
    with pytest.raises(ValueError, match="must differ"):
        migrate(owner_url, admin_role, member_role=admin_role)
