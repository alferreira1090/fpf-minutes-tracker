"""Hosted repository over a provider-pooled Postgres connection string."""
from collections.abc import Iterator
from contextlib import contextmanager

import psycopg
from psycopg.rows import dict_row

from .db import Database, SQLConnection


class _Connection:
    def __init__(self, raw: psycopg.Connection):
        self.raw = raw

    def execute(self, query: str, params=()):
        # Shared repository SQL uses DB-API qmark placeholders, with no literal question marks.
        return self.raw.execute(query.replace("?", "%s"), params)


class PostgresDatabase(Database):
    _club_name_match = "LOWER(name) = LOWER(?)"
    _league_aggregate = "STRING_AGG(DISTINCT m.league, ',' ORDER BY m.league)"
    _shirt_order = "COALESCE(CAST(substring(ltrim(p.number) FROM '^[+-]{0,1}[0-9]+') AS numeric), 0)"

    def __init__(self, url: str):
        self.url = url

    @contextmanager
    def connect(self) -> Iterator[SQLConnection]:
        # Server-side prepared statements do not survive transaction pooling.
        with psycopg.connect(self.url, row_factory=dict_row, prepare_threshold=None, connect_timeout=8) as c:
            yield _Connection(c)

    def _lock_club(self, c, club_id: int) -> None:
        c.execute("SELECT id FROM clubs WHERE id = ? FOR NO KEY UPDATE", (club_id,))


class PostgresReportStore:
    def save(self, sha: str, data: bytes, connection) -> str:
        connection.execute("INSERT INTO reports(sha, data) VALUES (?,?) ON CONFLICT(sha) DO NOTHING", (sha, data))
        return sha

    def read(self, reference: str, connection) -> bytes:
        row = connection.execute("SELECT data FROM reports WHERE sha = ?", (reference,)).fetchone()
        if row is None:
            raise FileNotFoundError("Original report is not stored")
        return row["data"]

    def save_pending(self, club_id: int, sha: str, data: bytes, connection) -> None:
        self.save(sha, data, connection)
        connection.execute("""INSERT INTO pending_reports(club_id, sha) VALUES (?,?)
                              ON CONFLICT(club_id, sha) DO NOTHING""", (club_id, sha))

    def read_pending(self, club_id: int, sha: str, connection) -> bytes | None:
        row = connection.execute("""SELECT r.data FROM pending_reports p JOIN reports r ON r.sha = p.sha
                                     WHERE p.club_id = ? AND p.sha = ?""", (club_id, sha)).fetchone()
        return row["data"] if row else None
