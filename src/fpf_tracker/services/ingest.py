"""Orchestrates parse -> compute -> identity -> store for one uploaded FPF page."""
from __future__ import annotations

import hashlib
import json
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from uuid import uuid4

from ..domain.corrections import Correction, apply_corrections, fingerprint
from ..domain.minutes import MatchComputation, compute_match
from ..domain.models import Event, MatchDataError, ParsedMatch, Warn, norm
from ..domain.parser import parse_fpf_html
from ..storage.db import Database
from ..storage.sources import ReportStore


HELD = "corrections_held"


def _compute(parsed: ParsedMatch, side: str, override: dict | None,
             stored: tuple[str, list[Correction]] | None) -> MatchComputation:
    """The one calculation: corrections apply only to the report content they were made against."""
    if stored is None:
        return compute_match(parsed, side, override)
    made_for, items = stored
    if made_for == fingerprint(parsed, side):
        return compute_match(apply_corrections(parsed, side, items), side, override)
    comp = compute_match(parsed, side, override)
    comp.warnings.append(Warn(HELD, f"{len(items)} correction(s) were made for a different version of the report "
                                    "and are not applied. Review them."))
    return comp


@dataclass
class Outcome:
    filename: str
    status: str                     # imported | updated | needs_side | rejected
    message: str = ""
    match_id: int | None = None
    sha: str | None = None
    warnings: int = 0
    home: str = ""
    away: str = ""
    league: str | None = None


