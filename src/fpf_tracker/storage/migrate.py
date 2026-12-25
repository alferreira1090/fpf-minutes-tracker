"""Apply hosted schema migrations separately from the Vercel runtime."""
import os
from importlib.resources import files

import psycopg
from psycopg import sql


_MEMBER_FUNCTIONS = (
    "open_session(text, text, text, bigint, text, timestamptz)",
    "session_member(text)",
    "close_session(text)",
    "clubs(bigint)",
    "club(bigint, bigint)",
    "leagues(bigint, bigint)",
    "metric_rows(bigint, bigint, text)",
    "match_infos(bigint, bigint, text)",
    "metric_rows_v2(bigint, bigint, text)",
    "match_infos_v2(bigint, bigint, text)",
)


def migrate(url: str, runtime_role: str, *, member_role: str | None = None) -> None:
    migrations = files("fpf_tracker.storage") / "migrations"
    with psycopg.connect(url, connect_timeout=8) as c:
        (owner,) = next(iter(c.execute("SELECT current_user")))
        if owner == runtime_role or member_role in (owner, runtime_role):
            raise ValueError("Migration, admin and member database roles must differ")
        if member_role and not c.execute(
            """SELECT 1 FROM pg_roles r
               WHERE r.rolname=%s AND r.rolcanlogin AND NOT
                   (r.rolsuper OR r.rolcreaterole OR r.rolcreatedb OR r.rolreplication OR r.rolbypassrls)
               AND NOT EXISTS (SELECT 1 FROM pg_auth_members WHERE member=r.oid)""", (member_role,),
        ).fetchone():
            raise ValueError("The member role must be a restricted login with no role memberships")
        c.execute("SET LOCAL search_path TO public")
        c.execute("SELECT pg_advisory_xact_lock(1180190285)")
        c.execute("CREATE TABLE IF NOT EXISTS fpf_schema_migrations (version text PRIMARY KEY)")
        applied = {row[0] for row in c.execute("SELECT version FROM fpf_schema_migrations")}
        for path in sorted(migrations.iterdir(), key=lambda entry: entry.name):
            if path.name.endswith(".sql") and path.name not in applied:
                c.execute(sql.SQL(path.read_text(encoding="utf-8")), prepare=False)
                c.execute("INSERT INTO fpf_schema_migrations VALUES (%s)", (path.name,))

        role = sql.Identifier(runtime_role)
        c.execute(sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(role))
        c.execute(sql.SQL("GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {}").format(role))
        c.execute(sql.SQL("REVOKE ALL ON fpf_schema_migrations FROM {}").format(role))
        c.execute(sql.SQL("GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO {}").format(role))
        c.execute(sql.SQL("GRANT USAGE ON SCHEMA fpf_member TO {}").format(role))
        c.execute(sql.SQL("GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA fpf_member TO {}").format(role))
        c.execute(sql.SQL("GRANT USAGE ON ALL SEQUENCES IN SCHEMA fpf_member TO {}").format(role))

        if member_role:
            member = sql.Identifier(member_role)
            for schema in (sql.Identifier("public"), sql.Identifier("fpf_member")):
                c.execute(sql.SQL("REVOKE ALL ON SCHEMA {} FROM {}").format(schema, member))
                for kind in ("TABLES", "SEQUENCES", "FUNCTIONS"):
                    c.execute(sql.SQL("REVOKE ALL ON ALL {} IN SCHEMA {} FROM {}").format(sql.SQL(kind), schema, member))
            c.execute(sql.SQL("GRANT USAGE ON SCHEMA fpf_member TO {}").format(member))
            c.execute(sql.SQL("GRANT EXECUTE ON FUNCTION {} TO {}").format(
                sql.SQL(", ").join(sql.SQL("fpf_member." + name) for name in _MEMBER_FUNCTIONS), member,
            ))


def main() -> None:
    url = os.environ.get("FPF_MIGRATION_DATABASE_URL")
    runtime_role = os.environ.get("FPF_DATABASE_RUNTIME_ROLE")
    if not url or not runtime_role:
        raise SystemExit("Set FPF_MIGRATION_DATABASE_URL and FPF_DATABASE_RUNTIME_ROLE")
    migrate(url, runtime_role, member_role=os.environ.get("FPF_DATABASE_MEMBER_ROLE") or None)
    print("Hosted database schema is current.")
