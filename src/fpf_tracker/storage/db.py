"""Match fact storage and the local SQLite backend."""
from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator, Sequence
from contextlib import contextmanager, nullcontext
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Protocol

from ..domain.identity import KnownPlayer, resolve_player
from ..domain.metrics import MatchInfo, Row
from ..domain.minutes import MatchComputation
from ..domain.models import ParsedMatch, norm

SCHEMA = """
CREATE TABLE IF NOT EXISTS clubs(
  id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS club_aliases(
  club_id INTEGER NOT NULL REFERENCES clubs(id), alias TEXT NOT NULL, alias_norm TEXT NOT NULL,
  UNIQUE(club_id, alias_norm));
CREATE TABLE IF NOT EXISTS players(
  id INTEGER PRIMARY KEY, club_id INTEGER NOT NULL REFERENCES clubs(id),
  display_name TEXT NOT NULL, norm_name TEXT NOT NULL, fpf_id TEXT);
CREATE INDEX IF NOT EXISTS ix_players_club ON players(club_id, norm_name);
CREATE TABLE IF NOT EXISTS matches(
  id INTEGER PRIMARY KEY, club_id INTEGER NOT NULL REFERENCES clubs(id),
  fpf_match_id TEXT, competition TEXT NOT NULL, league TEXT NOT NULL, match_date TEXT NOT NULL,
  home TEXT NOT NULL, away TEXT NOT NULL, side TEXT NOT NULL, score_home INTEGER, score_away INTEGER,
  nominal INTEGER NOT NULL, s1 INTEGER NOT NULL, s2 INTEGER NOT NULL,
  pub_nominal INTEGER NOT NULL, pub_s1 INTEGER NOT NULL, pub_s2 INTEGER NOT NULL, override_json TEXT,
  goals_for INTEGER NOT NULL, goals_against INTEGER NOT NULL,
  expected_minutes INTEGER NOT NULL, actual_minutes INTEGER NOT NULL, dismissal_loss INTEGER NOT NULL,
  source_name TEXT NOT NULL, source_sha256 TEXT NOT NULL, source_path TEXT NOT NULL,
  uploaded_at TEXT NOT NULL, warnings_json TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS participations(
  id INTEGER PRIMARY KEY, match_id INTEGER NOT NULL REFERENCES matches(id) ON DELETE CASCADE,
  player_id INTEGER NOT NULL REFERENCES players(id), number TEXT, status TEXT NOT NULL,
  minutes INTEGER NOT NULL, minute_in INTEGER, minute_out INTEGER, goals INTEGER NOT NULL,
  own_goals INTEGER NOT NULL, yellows INTEGER NOT NULL, red INTEGER NOT NULL, goalkeeper INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS ix_part_match ON participations(match_id);
CREATE TABLE IF NOT EXISTS identity_events(
  id INTEGER PRIMARY KEY, club_id INTEGER NOT NULL, match_id INTEGER NOT NULL REFERENCES matches(id) ON DELETE CASCADE,
  player_id INTEGER NOT NULL, action TEXT NOT NULL, note TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS match_corrections(
  match_id INTEGER PRIMARY KEY REFERENCES matches(id) ON DELETE CASCADE,
  fingerprint TEXT NOT NULL, items_json TEXT NOT NULL);
"""


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class SQLConnection(Protocol):
    def execute(self, query: str, params: Sequence[Any] = (), /) -> Any: ...


