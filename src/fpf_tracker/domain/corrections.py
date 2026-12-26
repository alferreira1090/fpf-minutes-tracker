"""Owner corrections of report events, applied to a ParsedMatch before the calculation.

A correction has an optional *target* (a copy of the report event it replaces) and an optional replacement
*event*. Targets are matched by content, never by position. Messages are shown to the owner (pt-PT).
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, replace

from .models import Event, MatchDataError, ParsedMatch, norm

CARD_TYPES = ("yellow", "red")
_CONTENT = ("type", "period", "base", "added", "in_name", "out_name", "scorer", "player", "running_score")


@dataclass(frozen=True)
class Correction:
    id: str
    target: Event | None
    event: Event | None

    def to_dict(self) -> dict:
        return {"id": self.id,
                "target": asdict(self.target) if self.target else None,
                "event": asdict(self.event) if self.event else None}

    @staticmethod
    def from_dict(data: dict) -> Correction:
        def event(d: dict | None) -> Event | None:
            if d is None:
                return None
            score = d["running_score"]
            return Event(**{**d, "running_score": tuple(score) if score else None})

        return Correction(data["id"], event(data["target"]), event(data["event"]))


def _content(ev: Event) -> tuple:
    return tuple(getattr(ev, f) for f in _CONTENT)


def fingerprint(parsed: ParsedMatch, side: str) -> str:
    """Hash of everything a correction depends on; the file's bytes may change without changing it."""
    content = [
        side, parsed.score,
        [(p.end_base, p.end_added) for p in parsed.periods],
        [[(x.number, x.name) for x in squad[s]] for squad in (parsed.starters, parsed.substitutes) for s in ("home", "away")],
        [_content(e) for e in parsed.events],
    ]
    return hashlib.sha256(json.dumps(content, ensure_ascii=False).encode()).hexdigest()


def build_event(kind: str, *, period: int | None = None, minute: int | None = None, added: int = 0,
                out_name: str | None = None, in_name: str | None = None, player: str | None = None) -> Event:
    """A replacement or added event as typed by the owner. `player` is the scorer or the carded player."""
    if kind not in ("substitution", "goal", *CARD_TYPES):
        raise MatchDataError("Tipo de evento desconhecido.")
    if minute is None:
        if kind in ("substitution", "red"):
            raise MatchDataError("Indique o minuto.")
        period, added = None, 0
    elif period not in (1, 2) or not 0 <= minute <= 150 or not 0 <= added <= 30:
        raise MatchDataError("Indique a parte e um minuto válidos.")
    ev = Event(period=period or 2, base=minute, added=added, type=kind, icon="", label="", corrected=True)
    if kind == "substitution":
        if not out_name:
            raise MatchDataError("Indique o jogador que saiu.")
        ev.out_name, ev.in_name = out_name, in_name or None
    elif kind == "goal":
        ev.scorer = player or None
    else:
        if not player:
            raise MatchDataError("Indique o jogador.")
        ev.player = player
    return ev


def _check_players(ev: Event, squad: list[str]) -> None:
    for name in (ev.in_name, ev.out_name, ev.scorer, ev.player):
        if name is None:
            continue
        count = squad.count(norm(name))
        if count == 0:
            raise MatchDataError(f"{name} não está na ficha do clube neste jogo.")
        if count > 1:
            raise MatchDataError(f"Há dois jogadores chamados {name} no plantel; não é possível escolher um.")


def claimed_events(events: list[Event], corrections: list[Correction]) -> set[int]:
    """Positions of the report events the corrections replace: the first unclaimed equal one for each target."""
    claimed: set[int] = set()
    for c in corrections:
        if c.target is not None:
            wanted = _content(c.target)
            found = next((i for i, e in enumerate(events) if i not in claimed and _content(e) == wanted), None)
            if found is not None:
                claimed.add(found)
    return claimed


def apply_corrections(parsed: ParsedMatch, side: str, corrections: list[Correction]) -> ParsedMatch:
    """Return a copy of `parsed` with the corrections made. Raises MatchDataError when one does not fit."""
    squad = [norm(p.name) for p in parsed.starters[side] + parsed.substitutes[side]]
    for c in corrections:
        if c.target is None and (c.event is None or (c.event.type == "goal" and not c.event.scorer)):
            raise MatchDataError("Indique o que aconteceu.")
        if c.target and c.event and _content(c.target) == _content(c.event):
            raise MatchDataError("Nada foi alterado em relação à ficha.")
        if c.target and c.event and c.target.after_match:
            raise MatchDataError("Um cartão mostrado depois do jogo só pode ser anulado.")
    claimed = claimed_events(parsed.events, corrections)
    if len(claimed) != sum(c.target is not None for c in corrections):
        raise MatchDataError("O evento da ficha já foi corrigido ou já não existe.")

    events = [e for i, e in enumerate(parsed.events) if i not in claimed]
    for c in corrections:
        if c.event is None:
            continue
        _check_players(c.event, squad)
        new = replace(c.event, corrected=True)
        position = len(events)
        if new.base is not None:
            stamp = (new.period, new.base + new.added)
            position = next((i + 1 for i in range(len(events) - 1, -1, -1)
                             if (b := events[i].base) is not None and (events[i].period, b + events[i].added) <= stamp), 0)
        events.insert(position, new)
    return replace(parsed, events=events)
