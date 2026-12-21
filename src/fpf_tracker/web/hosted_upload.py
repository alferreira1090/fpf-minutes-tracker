"""Bounded hosted uploads; the localhost multipart route remains separate."""
from __future__ import annotations

import json
import re
from dataclasses import asdict
from typing import TYPE_CHECKING, Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Path, Request
from fastapi.responses import HTMLResponse, Response
from starlette.concurrency import run_in_threadpool
from starlette.requests import ClientDisconnect

from ..domain.parser import MAX_BYTES
from ..storage.upload import CHUNK_BYTES, MAX_FILES, UploadError, UploadStaging

if TYPE_CHECKING:
    from fastapi.templating import Jinja2Templates

    from ..services.ingest import IngestService
    from ..storage.postgres import PostgresDatabase

MANIFEST_BYTES = 128 * 1024
ClubID = Annotated[int, Path(ge=1, le=2**63 - 1)]
FileIndex = Annotated[int, Path(ge=0, lt=MAX_FILES)]
ChunkIndex = Annotated[int, Path(ge=0, lt=(MAX_BYTES + CHUNK_BYTES - 1) // CHUNK_BYTES)]
_INVALID_TEXT = re.compile("[\x00\ud800-\udfff]")


async def _read_body(request: Request, media_type: str, limit: int, too_large: str) -> bytes | bytearray:
    if request.headers.get("content-type", "").partition(";")[0].strip().lower() != media_type:
        raise HTTPException(415, "Formato de pedido inválido.")
    body: bytes | bytearray = b""
    try:
        async for part in request.stream():
            if len(part) > limit - len(body):
                raise HTTPException(413, too_large)
            if not body:
                body = part
            elif part:
                if isinstance(body, bytes):
                    body = bytearray(body)
                body.extend(part)
    except ClientDisconnect as exc:
        raise HTTPException(400, "A transferência foi interrompida.") from exc
    return body


def _valid_text(value, lower: int, upper: int) -> bool:
    return isinstance(value, str) and lower <= len(value) <= upper and not _INVALID_TEXT.search(value)


def _manifest(body: bytes | bytearray) -> tuple[list[tuple[str, int]], str | None]:
    try:
        manifest = json.loads(body)
    except (ValueError, RecursionError) as exc:
        raise HTTPException(422, "Seleção de ficheiros inválida.") from exc
    if not isinstance(manifest, dict) or not isinstance(files := manifest.get("files"), list):
        raise HTTPException(422, "Seleção de ficheiros inválida.")
    if not 1 <= len(files) <= MAX_FILES:
        raise HTTPException(422, f"Selecione entre 1 e {MAX_FILES} ficheiros de cada vez.")
    league = manifest.get("league_label", "")
    if not _valid_text(league, 0, 80):
        raise HTTPException(422, "Nome da competição inválido.")
    result = []
    for file in files:
        if not isinstance(file, dict) or not _valid_text(name := file.get("name"), 1, 255):
            raise HTTPException(422, "Nome de ficheiro inválido.")
        size = file.get("size")
        if type(size) is not int or not 0 <= size <= 2**63 - 1:
            raise HTTPException(422, "Tamanho de ficheiro inválido.")
        result.append((name, size))
    return result, " ".join(league.split()) or None


def _stage(operation, *args):
    try:
        return operation(*args)
    except UploadError as exc:
        status = {"missing": 404, "conflict": 409, "size": 413, "busy": 429}
        raise HTTPException(status[exc.kind], str(exc)) from exc


def hosted_upload_router(db: PostgresDatabase, ingest: IngestService, templates: Jinja2Templates) -> APIRouter:
    router = APIRouter(prefix="/clubs/{club_id}/upload/batches")
    staging = UploadStaging(db)
    templates.env.globals.update(upload_max_files=MAX_FILES, upload_max_bytes=MAX_BYTES, upload_chunk_bytes=CHUNK_BYTES)

    @router.put("/{batch_id}", status_code=204, response_class=Response)
    async def start(request: Request, club_id: ClubID, batch_id: UUID):
        body = await _read_body(request, "application/json", MANIFEST_BYTES, "A seleção é demasiado grande.")
        files, league_label = _manifest(body)
        await run_in_threadpool(_stage, staging.start, club_id, batch_id, files, league_label)
        return Response(status_code=204)

    @router.put("/{batch_id}/files/{file_index}/chunks/{chunk_index}", status_code=204, response_class=Response)
    async def put_chunk(request: Request, club_id: ClubID, batch_id: UUID, file_index: FileIndex, chunk_index: ChunkIndex):
        data = await _read_body(request, "application/octet-stream", CHUNK_BYTES, "Cada bloco pode ter no máximo 3 MiB.")
        await run_in_threadpool(_stage, staging.put_chunk, club_id, batch_id, file_index, chunk_index, data)
        return Response(status_code=204)

    def render_outcome(request, club_id, batch_id, file_index, import_file):
        outcome, club_name = _stage(staging.finish, club_id, batch_id, file_index, import_file)
        return templates.TemplateResponse(request, "upload_outcome.html",
                                          {"club": {"id": club_id, "name": club_name}, "o": outcome},
                                          headers={"X-Upload-Outcome": "1"})

    @router.post("/{batch_id}/files/{file_index}/finalize", response_class=HTMLResponse)
    def finalize(request: Request, club_id: ClubID, batch_id: UUID, file_index: FileIndex):
        def import_file(filename, data, league_label, connection):
            outcome = asdict(ingest.import_file(club_id, filename, data, league_label, connection=connection))
            if outcome["status"] == "rejected":
                outcome["message"] = (
                    "Não foi possível importar esta ficha. "
                    "Confirme se é uma página de jogo do Centro de Resultados da FPF."
                )
            if outcome["status"] != "needs_side":
                outcome.pop("league")
            # Bound the receipt and rendered fragment even if the report contains very large team names.
            for field in ("home", "away"):
                if len(outcome[field]) > 240:
                    outcome[field] = outcome[field][:239] + "…"
            return outcome

        return render_outcome(request, club_id, batch_id, file_index, import_file)

    @router.delete("/{batch_id}/files/{file_index}", response_class=HTMLResponse)
    def abandon(request: Request, club_id: ClubID, batch_id: UUID, file_index: FileIndex):
        return render_outcome(request, club_id, batch_id, file_index, None)

    return router
