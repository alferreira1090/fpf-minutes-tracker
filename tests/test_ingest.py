import pytest

from fpf_tracker.domain.corrections import build_event
from fpf_tracker.domain.models import MatchDataError
from fpf_tracker.services.ingest import IngestService
from fpf_tracker.storage.db import Database
from fpf_tracker.storage.sources import DirectoryReportStore
from tests.fpf_fixture import build_page, scenario_basic


@pytest.fixture
def env(tmp_path):
    db = Database(":memory:")
    return db, IngestService(db, DirectoryReportStore(tmp_path / "uploads")), db.get_or_create_club("Beta FC")


def test_import_then_reupload_replaces_instead_of_duplicating(env):
    db, sv, cid = env
    assert sv.import_file(cid, "J1.html", scenario_basic()).status == "imported"
    again = sv.import_file(cid, "J1-copy.html", scenario_basic())
    assert again.status == "updated" and len(db.matches(cid)) == 1
    assert len(db.participations(again.match_id)) == 17          # 11 starters + 6 bench, never doubled


def test_two_files_with_the_same_label_but_different_matches_are_two_matches(env):
    db, sv, cid = env
    sv.import_file(cid, "J2.html", scenario_basic(match_id="1", date="15/11/2026"))
    sv.import_file(cid, "J2.html", scenario_basic(match_id="2", date="22/11/2026"))
    assert len(db.matches(cid)) == 2


def test_side_is_detected_from_club_name_and_unknown_clubs_need_input(env):
    db, sv, cid = env
    other = db.get_or_create_club("Gama United")
    out = sv.import_file(other, "J1.html", scenario_basic())
    assert out.status == "needs_side" and out.home == "Alfa Clube" and out.away == "Beta FC"
    done = sv.resolve_side(other, out.sha, "J1.html", "away", remember_alias=True, league_label="Sub-16")
    assert done.status == "imported" and done.league == "Sub-16"
    assert db.matches(other)[0]["side"] == "away"
    # the remembered alias lets the next upload through without asking
    assert sv.import_file(other, "J1b.html", scenario_basic(match_id="5", date="01/12/2026")).status == "imported"


def test_bad_file_is_rejected_without_blocking_others(env):
    db, sv, cid = env
    bad = sv.import_file(cid, "x.html", b"<html>nope</html>")
    good = sv.import_file(cid, "ok.html", scenario_basic())
    assert bad.status == "rejected" and good.status == "imported"


def _corrected_env(env):
    """The basic scenario with one correction: Beta Dois leaves at 80' and Beta Reserva13 is already on."""
    db, sv, cid = env
    match_id = sv.import_file(cid, "J1.html", scenario_basic()).match_id
    view = sv.review(match_id)
    sv.add_correction(match_id, view["fingerprint"], None,
                      build_event("substitution", period=2, minute=80, out_name="Beta Dois", in_name="Beta Nunca"))
    return db, sv, cid, match_id


def _minutes(db, match_id):
    return {p["display_name"]: p["minutes"] for p in db.participations(match_id)}


def test_correction_survives_reupload_of_the_same_content_with_other_bytes(env):
    db, sv, cid, match_id = _corrected_env(env)
    assert (_minutes(db, match_id)["Beta Dois"], _minutes(db, match_id)["Beta Nunca"]) == (80, 13)
    again = sv.import_file(cid, "J1b.html", scenario_basic() + b"\n<!-- saved again -->")
    assert again.status == "updated" and "rever" not in again.message
    assert _minutes(db, match_id)["Beta Nunca"] == 13 and db.matches(cid)[0]["has_corrections"]


def test_correction_is_held_when_the_report_changes_then_applied_or_discarded(env):
    db, sv, cid, match_id = _corrected_env(env)
    changed = scenario_basic().replace(b"35&#39;", b"36&#39;")
    out = sv.import_file(cid, "J1.html", changed)
    assert "correções por rever" in out.message and _minutes(db, match_id)["Beta Nunca"] == 0
    assert "corrections_held" in {w["code"] for w in db.match(match_id)["warnings"]}
    view = sv.review(match_id)
    assert view["held"] and len(view["corrections"]) == 1
    with pytest.raises(MatchDataError, match="por rever"):
        sv.add_correction(match_id, view["fingerprint"], None, build_event("yellow", player="Beta Dois"))
    sv.apply_held(match_id)
    assert _minutes(db, match_id)["Beta Nunca"] == 13 and not sv.review(match_id)["held"]
    sv.import_file(cid, "J1.html", scenario_basic())
    sv.discard_corrections(match_id)
    assert not sv.review(match_id)["corrections"] and not db.matches(cid)[0]["has_corrections"]
    assert "corrections_held" not in {w["code"] for w in db.match(match_id)["warnings"]}


def test_held_correction_that_no_longer_fits_is_not_applied(env):
    db, sv, cid = env
    match_id = sv.import_file(cid, "J1.html", scenario_basic()).match_id
    view = sv.review(match_id)
    sv.add_correction(match_id, view["fingerprint"], 0, None)          # remove the first report event, a goal credit
    sv.import_file(cid, "J1.html", scenario_basic().replace(b"30&#39;", b"31&#39;"))
    with pytest.raises(MatchDataError, match="já"):
        sv.apply_held(match_id)
    view = sv.review(match_id)
    assert view["held"] and len(view["corrections"]) == 1
    sv.remove_correction(match_id, view["corrections"][0].id)
    assert not sv.review(match_id)["corrections"]


