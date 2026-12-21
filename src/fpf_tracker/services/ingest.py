"""Orchestrates parse -> compute -> identity -> store for one uploaded FPF page."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass

from ..domain.minutes import MatchComputation, compute_match
from ..domain.models import MatchDataError, ParsedMatch, norm
from ..domain.parser import parse_fpf_html
from ..storage.db import Database
from ..storage.sources import ReportStore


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
        club_id = self.db.match_club(match_id)
        if club_id is None:
            raise MatchDataError("Jogo não encontrado.")
        with self.db.match_write(club_id) as c:
            m = self.db.match(match_id, c)
            assert m is not None  # The match cannot be deleted while acquiring the club lock.
            data = self.sources.read(m["source_path"], c)
            parsed = parse_fpf_html(data, m["source_name"])
            comp = compute_match(parsed, m["side"], override)
            self.db.write_match(c, club_id, parsed, comp, m["source_sha256"], m["source_path"],
                                m["league"], override if comp.corrected else None, match_id)
            return comp

    def _store(self, c, club_id: int, parsed: ParsedMatch, side: str, data: bytes, sha: str,
               league_label: str | None, remember_alias: bool) -> Outcome:
        existing = self.db.find_match(c, club_id, parsed.fpf_match_id, parsed.competition,
                                      parsed.date, parsed.home, parsed.away)
        override = json.loads(existing["override_json"]) if existing and existing["override_json"] else None
        comp = compute_match(parsed, side, override)
        league = league_label or (existing["league"] if existing else None) or parsed.competition or "Sem competição"
        reference = self.sources.save(sha, data, c)
        if remember_alias:
            self.db.add_alias(c, club_id, parsed.home if side == "home" else parsed.away)
        match_id = self.db.write_match(c, club_id, parsed, comp, sha, reference, league,
                                       override if comp.corrected else None, existing["id"] if existing else None)
        return Outcome(parsed.source_name, "updated" if existing else "imported",
                       "Jogo atualizado." if existing else "Jogo importado.", match_id=match_id, sha=sha,
                       warnings=len(comp.warnings), home=parsed.home, away=parsed.away, league=league)