class IngestService:
    def __init__(self, db: Database, sources: ReportStore):
        self.db = db
        self.sources = sources

    def import_file(self, club_id: int, filename: str, data: bytes, league_label: str | None = None,
                    side: str | None = None, remember_alias: bool = False, *, connection=None) -> Outcome:
        sha = hashlib.sha256(data).hexdigest()
        try:
            parsed = parse_fpf_html(data, filename)
            with self.db.match_write(club_id, connection) as c:
                chosen = side
                if chosen is None:
                    names = self.db.club_names(club_id, c)
                    in_home, in_away = norm(parsed.home) in names, norm(parsed.away) in names
                    if in_home != in_away:
                        chosen = "home" if in_home else "away"
                if chosen is None:
                    self.sources.save_pending(club_id, sha, data, c)
                    return Outcome(filename, "needs_side",
                                   "Não foi possível saber qual das equipas é o clube. Escolha o lado.",
                                   sha=sha, home=parsed.home, away=parsed.away, league=league_label)
                return self._store(c, club_id, parsed, chosen, data, sha, league_label, remember_alias)
        except MatchDataError as exc:
            return Outcome(filename, "rejected", str(exc), sha=sha)

    def resolve_side(self, club_id: int, sha: str, filename: str, side: str, remember_alias: bool,
                     league_label: str | None) -> Outcome:
        try:
            with self.db.match_write(club_id) as c:
                data = self.sources.read_pending(club_id, sha, c)
                if data is None or hashlib.sha256(data).hexdigest() != sha:
                    return Outcome(filename, "rejected", "Ficheiro original não encontrado; carregue-o novamente.", sha=sha)
                parsed = parse_fpf_html(data, filename)
                return self._store(c, club_id, parsed, side, data, sha, league_label, remember_alias)
        except MatchDataError as exc:
            return Outcome(filename, "rejected", str(exc), sha=sha)

    def correct_duration(self, match_id: int, nominal: int | None, s1: int | None, s2: int | None) -> MatchComputation:
        return self._correct(match_id, {"nominal": nominal, "s1": s1, "s2": s2})

    def clear_correction(self, match_id: int) -> MatchComputation:
        return self._correct(match_id, None)

    def _correct(self, match_id: int, override: dict | None) -> MatchComputation:
        with self._stored_match(match_id) as (c, m, parsed, stored):
            return self._rewrite(c, m, parsed, override, stored)

    # ---- event corrections -----------------------------------------------------------------
    def review(self, match_id: int) -> dict:
        """What the owner's match page needs: the report's events, the club squad and the corrections."""
        with self.db.connect() as c:
            m = self.db.match(match_id, c)
            if m is None:
                raise MatchDataError("Jogo não encontrado.")
            parsed = parse_fpf_html(self.sources.read(m["source_path"], c), m["source_name"])
            stored = self._corrections(c, match_id)
        now = fingerprint(parsed, m["side"])
        return {"parsed": parsed, "fingerprint": now, "corrections": stored[1] if stored else [],
                "held": bool(stored) and stored[0] != now}

    def add_correction(self, match_id: int, seen: str, target: int | None, event: Event | None) -> None:
        """`target` indexes the report events of the version identified by `seen`, the page the owner used."""
        with self._stored_match(match_id) as (c, m, parsed, stored):
            now = fingerprint(parsed, m["side"])
            if seen != now:
                raise MatchDataError("A ficha mudou entretanto; recarregue a página.")
            if stored and stored[0] != now:
                raise MatchDataError("Há correções por rever; aplique-as ou descarte-as primeiro.")
            if target is not None and not 0 <= target < len(parsed.events):
                raise MatchDataError("Evento da ficha desconhecido.")
            replaced = None if target is None else parsed.events[target]
            if event is not None and event.type == "goal" and replaced is not None:
                # Changing a report goal changes only who scored it.
                event.period, event.base, event.added = replaced.period, replaced.base, replaced.added
                event.running_score = replaced.running_score
            items = [*(stored[1] if stored else []), Correction(uuid4().hex, replaced, event)]
            self._save(c, m, parsed, now, items)

    def remove_correction(self, match_id: int, correction_id: str) -> None:
        with self._stored_match(match_id) as (c, m, parsed, stored):
            made_for, items = stored or ("", [])
            kept = [i for i in items if i.id != correction_id]
            if len(kept) == len(items):
                raise MatchDataError("Correção não encontrada.")
            self._save(c, m, parsed, made_for, kept)

    def apply_held(self, match_id: int) -> None:
        with self._stored_match(match_id) as (c, m, parsed, stored):
            if stored:
                self._save(c, m, parsed, fingerprint(parsed, m["side"]), stored[1])

    def discard_corrections(self, match_id: int) -> None:
        with self._stored_match(match_id) as (c, m, parsed, stored):
            self._save(c, m, parsed, "", [])

    def _save(self, c, m: dict, parsed: ParsedMatch, made_for: str, items: list[Correction]) -> None:
        # Recalculate first: a correction that does not fit raises and nothing is stored.
        self._rewrite(c, m, parsed, m["override"], (made_for, items) if items else None)
        self.db.set_corrections(c, m["id"], made_for, [i.to_dict() for i in items])

    @contextmanager
    def _stored_match(self, match_id: int) -> Iterator[tuple]:
        club_id = self.db.match_club(match_id)
        if club_id is None:
            raise MatchDataError("Jogo não encontrado.")
        with self.db.match_write(club_id) as c:
            m = self.db.match(match_id, c)
            assert m is not None  # The match cannot be deleted while acquiring the club lock.
            parsed = parse_fpf_html(self.sources.read(m["source_path"], c), m["source_name"])
            yield c, m, parsed, self._corrections(c, match_id)

    def _corrections(self, c, match_id: int) -> tuple[str, list[Correction]] | None:
        stored = self.db.corrections(c, match_id)
        return (stored[0], [Correction.from_dict(d) for d in stored[1]]) if stored else None

    def _rewrite(self, c, m: dict, parsed: ParsedMatch, override: dict | None,
                 stored: tuple[str, list[Correction]] | None) -> MatchComputation:
        comp = _compute(parsed, m["side"], override, stored)
        self.db.write_match(c, m["club_id"], parsed, comp, m["source_sha256"], m["source_path"],
                            m["league"], override if comp.corrected else None, m["id"])
        return comp

    def _store(self, c, club_id: int, parsed: ParsedMatch, side: str, data: bytes, sha: str,
               league_label: str | None, remember_alias: bool) -> Outcome:
        existing = self.db.find_match(c, club_id, parsed.fpf_match_id, parsed.competition,
                                      parsed.date, parsed.home, parsed.away)
        override = json.loads(existing["override_json"]) if existing and existing["override_json"] else None
        comp = _compute(parsed, side, override, self._corrections(c, existing["id"]) if existing else None)
        league = league_label or (existing["league"] if existing else None) or parsed.competition or "Sem competição"
        reference = self.sources.save(sha, data, c)
        if remember_alias:
            self.db.add_alias(c, club_id, parsed.home if side == "home" else parsed.away)
        match_id = self.db.write_match(c, club_id, parsed, comp, sha, reference, league,
                                       override if comp.corrected else None, existing["id"] if existing else None)
        message = "Jogo atualizado." if existing else "Jogo importado."
        if any(w.code == HELD for w in comp.warnings):
            message += " A ficha mudou: há correções por rever, que não foram aplicadas."
        return Outcome(parsed.source_name, "updated" if existing else "imported",
                       message, match_id=match_id, sha=sha,
                       warnings=len(comp.warnings), home=parsed.home, away=parsed.away, league=league)
