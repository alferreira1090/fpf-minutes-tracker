"""Apply hosted schema migrations separately from the Vercel runtime."""
import os
from importlib.resources import files

import psycopg
from psycopg import sql


def migrate(url: str, runtime_role: str) -> None:
    migrations = files("fpf_tracker.storage") / "migrations"
    with psycopg.connect(url, connect_timeout=8) as c:
        (owner,) = next(iter(c.execute("SELECT current_user")))
        if owner == runtime_role:
            raise ValueError("Migration and runtime database roles must differ")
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


def main() -> None:
    url = os.environ.get("FPF_MIGRATION_DATABASE_URL")
    runtime_role = os.environ.get("FPF_DATABASE_RUNTIME_ROLE")
    if not url or not runtime_role:
        raise SystemExit("Set FPF_MIGRATION_DATABASE_URL and FPF_DATABASE_RUNTIME_ROLE")
    migrate(url, runtime_role)
    print("Hosted database schema is current.")
