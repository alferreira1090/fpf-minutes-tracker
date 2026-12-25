"""Owner corrections applied before the calculation. Tracked club "Casa" is at home, T = 93 + 0."""
import pytest

from fpf_tracker.domain.corrections import Correction, apply_corrections, build_event, fingerprint
from fpf_tracker.domain.minutes import compute_match
from fpf_tracker.domain.models import MatchDataError
from fpf_tracker.domain.parser import parse_fpf_html
from tests.fpf_fixture import build_page

STARTERS = [(str(i), f"Casa S{i:02d}", 100 + i) for i in range(1, 12)]
BENCH = [(str(i), f"Casa B{i:02d}", 200 + i) for i in range(12, 17)]


def parsed(*, first=(), second=(), score="1 - 0", home_subs=BENCH, first_end="45'", second_end="90' + 3'"):
    return parse_fpf_html(build_page(
        home="Casa", away="Fora", score=score, first_events=first, second_events=second,
        first_end=first_end, second_end=second_end, home_starters=STARTERS, home_subs=home_subs,
        away_starters=[(str(i), f"Fora S{i:02d}", 300 + i) for i in range(1, 12)],
        away_subs=[("12", "Fora B12", 312)]))


def run(match, *items, override=None):
    corrections = [Correction(str(i), *item) for i, item in enumerate(items)]
    comp = compute_match(apply_corrections(match, "home", corrections), "home", override)
    return comp, {p.name: p for p in comp.players}


def codes(comp):
    return {w.code for w in comp.warnings}


def sub(out, in_=None, minute=60, period=2):
    return build_event("substitution", period=period, minute=minute, out_name=out, in_name=in_)


def test_changing_an_unfit_substitution_gives_the_minutes_and_removes_the_warning():
    match = parsed(second=[("sub", "65'", "Casa S02", "Casa S03")])   # a starter "comes on"
    assert "substitution_unmatched" in codes(compute_match(match, "home"))
    comp, p = run(match, (match.events[0], sub("Casa S03", "Casa B12", 65)))
    assert (p["Casa S03"].minutes, p["Casa B12"].minutes, p["Casa B12"].status) == (65, 28, "Suplente utilizado")
    assert "substitution_unmatched" not in codes(comp) and comp.reconciled


def test_unrecorded_substitute_leaves_the_difference_visible():
    comp, p = run(parsed(), (None, sub("Casa S03", minute=65)))
    assert p["Casa S03"].minutes == 65 and not comp.reconciled
    assert comp.expected_minutes - comp.actual_minutes == 28 and "minutes_mismatch" in codes(comp)


def test_removing_and_adding_substitutions():
    match = parsed(second=[("sub", "60'", "Casa B12", "Casa S02")])
    _, p = run(match, (match.events[0], None))
    assert (p["Casa S02"].minutes, p["Casa B12"].minutes) == (93, 0)
    _, p = run(match, (None, sub("Casa B12", "Casa B13", 80)))   # depends on the earlier report substitution
    assert (p["Casa B12"].minutes, p["Casa B13"].minutes) == (20, 13)


def test_corrected_half_time_substitution_follows_the_half_time_rule_without_asking():
    comp, p = run(parsed(first_end="45' + 2'"), (None, sub("Casa S02", "Casa B12", 45, period=1)))
    assert p["Casa S02"].minutes == 47 and "halftime_substitution_ambiguous" not in codes(comp)


def test_two_scrambled_substitutions_can_be_fixed_one_at_a_time():
    match = parsed(second=[("sub", "74'", "Casa S02", "Casa S03"), ("sub", "74'", "Casa B12", "Casa B13")])
    first = (match.events[0], sub("Casa S03", "Casa B12", 74))
    _, p = run(match, first)
    assert p["Casa B12"].minutes == 19
    comp, p = run(match, first, (match.events[1], sub("Casa S02", "Casa B13", 74)))
    assert (p["Casa S02"].minutes, p["Casa B13"].minutes) == (74, 19)
    assert comp.reconciled and "substitution_unmatched" not in codes(comp)


