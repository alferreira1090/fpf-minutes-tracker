"""Owner-managed memberships and the restricted hosted member repository."""
from __future__ import annotations

from datetime import datetime

from ..domain.metrics import MatchInfo, Row
from .postgres import PostgresDatabase


class MemberStorage:
    def __init__(self, db: PostgresDatabase):
        self.db = db

    def list_members(self) -> list[dict]:
        with self.db.connect() as c:
            return c.execute("""SELECT m.id, m.email,
                         CASE WHEN m.status IN ('sending', 'pending') AND m.expires_at <= now()
                              THEN 'expired' ELSE m.status END AS status,
                         ARRAY(SELECT club_id FROM fpf_member.club_grants WHERE member_id=m.id ORDER BY club_id) AS club_ids
                         FROM fpf_member.memberships m ORDER BY m.id DESC""").fetchall()

    @staticmethod
    def _set_clubs(c, member_id: int, club_ids: list[int]) -> None:
        clubs = sorted(set(club_ids))
        result = c.execute("SELECT id FROM clubs WHERE id = ANY(?) ORDER BY id", (clubs,)).fetchall()
        if [row["id"] for row in result] != clubs:
            raise ValueError("Clube inválido")
        c.execute("DELETE FROM fpf_member.club_grants WHERE member_id=?", (member_id,))
        if clubs:
            c.execute("INSERT INTO fpf_member.club_grants SELECT ?, unnest(?::bigint[])", (member_id, clubs))

    def begin_invitation(self, email: str, club_ids: list[int], expires_at: datetime) -> int | None:
        if not club_ids:
            raise ValueError("Selecione pelo menos um clube")
        with self.db.connect() as c:
            c.execute("""UPDATE fpf_member.memberships SET status='expired'
                         WHERE email=lower(btrim(?)) AND status IN ('sending', 'pending') AND expires_at <= now()""", (email,))
            record = c.execute("""INSERT INTO fpf_member.memberships(email, expires_at) VALUES (lower(btrim(?)), ?)
                                  ON CONFLICT DO NOTHING RETURNING id""", (email, expires_at)).fetchone()
            if record is None:
                return None
            self._set_clubs(c, record["id"], club_ids)
            return record["id"]

    def mark_invitation_sent(self, member_id: int, provider_id: str) -> bool:
        with self.db.connect() as c:
            return bool(c.execute("""UPDATE fpf_member.memberships SET status='pending', provider_id=?
                                     WHERE id=? AND status='sending' AND expires_at > now()""", (provider_id, member_id)).rowcount)

    def cancel_invitation(self, member_id: int) -> str | None:
        with self.db.connect() as c:
            row = c.execute("""UPDATE fpf_member.memberships SET status='cancelled'
                               WHERE id=? AND status IN ('sending', 'pending') RETURNING provider_id""", (member_id,)).fetchone()
            return row["provider_id"] if row else None

    def replace_clubs(self, member_id: int, club_ids: list[int]) -> bool:
        with self.db.connect() as c:
            row = c.execute("SELECT id FROM fpf_member.memberships WHERE id=? AND status='active' FOR UPDATE",
                            (member_id,)).fetchone()
            if not row:
                return False
            self._set_clubs(c, member_id, club_ids)
            return True

    def revoke(self, member_id: int) -> bool:
        with self.db.connect() as c:
            if not c.execute("UPDATE fpf_member.memberships SET status='revoked' WHERE id=? AND status='active'",
                             (member_id,)).rowcount:
                return False
            c.execute("DELETE FROM fpf_member.sessions WHERE member_id=?", (member_id,))
            return True

    def open_session(self, *, issuer: str, subject: str, verified_email: str | None, invitation_id: int | None,
                     digest: str, expires_at: datetime) -> bool:
        with self.db.connect() as c:
            return c.execute("SELECT fpf_member.open_session(?, ?, ?, ?, ?, ?) AS allowed",
                             (issuer, subject, verified_email, invitation_id, digest, expires_at)).fetchone()["allowed"]

    def session_member(self, digest: str) -> int | None:
        with self.db.connect() as c:
            return c.execute("SELECT fpf_member.session_member(?) AS id", (digest,)).fetchone()["id"]

    def close_session(self, digest: str) -> None:
        with self.db.connect() as c:
            c.execute("SELECT fpf_member.close_session(?)", (digest,))

    def stats_for(self, member_id: int) -> MemberStats:
        return MemberStats(self.db, member_id)


class MemberStats:
    def __init__(self, db: PostgresDatabase, member_id: int):
        self.db, self.member_id = db, member_id

    def clubs(self) -> list[dict]:
        with self.db.connect() as c:
            return c.execute("SELECT * FROM fpf_member.clubs(?)", (self.member_id,)).fetchall()

    def club(self, club_id: int) -> dict | None:
        with self.db.connect() as c:
            return c.execute("SELECT * FROM fpf_member.club(?, ?)", (self.member_id, club_id)).fetchone()

    def leagues(self, club_id: int) -> list[dict]:
        with self.db.connect() as c:
            return c.execute("SELECT * FROM fpf_member.leagues(?, ?)", (self.member_id, club_id)).fetchall()

    def metric_rows(self, club_id: int, league: str | None = None) -> list[Row]:
        with self.db.connect() as c:
            rows = c.execute("SELECT * FROM fpf_member.metric_rows_v2(?, ?, ?)", (self.member_id, club_id, league)).fetchall()
        return [Row(**row) for row in rows]

    def match_infos(self, club_id: int, league: str | None = None) -> list[MatchInfo]:
        with self.db.connect() as c:
            rows = c.execute("SELECT * FROM fpf_member.match_infos_v2(?, ?, ?)", (self.member_id, club_id, league)).fetchall()
        return [MatchInfo(**row) for row in rows]
