"""Owner-only correction forms of the match page. Never mounted on the members' application."""
from __future__ import annotations

from urllib.parse import quote

from fastapi import APIRouter, Form
from fastapi.responses import RedirectResponse

from ..domain.corrections import build_event, claimed_events
from ..domain.models import Event, MatchDataError, ParsedMatch, norm
from ..services.ingest import IngestService


def _when(ev: Event) -> str:
    if ev.after_match:
        return "depois do jogo"
    if ev.base is None:
        return "minuto desconhecido"
    return f"{ev.period}.ª parte, {ev.base}'" + (f" + {ev.added}'" if ev.added else "")


def _describe(ev: Event) -> str:
    if ev.type == "substitution":
        return f"Substituição: entra {ev.in_name or 'sem registo'}, sai {ev.out_name}"
    if ev.type == "goal":
        return f"Golo: {ev.scorer or 'nenhum jogador do clube'}"
    label = {"yellow": "Amarelo", "red": "Vermelho", "double_yellow": "Duplo amarelo"}[ev.type]
    return f"{label}: {ev.player}"


def _club_events(parsed: ParsedMatch, side: str, squad: set[str]) -> list[tuple[int, Event]]:
    """Report events that change the club's statistics, with their position in the report."""
    mine = 0 if side == "home" else 1
    other = "away" if side == "home" else "home"
    opponents = {norm(p.name) for p in parsed.starters[other] + parsed.substitutes[other]}
    score, out = (0, 0), []
    for i, ev in enumerate(parsed.events):
        if ev.type == "goal":
            if ev.running_score is None:
                continue
            scored = ev.running_score[mine] > score[mine]
            score = ev.running_score
            if scored:
                out.append((i, ev))
        elif ev.type in ("substitution", "yellow", "red", "double_yellow"):
            names = {norm(n) for n in (ev.in_name, ev.out_name, ev.player) if n}
            # A namesake in both squads is not enough on its own to make an event the club's.
            if names and (names <= squad or names & (squad - opponents)):
                out.append((i, ev))
    return out


def correction_view(review: dict, side: str) -> dict:
    parsed, corrections = review["parsed"], review["corrections"]
    players = parsed.starters[side] + parsed.substitutes[side]
    claimed = set() if review["held"] else claimed_events(parsed.events, corrections)
    return {
        "seen": review["fingerprint"],
        "held": review["held"],
        "players": [(p.number, p.name) for p in players],
        "events": [{"index": i, "type": ev.type, "when": _when(ev), "text": _describe(ev), "event": ev,
                    "corrected": i in claimed}
                   for i, ev in _club_events(parsed, side, {norm(p.name) for p in players})],
        "items": [{"id": c.id,
                   "before": f"{_describe(c.target)} ({_when(c.target)})" if c.target else None,
                   "after": f"{_describe(c.event)} ({_when(c.event)})" if c.event else None}
                  for c in corrections],
    }


def _number(value: str) -> int | None:
    value = value.strip()
    if not value:
        return None
    if not value.isdecimal():
        raise MatchDataError("Os minutos têm de ser números inteiros.")
    return int(value)


def match_corrections_router(ingest: IngestService) -> APIRouter:
    router = APIRouter(prefix="/matches/{match_id}/corrections")

    def back(match_id: int, action) -> RedirectResponse:
        try:
            action()
        except MatchDataError as exc:
            return RedirectResponse(f"/matches/{match_id}?error={quote(str(exc))}#correcoes", status_code=303)
        return RedirectResponse(f"/matches/{match_id}#correcoes", status_code=303)

    @router.post("")
    def add(match_id: int, seen: str = Form(...), kind: str = Form(...), target: str = Form(""),
            period: str = Form(""), minute: str = Form(""), added: str = Form(""), out_name: str = Form(""),
            in_name: str = Form(""), player: str = Form("")):
        def action():
            replaced = _number(target)
            event = None
            if kind == "goal" and replaced is not None:   # the service takes time and score from the report
                event = Event(period=1, base=0, added=0, type="goal", icon="", label="",
                              scorer=player or None, corrected=True)
            elif kind != "remove":
                event = build_event(kind, period=_number(period), minute=_number(minute), added=_number(added) or 0,
                                    out_name=out_name, in_name=in_name, player=player)
            ingest.add_correction(match_id, seen, replaced, event)

        return back(match_id, action)

    @router.post("/apply")
    def apply(match_id: int):
        return back(match_id, lambda: ingest.apply_held(match_id))

    @router.post("/discard")
    def discard(match_id: int):
        return back(match_id, lambda: ingest.discard_corrections(match_id))

    @router.post("/{correction_id}/delete")
    def delete(match_id: int, correction_id: str):
        return back(match_id, lambda: ingest.remove_correction(match_id, correction_id))

    return router