@pytest.mark.parametrize("event", [
    sub("Casa B12", "Casa B13"),           # outgoing player not on the pitch
    sub("Casa S02", "Casa S03"),           # incoming player not on the bench
    sub("Fora S02", "Casa B12"),           # not in the club's squad
    sub("Casa S02", "Casa B12", 30),       # second-half stamp inside the first half
    build_event("red", period=2, minute=120, player="Casa S02"),
])
def test_corrections_that_do_not_fit_are_rejected(event):
    with pytest.raises(MatchDataError):
        run(parsed(), (None, event))


def test_missing_goal_without_minute_is_credited_up_to_the_published_score():
    match = parsed(score="1 - 5")
    goal = build_event("goal", player="Casa S09")
    comp, p = run(match, (None, goal))
    assert p["Casa S09"].goals == 1 and comp.goals_for == 1 and "scorer_off_pitch" not in codes(comp)
    with pytest.raises(MatchDataError, match="1 golo"):
        run(match, (None, goal), (None, goal))


def test_report_goal_can_move_to_another_player_or_to_nobody_keeping_the_score():
    match = parsed(score="2 - 0", second=[("goal", "50'", "1 - 0", "Casa S09"), ("goal", "70'", "2 - 0", "Casa S10")])
    target = match.events[0]
    moved = build_event("goal", period=2, minute=50, player="Casa S02")
    moved.running_score = target.running_score
    comp, p = run(match, (target, moved))
    assert (p["Casa S09"].goals, p["Casa S02"].goals, p["Casa S10"].goals, comp.goals_for) == (0, 1, 1, 2)
    moved.scorer = None
    comp, p = run(match, (target, moved))
    assert sum(x.goals for x in p.values()) == 1 and comp.goals_for == 2 and "score_mismatch" not in codes(comp)


def test_corrected_goal_needs_the_scorer_on_the_pitch_at_a_known_minute():
    with pytest.raises(MatchDataError, match="não estava em campo"):
        run(parsed(), (None, build_event("goal", period=2, minute=60, player="Casa B12")))


def test_cards_can_be_added_and_removed():
    match = parsed(second=[("yellow", "50'", "Casa S02")])
    comp, p = run(match, (match.events[0], None), (None, build_event("yellow", player="Casa S03")),
                  (None, build_event("red", period=2, minute=60, player="Casa S04")))
    assert (p["Casa S02"].yellows, p["Casa S03"].yellows, p["Casa S04"].red, p["Casa S04"].minutes) == (0, 1, True, 60)
    assert comp.expected_minutes == 11 * 93 - 33 and comp.reconciled


def test_duplicate_squad_name_cannot_be_chosen():
    match = parsed(home_subs=BENCH + [("17", "Casa B12", 299)])
    with pytest.raises(MatchDataError, match="dois jogadores"):
        run(match, (None, sub("Casa S02", "Casa B12")))


def test_saving_a_report_event_unchanged_is_not_a_correction():
    match = parsed(second=[("sub", "60'", "Casa B12", "Casa S02")])
    with pytest.raises(MatchDataError, match="Nada foi alterado"):
        run(match, (match.events[0], sub("Casa S02", "Casa B12", 60)))


def test_same_target_cannot_be_corrected_twice_and_must_still_exist():
    match = parsed(second=[("yellow", "50'", "Casa S02")])
    with pytest.raises(MatchDataError, match="já"):
        run(match, (match.events[0], None), (match.events[0], None))


def test_duration_correction_cannot_leave_a_corrected_event_outside_the_match():
    with pytest.raises(MatchDataError, match="fora do jogo"):
        run(parsed(), (None, sub("Casa S02", "Casa B12", 85)), override={"nominal": 80, "s1": 0, "s2": 0})


def test_corrections_survive_serialisation_and_fingerprint_follows_content():
    page = dict(second=[("goal", "50'", "1 - 0", "Casa S09")])
    match = parsed(**page)
    stored = Correction("a", match.events[0], build_event("yellow", player="Casa S02"))
    assert Correction.from_dict(stored.to_dict()) == stored
    assert fingerprint(match, "home") == fingerprint(parsed(**page), "home")
    assert fingerprint(match, "home") != fingerprint(parsed(second=[("goal", "51'", "1 - 0", "Casa S09")]), "home")
    assert fingerprint(match, "home") != fingerprint(match, "away")