class Database:
    _club_name_match = "name = ? COLLATE NOCASE"
    _league_aggregate = "GROUP_CONCAT(DISTINCT m.league)"
    _shirt_order = "CAST(p.number AS INTEGER)"

    def __init__(self, path: str | Path):
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._keep: sqlite3.Connection | None = None
        if self.path == ":memory:":
            self._keep = sqlite3.connect(":memory:", check_same_thread=False)
            self._keep.row_factory = sqlite3.Row
        with self.connect() as c:
            c.executescript(SCHEMA)

    @contextmanager
    def connect(self) -> Iterator[SQLConnection]:
        conn = self._keep or sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            with conn:   # commit / rollback as one transaction
                yield conn
        finally:
            if self._keep is None:
                conn.close()

    @contextmanager
    def match_write(self, club_id: int, connection=None):
        with (self.connect() if connection is None else nullcontext(connection)) as c:
            self._lock_club(c, club_id)
            yield c

    def _lock_club(self, c, club_id: int) -> None:
        c.execute("BEGIN IMMEDIATE")

    # ---- clubs -----------------------------------------------------------------------------
    def get_or_create_club(self, name: str) -> int:
        name = " ".join(name.split())
        query = f"SELECT id FROM clubs WHERE {self._club_name_match}"
        with self.connect() as c:
            row = c.execute(query, (name,)).fetchone()
            if row is None:
                row = c.execute("""INSERT INTO clubs(name, created_at) VALUES (?, ?)
                                   ON CONFLICT DO NOTHING RETURNING id""", (name, now())).fetchone()
                if row is None:
                    row = c.execute(query, (name,)).fetchone()
            return row["id"]

    def club_names(self, club_id: int, c) -> set[str]:
        name = c.execute("SELECT name FROM clubs WHERE id = ?", (club_id,)).fetchone()
        aliases = c.execute("SELECT alias_norm FROM club_aliases WHERE club_id = ?", (club_id,)).fetchall()
        return ({norm(name["name"])} if name else set()) | {a["alias_norm"] for a in aliases}

    def add_alias(self, c, club_id: int, alias: str) -> None:
        c.execute("""INSERT INTO club_aliases(club_id, alias, alias_norm) VALUES (?,?,?)
                     ON CONFLICT(club_id, alias_norm) DO NOTHING""", (club_id, alias, norm(alias)))

    def clubs(self) -> list[dict]:
        with self.connect() as c:
            rows = c.execute("""
                SELECT c.id, c.name, COUNT(m.id) AS matches, MAX(m.uploaded_at) AS last_update,
                       COUNT(DISTINCT m.league) AS leagues
                FROM clubs c LEFT JOIN matches m ON m.club_id = c.id GROUP BY c.id ORDER BY c.name""").fetchall()
        return [dict(r) for r in rows]

    def club(self, club_id: int) -> dict | None:
        with self.connect() as c:
            r = c.execute("SELECT * FROM clubs WHERE id = ?", (club_id,)).fetchone()
        return dict(r) if r else None

    # ---- matches ---------------------------------------------------------------------------
    def find_match(self, c, club_id: int, fpf_match_id: str | None, competition: str, date: str,
                   home: str, away: str) -> dict | None:
        if fpf_match_id:
            r = c.execute("SELECT * FROM matches WHERE club_id=? AND fpf_match_id=?", (club_id, fpf_match_id)).fetchone()
            if r:
                return dict(r)
        r = c.execute("""SELECT * FROM matches WHERE club_id=? AND competition=? AND match_date=?
                         AND home=? AND away=?""", (club_id, competition, date, home, away)).fetchone()
        return dict(r) if r else None

    def match_club(self, match_id: int) -> int | None:
        with self.connect() as c:
            row = c.execute("SELECT club_id FROM matches WHERE id = ?", (match_id,)).fetchone()
        return row["club_id"] if row else None

    def match(self, match_id: int, connection=None) -> dict | None:
        with (self.connect() if connection is None else nullcontext(connection)) as c:
            r = c.execute("SELECT * FROM matches WHERE id = ?", (match_id,)).fetchone()
        if not r:
            return None
        d = dict(r)
        d["warnings"] = json.loads(d.pop("warnings_json"))
        d["override"] = json.loads(d["override_json"]) if d["override_json"] else None
        return d

    def write_match(self, c, club_id: int, parsed: ParsedMatch, comp: MatchComputation, sha: str,
                    reference: str, league: str, override: dict | None, existing_id: int | None) -> int:
        vals = (
            club_id, parsed.fpf_match_id, parsed.competition, league, parsed.date, parsed.home, parsed.away, comp.side,
            parsed.score[0] if parsed.score else None, parsed.score[1] if parsed.score else None,
            comp.duration.nominal, comp.duration.s1, comp.duration.s2,
            comp.published.nominal, comp.published.s1, comp.published.s2,
            json.dumps(override) if override else None, comp.goals_for, comp.goals_against,
            comp.expected_minutes, comp.actual_minutes, comp.dismissal_loss,
            parsed.source_name, sha, reference, now(), json.dumps([w.to_dict() for w in comp.warnings]),
        )
        cols = ("club_id, fpf_match_id, competition, league, match_date, home, away, side, score_home, score_away, "
                "nominal, s1, s2, pub_nominal, pub_s1, pub_s2, override_json, goals_for, goals_against, "
                "expected_minutes, actual_minutes, dismissal_loss, source_name, source_sha256, source_path, uploaded_at, warnings_json")
        if existing_id is not None:
            sets = ", ".join(f"{key.strip()} = ?" for key in cols.split(","))
            c.execute(f"UPDATE matches SET {sets} WHERE id = ?", (*vals, existing_id))
            c.execute("DELETE FROM participations WHERE match_id = ?", (existing_id,))
            c.execute("DELETE FROM identity_events WHERE match_id = ?", (existing_id,))
            match_id = existing_id
        else:
            marks = ",".join("?" * len(vals))
            match_id = c.execute(f"INSERT INTO matches({cols}) VALUES ({marks}) RETURNING id", vals).fetchone()["id"]

        known = [KnownPlayer(r["id"], r["display_name"], r["fpf_id"]) for r in
                 c.execute("SELECT id, display_name, fpf_id FROM players WHERE club_id = ? ORDER BY id", (club_id,))]
        seen: set[int] = set()
        for pr in comp.players:
            res = resolve_player(known, pr.name, pr.fpf_id)
            pid = res.player_id
            if pid in seen:
                continue  # The same player can only participate once per match.
            if pid is None:
                pid = c.execute("""INSERT INTO players(club_id, display_name, norm_name, fpf_id)
                                   VALUES (?,?,?,?) RETURNING id""",
                                (club_id, pr.name, norm(pr.name), pr.fpf_id)).fetchone()["id"]
                known.append(KnownPlayer(pid, pr.name, pr.fpf_id))
            else:
                c.execute("UPDATE players SET display_name = ?, norm_name = ?, fpf_id = COALESCE(fpf_id, ?) WHERE id = ?",
                          (pr.name, norm(pr.name), pr.fpf_id, pid))
                for k in known:
                    if k.id == pid:
                        k.display_name, k.fpf_id = pr.name, k.fpf_id or pr.fpf_id
                        break
            if res.action != "by_id" or res.note or res.homonym_of:
                note = res.note + (f" (homónimos: {res.homonym_of})" if res.homonym_of else "")
                c.execute("INSERT INTO identity_events(club_id, match_id, player_id, action, note) VALUES (?,?,?,?,?)",
                          (club_id, match_id, pid, res.action, note.strip()))
            seen.add(pid)
            c.execute("""INSERT INTO participations(match_id, player_id, number, status, minutes, minute_in, minute_out,
                         goals, own_goals, yellows, red, goalkeeper) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                      (match_id, pid, pr.number, pr.status, pr.minutes, pr.minute_in, pr.minute_out,
                       pr.goals, pr.own_goals, pr.yellows, int(pr.red), int(pr.goalkeeper)))
        return match_id

    # ---- owner corrections -------------------------------------------------------------------
    def corrections(self, c, match_id: int) -> tuple[str, list[dict]] | None:
        r = c.execute("SELECT fingerprint, items_json FROM match_corrections WHERE match_id = ?", (match_id,)).fetchone()
        return (r["fingerprint"], json.loads(r["items_json"])) if r else None

    def set_corrections(self, c, match_id: int, fingerprint: str, items: list[dict]) -> None:
        if not items:
            c.execute("DELETE FROM match_corrections WHERE match_id = ?", (match_id,))
            return
        c.execute("""INSERT INTO match_corrections(match_id, fingerprint, items_json) VALUES (?,?,?)
                     ON CONFLICT(match_id) DO UPDATE SET fingerprint = excluded.fingerprint, items_json = excluded.items_json""",
                  (match_id, fingerprint, json.dumps(items, ensure_ascii=False)))

    def matches(self, club_id: int, league: str | None = None) -> list[dict]:
        q = """SELECT *, EXISTS(SELECT 1 FROM match_corrections x WHERE x.match_id = matches.id) AS has_corrections
               FROM matches WHERE club_id = ?"""
        args: list = [club_id]
        if league:
            q += " AND league = ?"
            args.append(league)
        with self.connect() as c:
            rows = c.execute(q + " ORDER BY match_date, id", args).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["warnings"] = json.loads(d.pop("warnings_json"))
            d["opponent"] = d["away"] if d["side"] == "home" else d["home"]
            out.append(d)
        return out

    def leagues(self, club_id: int) -> list[dict]:
        with self.connect() as c:
            rows = c.execute("""SELECT league, COUNT(*) AS matches, MIN(match_date) AS first, MAX(match_date) AS last,
                                       SUM(nominal + s1 + s2) AS possible_minutes
                                FROM matches WHERE club_id=? GROUP BY league ORDER BY league""", (club_id,)).fetchall()
        return [dict(r) for r in rows]

    def participations(self, match_id: int) -> list[dict]:
        with self.connect() as c:
            rows = c.execute(f"""SELECT p.*, pl.display_name FROM participations p JOIN players pl ON pl.id = p.player_id
                                 WHERE p.match_id = ? ORDER BY CASE p.status WHEN 'Titular' THEN 0 WHEN 'Suplente utilizado' THEN 1 ELSE 2 END,
                                 {self._shirt_order}, p.id""", (match_id,)).fetchall()
        return [dict(r) for r in rows]

    # ---- players / identity ------------------------------------------------------------------
    def club_players(self, club_id: int) -> list[dict]:
        with self.connect() as c:
            return [dict(r) for r in c.execute("SELECT * FROM players WHERE club_id = ?", (club_id,)).fetchall()]

    def identity_audit(self, club_id: int) -> dict:
        with self.connect() as c:
            groups = c.execute("""SELECT norm_name FROM players WHERE club_id=?
                                  GROUP BY norm_name HAVING COUNT(*) > 1""", (club_id,)).fetchall()
            homonyms = []
            for g in groups:
                ps = c.execute("SELECT id, display_name, fpf_id FROM players WHERE club_id=? AND norm_name=?",
                               (club_id, g["norm_name"])).fetchall()
                homonyms.append([dict(p) for p in ps])
            merges = c.execute("""SELECT e.action, e.note, pl.display_name, m.match_date, m.home, m.away
                                  FROM identity_events e JOIN players pl ON pl.id = e.player_id JOIN matches m ON m.id = e.match_id
                                  WHERE e.club_id=? AND e.action='by_name' ORDER BY m.match_date""", (club_id,)).fetchall()
            multi = c.execute(f"""SELECT pl.id, pl.display_name, {self._league_aggregate} AS leagues
                                 FROM players pl JOIN participations p ON p.player_id = pl.id JOIN matches m ON m.id = p.match_id
                                 WHERE pl.club_id=? GROUP BY pl.id HAVING COUNT(DISTINCT m.league) > 1""", (club_id,)).fetchall()
        return {"homonyms": homonyms, "merged_by_name": [dict(r) for r in merges], "multi_league": [dict(r) for r in multi]}

    # ---- derived inputs for the pure metrics layer ----------------------------------------------
    def metric_rows(self, club_id: int, league: str | None = None) -> list[Row]:
        q = """SELECT p.player_id, pl.display_name, m.league, p.match_id, p.status, p.minutes, p.goals, p.yellows,
                      p.minute_in, p.minute_out, p.red
               FROM participations p JOIN players pl ON pl.id = p.player_id JOIN matches m ON m.id = p.match_id
               WHERE m.club_id = ?"""
        args: list = [club_id]
        if league:
            q += " AND m.league = ?"
            args.append(league)
        with self.connect() as c:
            rows = c.execute(q, args).fetchall()
        return [Row(r["player_id"], r["display_name"], r["league"], r["match_id"], r["status"], r["minutes"], r["goals"],
                    r["yellows"], r["minute_in"], r["minute_out"], r["red"])
                for r in rows]

    def match_infos(self, club_id: int, league: str | None = None) -> list[MatchInfo]:
        return [MatchInfo(m["id"], m["league"], m["match_date"], m["opponent"], m["nominal"] + m["s1"] + m["s2"],
                          m["nominal"] // 2 + m["s1"])
                for m in self.matches(club_id, league)]