def test_rejected_correction_changes_nothing_and_stale_pages_are_refused(env):
    db, sv, cid, match_id = _corrected_env(env)
    before = (_minutes(db, match_id), sv.review(match_id)["corrections"])
    seen = sv.review(match_id)["fingerprint"]
    with pytest.raises(MatchDataError, match="não estava em campo"):
        sv.add_correction(match_id, seen, None, build_event("substitution", period=2, minute=85, out_name="Beta Dois"))
    with pytest.raises(MatchDataError, match="recarregue"):
        sv.add_correction(match_id, "old", None, build_event("yellow", player="Beta Dois"))
    assert (_minutes(db, match_id), sv.review(match_id)["corrections"]) == before


def test_duration_correction_keeps_event_corrections_and_can_be_rejected_by_them(env):
    db, sv, cid, match_id = _corrected_env(env)
    sv.correct_duration(match_id, 90, 0, 5)
    assert (_minutes(db, match_id)["Beta Dois"], _minutes(db, match_id)["Beta Nunca"]) == (80, 15)
    sv.clear_correction(match_id)
    with pytest.raises(MatchDataError):
        sv.correct_duration(match_id, 76, 0, 0)
    assert _minutes(db, match_id)["Beta Nunca"] == 13


def test_removing_a_correction_another_depends_on_is_rejected(env):
    db, sv, cid, match_id = _corrected_env(env)
    view = sv.review(match_id)
    sv.add_correction(match_id, view["fingerprint"], None,
                      build_event("substitution", period=2, minute=85, out_name="Beta Nunca"))
    first = sv.review(match_id)["corrections"][0]
    with pytest.raises(MatchDataError, match="Beta Nunca"):
        sv.remove_correction(match_id, first.id)
    assert len(sv.review(match_id)["corrections"]) == 2


def test_existing_database_gains_the_corrections_table_on_start(tmp_path):
    path = tmp_path / "fpf.sqlite3"
    old = Database(path)
    with old.connect() as c:
        c.execute("DROP TABLE match_corrections")
    sv = IngestService(Database(path), DirectoryReportStore(tmp_path / "uploads"))
    cid = sv.db.get_or_create_club("Beta FC")
    match_id = sv.import_file(cid, "J1.html", scenario_basic()).match_id
    assert sv.review(match_id)["corrections"] == []


def test_saved_page_photo_ids_join_live_ones_and_separate_namesakes(env):
    db, sv, cid = env

    def report(match_id, *players):
        return build_page(home="Beta FC", away="Alfa Clube", match_id=match_id, date=f"0{match_id}/11/2026",
                          home_starters=players, away_starters=[("1", "Alfa Um", 9)])

    sv.import_file(cid, "live.html", report("1", ("9", "Beta Nove", 2009)))
    sv.import_file(cid, "saved.html", report("2", ("9", "Beta Novo", "./J2_files/2009(1)"),
                                             ("10", "Beta Nove", "./J2_files/3009")))
    players = sorted((p["fpf_id"], p["display_name"]) for p in db.club_players(cid))
    assert players == [("2009", "Beta Novo"), ("3009", "Beta Nove")]


def test_call_up_evidence_is_kept_for_unused_substitutes(env):
    db, sv, cid = env
    m = sv.import_file(cid, "J1.html", scenario_basic()).match_id
    nunca = next(p for p in db.participations(m) if p["display_name"] == "Beta Nunca")
    assert nunca["status"] == "Suplente não utilizado" and nunca["minutes"] == 0


def test_duration_correction_rejects_impossible_and_changes_nothing(env):
    from fpf_tracker.domain.models import MatchDataError
    db, sv, cid = env
    m = sv.import_file(cid, "J1.html", scenario_basic()).match_id
    before = db.match(m)["actual_minutes"]
    with pytest.raises(MatchDataError):
        sv.correct_duration(m, 80, 0, 0)                          # goals at 83' / 87' cannot happen in 80 minutes
    assert db.match(m)["actual_minutes"] == before and db.match(m)["nominal"] == 90


def test_valid_correction_is_stored_survives_reupload_and_can_be_cleared(env):
    db, sv, cid = env
    page = build_page(home="Alfa", away="Beta FC", home_starters=[(str(i), f"A{i}", i) for i in range(1, 12)],
                      away_starters=[(str(i), f"B{i}", 100 + i) for i in range(1, 12)], second_end="90' + 3'")
    m = sv.import_file(cid, "J.html", page).match_id
    assert db.match(m)["nominal"] + db.match(m)["s2"] == 93
    sv.correct_duration(m, 80, 0, 0)
    got = db.match(m)
    assert (got["nominal"], got["s1"], got["s2"], got["pub_nominal"], got["pub_s2"]) == (80, 0, 0, 90, 3)
    assert got["actual_minutes"] == 11 * 80
    sv.import_file(cid, "J.html", page)                            # re-upload keeps the correction
    assert db.match(m)["nominal"] == 80
    sv.clear_correction(m)
    assert db.match(m)["actual_minutes"] == 11 * 93
