import os
from uuid import uuid4

import pytest


@pytest.fixture
def postgres_cluster():
    """Use a disposable local cluster, never the deployed databases."""
    admin_url = os.environ.get("FPF_TEST_POSTGRES_URL")
    if not admin_url:
        pytest.skip("Set FPF_TEST_POSTGRES_URL to a disposable Postgres cluster")
    return admin_url


@pytest.fixture
def postgres_database(postgres_cluster):
    import psycopg
    from psycopg import sql
    from psycopg.conninfo import make_conninfo

    name = f"fpf_test_{uuid4().hex}"
    identifier = sql.Identifier(name)
    with psycopg.connect(postgres_cluster, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE ROLE {} LOGIN").format(identifier))
        try:
            admin.execute(sql.SQL("CREATE DATABASE {}").format(identifier))
            try:
                yield make_conninfo(postgres_cluster, dbname=name), name
            finally:
                admin.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(identifier))
        finally:
            admin.execute(sql.SQL("DROP ROLE {}").format(identifier))


@pytest.fixture
def postgres_url(postgres_database):
    from psycopg.conninfo import make_conninfo

    from fpf_tracker.storage.migrate import migrate

    owner_url, role = postgres_database
    migrate(owner_url, role)
    return make_conninfo(owner_url, user=role)


@pytest.fixture
def member_database(postgres_database, postgres_cluster):
    import psycopg
    from psycopg import sql

    owner_url, admin_role = postgres_database
    member_role = f"{admin_role}_member"
    identifier = sql.Identifier(member_role)
    with psycopg.connect(postgres_cluster, autocommit=True) as c:
        c.execute(sql.SQL("CREATE ROLE {} LOGIN").format(identifier))
        try:
            yield owner_url, admin_role, member_role
        finally:
            # Drop this role's per-test grants before the outer fixture drops the database.
            with psycopg.connect(owner_url) as owner:
                owner.execute(sql.SQL("DROP OWNED BY {}").format(identifier))
            c.execute(sql.SQL("DROP ROLE {}").format(identifier))


@pytest.fixture
def member_urls(member_database):
    from psycopg.conninfo import make_conninfo

    from fpf_tracker.storage.migrate import migrate

    owner_url, admin_role, member_role = member_database
    migrate(owner_url, admin_role, member_role=member_role)
    return make_conninfo(owner_url, user=admin_role), make_conninfo(owner_url, user=member_role)
