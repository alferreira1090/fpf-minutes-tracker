import os
from uuid import uuid4

import pytest


@pytest.fixture
def postgres_url():
    """Use a disposable local cluster with a database and restricted login per test."""
    admin_url = os.environ.get("FPF_TEST_POSTGRES_URL")
    if not admin_url:
        pytest.skip("Set FPF_TEST_POSTGRES_URL to a disposable Postgres cluster")

    import psycopg
    from psycopg import sql
    from psycopg.conninfo import make_conninfo

    from fpf_tracker.storage.migrate import migrate
    name = f"fpf_test_{uuid4().hex}"
    identifier = sql.Identifier(name)
    with psycopg.connect(admin_url, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE ROLE {} LOGIN").format(identifier))
        try:
            admin.execute(sql.SQL("CREATE DATABASE {}").format(identifier))
            try:
                migrate(make_conninfo(admin_url, dbname=name), name)
                yield make_conninfo(admin_url, dbname=name, user=name)
            finally:
                admin.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(identifier))
        finally:
            admin.execute(sql.SQL("DROP ROLE {}").format(identifier))
