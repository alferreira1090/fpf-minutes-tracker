from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from threading import Barrier
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from lxml import html

from fpf_tracker.domain.parser import MAX_BYTES
from fpf_tracker.storage.postgres import PostgresDatabase, PostgresReportStore
from fpf_tracker.storage.upload import CHUNK_BYTES
from fpf_tracker.web.app import create_app
from tests.fpf_fixture import scenario_basic
from tests.test_web import make_club


def hosted_client(postgres_url):
    return TestClient(create_app(db=PostgresDatabase(postgres_url), sources=PostgresReportStore(), hosted=True))


@pytest.fixture
def client(postgres_url):
    with hosted_client(postgres_url) as client:
        yield client


def batch_path(club_id):
    return f"/clubs/{club_id}/upload/batches/{uuid4()}"


def start(client, batch, files, league=""):
    return client.put(batch, json={"files": [{"name": name, "size": size} for name, size in files], "league_label": league})


def put_chunk(client, batch, index, chunk_index, data):
    return client.put(f"{batch}/files/{index}/chunks/{chunk_index}", content=data,
                      headers={"Content-Type": "application/octet-stream"})


def send_file(client, batch, index, data):
    for i, offset in enumerate(range(0, len(data), CHUNK_BYTES)):
        assert put_chunk(client, batch, index, i, data[offset:offset + CHUNK_BYTES]).status_code == 204


def finalize(client, batch, index):
    return client.post(f"{batch}/files/{index}/finalize")


def test_large_batch_imports_supported_reports_independently(client):
    club = make_club(client)
    batch = batch_path(club)
    large = scenario_basic().ljust(MAX_BYTES, b" ")
    small = scenario_basic("900002", date="22/11/2026")
    invalid = b"<html>not an FPF report</html>"
    files = [("maior.html", len(large) + 1), ("no-limite.html", len(large)), ("incorreto.html", len(invalid)),
             ("pequeno.html", len(small))]
    assert start(client, batch, files, league="  Sub-16  ").status_code == 204
    # The server rejects the oversized file even when a client ignores the picker limit.
    assert put_chunk(client, batch, 0, 0, large[:CHUNK_BYTES]).status_code == 413
    too_large = finalize(client, batch, 0)
    assert too_large.status_code == 200 and "Rejeitado" in too_large.text and "5 MiB" in too_large.text
    for index, content, status in [(1, large, "Importado"), (2, invalid, "Rejeitado"), (3, small, "Importado")]:
        send_file(client, batch, index, content)
        result = finalize(client, batch, index)
        assert result.status_code == 200 and status in result.text
    db = client.app.state.db
    matches = db.match_infos(club)
    assert len(matches) == 2
    assert db.leagues(club)[0]["league"] == "Sub-16"
    with db.connect() as connection:
        assert PostgresReportStore().read(sha256(large).hexdigest(), connection) == large


def test_selection_count_and_binary_chunk_sizes_are_enforced(client):
    club = make_club(client)
    batch = batch_path(club)
    files = [(f"{n}.html", MAX_BYTES) for n in range(50)]
    rejected = start(client, batch, [*files, ("extra.html", 1)])
    assert rejected.status_code == 422 and "50 ficheiros" in rejected.json()["detail"]
    assert start(client, batch, files).status_code == 204
    assert put_chunk(client, batch, 0, 0, b"x" * (CHUNK_BYTES + 1)).status_code == 413
    assert put_chunk(client, batch, 0, 0, b"x").status_code == 409
    assert put_chunk(client, batch, 0, 1, b"x" * (MAX_BYTES - CHUNK_BYTES + 1)).status_code == 409
    assert finalize(client, batch, 0).status_code == 409
    assert not client.app.state.db.match_infos(club)


