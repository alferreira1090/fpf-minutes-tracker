"""Short-lived, club-scoped Postgres staging for hosted report uploads."""
from __future__ import annotations

import hashlib
import json
from typing import TYPE_CHECKING

from ..domain.parser import MAX_BYTES

if TYPE_CHECKING:
    from collections.abc import Callable
    from uuid import UUID

    from .postgres import PostgresDatabase

MAX_FILES = 50
CHUNK_BYTES = 3 * 1024 * 1024
# At most 500 MiB of staged bodies (two full batches) and a bounded retry window for metadata.
MAX_ACTIVE_BATCHES = 2
MAX_RETAINED_BATCHES = 256


class UploadError(Exception):
    def __init__(self, kind: str, message: str):
        super().__init__(message)
        self.kind = kind


class UploadStaging:
    def __init__(self, db: PostgresDatabase):
        self.db = db

    @staticmethod
    def _batch(connection, club_id, batch_id):
        # One lock orders all mutations of a batch, including successful finalization and expiry.
        batch = connection.execute(
            "SELECT league_label FROM upload_batches WHERE id = ? AND club_id = ? "
            "AND expires_at > clock_timestamp() FOR UPDATE",
            (batch_id, club_id),
        ).fetchone()
        if batch is None:
            raise UploadError("missing", "O carregamento não existe ou expirou. Selecione os ficheiros novamente.")
        return batch

    @staticmethod
    def _file(connection, batch_id, file_index):
        file = connection.execute(
            "SELECT filename, size, outcome FROM upload_files WHERE batch_id = ? AND file_index = ?",
            (batch_id, file_index),
        ).fetchone()
        if file is None:
            raise UploadError("missing", "Ficheiro não encontrado neste carregamento.")
        return file

    def start(self, club_id: int, batch_id: UUID, files: list[tuple[str, int]], league_label: str | None) -> None:
        with self.db.connect() as connection:
            # Admission is global and serialized so concurrent starts cannot oversubscribe staging.
            connection.execute("LOCK TABLE upload_batches IN SHARE ROW EXCLUSIVE MODE")
            connection.execute(
                "DELETE FROM upload_batches WHERE id IN (SELECT id FROM upload_batches "
                "WHERE expires_at <= clock_timestamp() FOR UPDATE SKIP LOCKED)"
            )
            existing = connection.execute(
                "SELECT club_id, league_label, expires_at > clock_timestamp() AS active FROM upload_batches WHERE id = ?",
                (batch_id,),
            ).fetchone()
            if existing is not None:
                if existing["club_id"] != club_id or not existing["active"]:
                    raise UploadError("missing", "O carregamento não existe ou expirou. Selecione os ficheiros novamente.")
                stored = connection.execute(
                    "SELECT filename, size FROM upload_files WHERE batch_id = ? ORDER BY file_index", (batch_id,),
                ).fetchall()
                if existing["league_label"] != league_label or [(r["filename"], r["size"]) for r in stored] != files:
                    raise UploadError("conflict", "Este carregamento já foi iniciado com outra seleção.")
                return
            if connection.execute("SELECT id FROM clubs WHERE id = ?", (club_id,)).fetchone() is None:
                raise UploadError("missing", "Clube não encontrado.")
            counts = connection.execute(
                "SELECT count(*) AS retained, count(*) FILTER (WHERE EXISTS "
                "(SELECT 1 FROM upload_files f WHERE f.batch_id = b.id AND f.outcome IS NULL)) AS active "
                "FROM upload_batches b"
            ).fetchone()
            if counts["retained"] < MAX_RETAINED_BATCHES and counts["active"] < MAX_ACTIVE_BATCHES:
                connection.execute(
                    "INSERT INTO upload_batches(id, club_id, league_label) VALUES (?, ?, ?)",
                    (batch_id, club_id, league_label),
                )
                manifest = []
                for i, (name, size) in enumerate(files):
                    error = ("O ficheiro excede o limite de 5 MiB." if size > MAX_BYTES else
                             "O ficheiro está vazio." if size == 0 else None)
                    outcome = {"filename": name, "status": "rejected", "message": error} if error else None
                    manifest.append({"file_index": i, "filename": name, "size": size, "outcome": outcome})
                connection.execute(
                    "INSERT INTO upload_files(batch_id, file_index, filename, size, outcome) "
                    "SELECT ?, file_index, filename, size, outcome FROM jsonb_to_recordset(?::jsonb) "
                    "AS f(file_index integer, filename text, size bigint, outcome jsonb)",
                    (batch_id, json.dumps(manifest)),
                )
                return
        raise UploadError("busy", "Há carregamentos a ocupar o espaço temporário. Tente novamente mais tarde.")

    def put_chunk(self, club_id: int, batch_id: UUID, file_index: int, chunk_index: int,
                  data: bytes | bytearray) -> None:
        with self.db.connect() as connection:
            self._batch(connection, club_id, batch_id)
            file = self._file(connection, batch_id, file_index)
            remaining = file["size"] - chunk_index * CHUNK_BYTES
            if file["size"] > MAX_BYTES:
                raise UploadError("size", "O ficheiro excede o limite de 5 MiB.")
            if chunk_index < 0 or remaining <= 0 or len(data) != min(remaining, CHUNK_BYTES):
                raise UploadError("conflict", "O tamanho ou a posição do bloco não corresponde ao ficheiro.")
            digest = hashlib.sha256(data).digest()
            key = (batch_id, file_index, chunk_index)
            previous = connection.execute(
                "SELECT digest FROM upload_chunks WHERE batch_id = ? AND file_index = ? AND chunk_index = ?", key,
            ).fetchone()
            if previous is not None:
                if previous["digest"] != digest:
                    raise UploadError("conflict", "Já foi recebido um bloco diferente nesta posição.")
                return
            if file["outcome"] is not None:
                raise UploadError("conflict", "A transferência deste ficheiro já terminou.")
            connection.execute(
                "INSERT INTO upload_chunks(batch_id, file_index, chunk_index, digest, data) VALUES (?, ?, ?, ?, ?)",
                (*key, digest, data),
            )

    def finish(self, club_id: int, batch_id: UUID, file_index: int,
               import_file: Callable | None) -> tuple[dict, str | None]:
        """Finalize with the ingest callback, or abandon an unfinished transfer without it."""
        with self.db.connect() as connection:
            batch = self._batch(connection, club_id, batch_id)
            file = self._file(connection, batch_id, file_index)
            outcome = file["outcome"]
            if outcome is None:
                key = (batch_id, file_index)
                if import_file is None:
                    outcome = {"filename": file["filename"], "status": "rejected",
                               "message": "A transferência foi interrompida. Pode selecionar o ficheiro novamente."}
                else:
                    chunks = connection.execute(
                        "SELECT data FROM upload_chunks WHERE batch_id = ? AND file_index = ? ORDER BY chunk_index", key,
                    ).fetchall()
                    if len(chunks) != (file["size"] + CHUNK_BYTES - 1) // CHUNK_BYTES:
                        raise UploadError("conflict", "A transferência do ficheiro ainda não está completa.")
                    data = b"".join(chunk["data"] for chunk in chunks)
                    outcome = import_file(file["filename"], data, batch["league_label"], connection)
                connection.execute("UPDATE upload_files SET outcome = ?::jsonb WHERE batch_id = ? AND file_index = ?",
                                   (json.dumps(outcome), *key))
                # Drop the temporary bodies, but keep the digests so an identical chunk retry is harmless.
                connection.execute("UPDATE upload_chunks SET data = NULL WHERE batch_id = ? AND file_index = ?", key)
            club_name = None
            if outcome["status"] == "needs_side":
                club_name = connection.execute("SELECT name FROM clubs WHERE id = ?", (club_id,)).fetchone()["name"]
            return outcome, club_name
