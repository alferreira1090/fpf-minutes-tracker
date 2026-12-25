from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from psycopg.errors import InsufficientPrivilege

from fpf_tracker.domain.corrections import build_event
from fpf_tracker.services.ingest import IngestService
from fpf_tracker.storage.postgres import PostgresDatabase, PostgresReportStore
from fpf_tracker.web.app import create_app
from tests.fpf_fixture import scenario_basic


def backend(url):
    db = PostgresDatabase(url)
    return db, IngestService(db, PostgresReportStore())


def test_original_report_and_facts_survive_new_instances(postgres_url):
    db, ingest = backend(postgres_url)
    club = db.get_or_create_club("Gama United")
    other = db.get_or_create_club("Outro Clube")
    page = scenario_basic()
    pending = ingest.import_file(club, "J1.html", page, "Sub-16")
    assert pending.status == "needs_side" and pending.sha is not None

    db, ingest = backend(postgres_url)
    wrong_club = ingest.resolve_side(other, pending.sha, "J1.html", "away", False, "Sub-16")
    assert wrong_club.status == "rejected" and db.matches(other) == []
    imported = ingest.resolve_side(club, pending.sha, "J1.html", "away", True, "Sub-16")
    assert imported.status == "imported" and imported.match_id is not None
    match_id = imported.match_id

    with TestClient(create_app(db=db, sources=PostgresReportStore())) as client:
        assert "1023" in client.get(f"/matches/{match_id}").text
        summary = client.get(f"/api/clubs/{club}/summary").json()
        assert sum(p["minutes"] for p in summary["players"]) == 1023
        assert client.get(f"/clubs/{club}/identity").status_code == 200
    _, ingest = backend(postgres_url)
    ingest.correct_duration(match_id, 90, 0, 5)
    corrected = db.match(match_id)
    assert corrected is not None and corrected["actual_minutes"] == 1045
    _, ingest = backend(postgres_url)
    ingest.clear_correction(match_id)
    cleared = db.match(match_id)
    assert cleared is not None
    assert cleared["actual_minutes"] == 1023 and cleared["source_sha256"] == pending.sha
    assert ingest.import_file(club, "J2.html", scenario_basic(match_id="2", date="22/11/2026")).status == "imported"


def test_overlapping_uploads_preserve_one_complete_corrected_match(postgres_url):
    db, ingest = backend(postgres_url)
    club = db.get_or_create_club("Beta FC")

    def upload_twice():
        start = Barrier(2, timeout=5)

        def upload(filename):
            _, concurrent_ingest = backend(postgres_url)
            start.wait()
            return concurrent_ingest.import_file(club, filename, scenario_basic())

        with ThreadPoolExecutor(max_workers=2) as pool:
            return list(pool.map(upload, ["J1.html", "J1-copy.html"]))

    first = upload_twice()
    assert {out.status for out in first} == {"imported", "updated"}
    match_id = first[0].match_id
    assert match_id is not None
    ingest.correct_duration(match_id, 90, 0, 5)
    replacements = upload_twice()
    assert {(out.status, out.match_id) for out in replacements} == {("updated", match_id)}
    matches = db.matches(club)
    assert [(m["id"], m["actual_minutes"], m["s2"]) for m in matches] == [(match_id, 1045, 5)]
    parts = db.participations(match_id)
    assert len(parts) == len({row["player_id"] for row in parts}) == 17
    assert sum(row["minutes"] for row in parts) == 1045
    with db.connect() as c:
        audits = c.execute("SELECT player_id, action FROM identity_events WHERE match_id = ?", (match_id,)).fetchall()
    assert len(audits) == len({(row["player_id"], row["action"]) for row in audits})


def test_event_corrections_persist_hold_and_apply(postgres_url):
    db, ingest = backend(postgres_url)
    club = db.get_or_create_club("Beta FC")
    match_id = ingest.import_file(club, "J1.html", scenario_basic()).match_id
    assert match_id is not None
    seen = ingest.review(match_id)["fingerprint"]
    ingest.add_correction(match_id, seen, None,
                          build_event("substitution", period=2, minute=80, out_name="Beta Dois", in_name="Beta Nunca"))

    def bench():
        return {p["display_name"]: p["minutes"] for p in db.participations(match_id)}["Beta Nunca"]

    db, ingest = backend(postgres_url)
    assert bench() == 13 and db.matches(club)[0]["has_corrections"]
    out = ingest.import_file(club, "J1.html", scenario_basic().replace(b"35&#39;", b"36&#39;"))
    assert "rever" in out.message and bench() == 0
    ingest.apply_held(match_id)
    assert bench() == 13
    ingest.discard_corrections(match_id)
    assert bench() == 0 and not db.matches(club)[0]["has_corrections"]


def test_migration_state_is_not_exposed_to_runtime_role(postgres_url):
    db, _ = backend(postgres_url)
    assert db.clubs() == []
    with pytest.raises(InsufficientPrivilege), db.connect() as c:
        c.execute("SELECT version FROM fpf_schema_migrations")
    with pytest.raises(InsufficientPrivilege), db.connect() as c:
        c.execute("CREATE TABLE should_not_exist (id integer)")