def test_interruption_and_concurrent_retries_do_not_create_partial_or_duplicate_matches(client, postgres_url):
    club = make_club(client)
    other = make_club(client, "Gama FC")
    batch = batch_path(club)
    large = scenario_basic("900002").ljust(MAX_BYTES, b" ")
    small = scenario_basic()
    files = [("interrompido.html", len(large)), ("completo.html", len(small))]
    assert start(client, batch, files).status_code == 204
    assert put_chunk(client, batch, 0, 0, large[:CHUNK_BYTES]).status_code == 204
    assert finalize(client, batch, 0).status_code == 409
    assert not client.app.state.db.match_infos(club)
    send_file(client, batch, 1, small)
    assert start(client, batch, files).status_code == 204
    assert start(client, batch, list(reversed(files))).status_code == 409
    assert put_chunk(client, batch, 1, 0, small).status_code == 204
    assert put_chunk(client, batch, 1, 0, b"x" * len(small)).status_code == 409
    assert finalize(client, batch.replace(f"/clubs/{club}/", f"/clubs/{other}/"), 1).status_code == 404

    abandoned = client.delete(f"{batch}/files/0")
    assert abandoned.status_code == 200 and "A transferência foi interrompida" in abandoned.text
    assert put_chunk(client, batch, 0, 1, large[CHUNK_BYTES:]).status_code == 409
    barrier = Barrier(2, timeout=5)

    def retry(web):
        barrier.wait()
        return finalize(web, batch, 1)

    with hosted_client(postgres_url) as fresh, ThreadPoolExecutor(max_workers=2) as pool:
        first, second = list(pool.map(retry, (client, fresh)))
    assert first.status_code == second.status_code == 200
    assert first.text == second.text and "Importado" in first.text and "Atualizado" not in first.text
    assert len(client.app.state.db.match_infos(club)) == 1
    assert put_chunk(client, batch, 1, 0, small).status_code == 204


def test_expiry_cleans_staging_and_keeps_original_for_escaped_side_confirmation(client, postgres_url):
    club = make_club(client, "Gama <United>")
    batch = batch_path(club)
    page = scenario_basic()
    filename = "<svg onload=alert(1)>.html"
    assert start(client, batch, [(filename, len(page)), ("por completar.html", MAX_BYTES)], "Liga <Sub-16>").status_code == 204
    send_file(client, batch, 0, page)
    assert put_chunk(client, batch, 1, 0, page.ljust(CHUNK_BYTES, b" ")).status_code == 204
    result = finalize(client, batch, 0)
    assert result.status_code == 200 and "Precisa de confirmação" in result.text
    assert "<svg" not in result.text and "&lt;svg" in result.text
    form = html.fromstring(result.content).xpath(".//form")[0]
    assert form.get("action") == f"/clubs/{club}/resolve"
    fields = dict(form.form_values())
    assert fields["filename"] == filename

    db = client.app.state.db
    batch_id = batch.rsplit("/", 1)[-1]
    with db.connect() as connection:
        connection.execute("UPDATE upload_batches SET expires_at = clock_timestamp() - interval '1 second' WHERE id = ?",
                           (batch_id,))
    assert finalize(client, batch, 1).status_code == 404
    with hosted_client(postgres_url) as fresh:
        assert start(fresh, batch_path(club), [("seguinte.html", len(page))]).status_code == 204
        with db.connect() as connection:
            assert connection.execute("SELECT 1 FROM upload_chunks WHERE batch_id = ?", (batch_id,)).fetchone() is None
            assert PostgresReportStore().read(fields["sha"], connection) == page
        resolved = fresh.post(form.get("action"), data={**fields, "side": "away"})
        assert resolved.status_code == 200 and "Importado" in resolved.text
        assert db.leagues(club)[0]["league"] == "Liga <Sub-16>"


def test_failed_finalize_rolls_back_import_and_can_be_retried(client, monkeypatch):
    club = make_club(client)
    batch = batch_path(club)
    page = scenario_basic()
    assert start(client, batch, [("falha.html", len(page))]).status_code == 204
    send_file(client, batch, 0, page)
    ingest = client.app.state.ingest
    import_file = ingest.import_file

    def fail_before_receipt(*args, **kwargs):
        import_file(*args, **kwargs)
        raise RuntimeError("synthetic failure before staging receipt")

    with monkeypatch.context() as patch:
        patch.setattr(ingest, "import_file", fail_before_receipt)
        with pytest.raises(RuntimeError, match="synthetic failure before staging receipt"):
            finalize(client, batch, 0)
    db = client.app.state.db
    assert not db.match_infos(club)
    with db.connect() as connection:
        with pytest.raises(FileNotFoundError):
            PostgresReportStore().read(sha256(page).hexdigest(), connection)
    result = finalize(client, batch, 0)
    assert result.status_code == 200 and "Importado" in result.text
    assert len(db.match_infos(club)) == 1
