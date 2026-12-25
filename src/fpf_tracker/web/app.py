"""FastAPI application: server-rendered pt-PT pages plus a JSON API under /api."""
from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path

import uvicorn
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from ..domain.models import MatchDataError
from ..services.ingest import IngestService
from ..storage.db import Database
from ..storage.sources import DirectoryReportStore, ReportStore
from .dashboard import DashboardStats, dashboard_router, need_club
from .match_corrections import correction_view, match_corrections_router

HERE = Path(__file__).parent
MAX_FILES = 50

WARNING_TITLES = {
    "homonym_goal": "Nome repetido nas duas equipas (golo)",
    "own_goal": "Autogolo",
    "scorer_not_in_squad": "Marcador fora dos plantéis",
    "score_mismatch": "Resultado não coincide com os golos",
    "score_inconsistent": "Marcador inconsistente",
    "roster_goal_icons_mismatch": "Ícones de golo ≠ golos dos eventos",
    "halftime_substitution_ambiguous": "Substituição ao intervalo ambígua",
    "substitution_unmatched": "Substituição não aplicada",
    "ambiguous_substitution": "Substituição ambígua",
    "double_yellow_semantics": "Duplo amarelo (verificar)",
    "ambiguous_card": "Cartão ambíguo",
    "card_player_not_found": "Cartão sem jogador",
    "bench_dismissal": "Expulsão no banco",
    "minutes_mismatch": "Minutos não reconciliam",
    "extra_period_blocks": "Blocos de tempo a mais",
    "end_marker_format": "Formato do fim da 2.ª parte",
    "half_length_mismatch": "Duração da parte ≠ metade",
    "event_outside_match": "Evento fora do jogo",
    "unknown_event": "Evento desconhecido",
    "goal_icon_variant": "Variante do ícone de golo",
    "starters_count": "N.º de titulares",
    "duplicate_name_in_squad": "Nome repetido no plantel",
    "event_unreadable": "Evento ilegível",
    "period_end_missing": "Fim de parte ilegível",
    "competition_missing": "Competição em falta",
    "score_missing": "Resultado em falta",
    "multiple_goals_one_event": "Vários golos num evento",
    "goal_without_score": "Golo sem marcador",
    "odd_nominal_duration": "Duração ímpar",
    "scorer_off_pitch": "Marcador não estava em campo",
    "corrections_held": "Correções por rever",
}


def heat(value: float | None, full: float | None) -> str:
    """Red at 0, amber at half, green at the full duration (translucent so it works on the dark theme)."""
    if value is None or not full:
        return "transparent"
    x = max(0.0, min(1.0, value / full))
    red, amber, green = (224, 82, 82), (232, 176, 60), (56, 189, 120)
    a, b, t = (red, amber, x * 2) if x < 0.5 else (amber, green, (x - 0.5) * 2)
    r, g, bl = (round(a[i] + (b[i] - a[i]) * t) for i in range(3))
    return f"rgba({r},{g},{bl},0.42)"


def pct(v: float | None) -> str:
    return "N/D" if v is None else f"{v * 100:.1f}".replace(".", ",") + " %"


def mins(v: float | None) -> str:
    return "N/D" if v is None else f"{v:.1f}".replace(".", ",") + " min"


def dmy(iso: str) -> str:
    y, m, d = iso.split("-")
    return f"{d}/{m}/{y}"


def _configure_templates(app: FastAPI, *, hosted: bool, member_surface: bool = False) -> Jinja2Templates:
    app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
    templates = Jinja2Templates(directory=HERE / "templates")   # autoescape is on for .html
    templates.env.filters.update(pct=pct, mins=mins, dmy=dmy, heat=heat)
    templates.env.globals.update(WARNING_TITLES=WARNING_TITLES, hosted=hosted,
                                 member_surface=member_surface, manage_members=False)
    app.state.templates = templates
    return templates


def create_member_app(stats_for_request: Callable[[Request], DashboardStats]) -> FastAPI:
    app = FastAPI(title="FPF Minutos", docs_url=None, redoc_url=None, openapi_url=None)
    templates = _configure_templates(app, hosted=True, member_surface=True)
    app.include_router(dashboard_router(stats_for_request, templates))
    return app


def create_app(data_dir: str | Path | None = None, *, db: Database | None = None,
               sources: ReportStore | None = None, hosted: bool = False) -> FastAPI:
    if db is None and sources is None and not hosted:
        data = Path(data_dir or os.environ.get("FPF_DATA_DIR", "data"))
        db = Database(data / "fpf.sqlite3")
        sources = DirectoryReportStore(data / "uploads")
    if db is None or sources is None:
        raise ValueError("Both database and report storage are required")
    ingest = IngestService(db, sources)
    app = FastAPI(title="FPF Minutos", docs_url=None if hosted else "/api/docs",
                  redoc_url=None if hosted else "/redoc", openapi_url="/api/openapi.json")
    templates = _configure_templates(app, hosted=hosted)
    app.state.db, app.state.ingest = db, ingest

    def owner_stats(_request: Request) -> DashboardStats:
        return db

    app.include_router(dashboard_router(owner_stats, templates))

    def render(request: Request, name: str, **ctx):
        return templates.TemplateResponse(request, name, ctx)

    @app.post("/clubs")
    def create_club(name: str = Form(...)):
        name = " ".join(name.split())
        if not name or len(name) > 120:
            raise HTTPException(422, "Nome de clube inválido")
        return RedirectResponse(f"/clubs/{db.get_or_create_club(name)}", status_code=303)

    @app.get("/clubs/{club_id}/upload", response_class=HTMLResponse)
    def upload_form(request: Request, club_id: int):
        return render(request, "upload.html", club=need_club(db, club_id), leagues=db.leagues(club_id), outcomes=None)

    if hosted:
        from .hosted_upload import hosted_upload_router

        app.include_router(hosted_upload_router(db, ingest, templates))
    else:
        @app.post("/clubs/{club_id}/upload", response_class=HTMLResponse)
        async def upload(request: Request, club_id: int, files: list[UploadFile] = File(...), league_label: str = Form("")):
            club = need_club(db, club_id)
            if len(files) > MAX_FILES:
                raise HTTPException(422, f"No máximo {MAX_FILES} ficheiros de cada vez")
            outcomes = []
            for f in files:
                data_bytes = await f.read()
                outcomes.append(ingest.import_file(club_id, f.filename or "ficheiro.html", data_bytes,
                                                   " ".join(league_label.split()) or None))
            return render(request, "upload.html", club=club, leagues=db.leagues(club_id), outcomes=outcomes)

    @app.post("/clubs/{club_id}/resolve", response_class=HTMLResponse)
    def resolve(request: Request, club_id: int, sha: str = Form(...), filename: str = Form(...), side: str = Form(...),
                remember: str = Form(""), league_label: str = Form("")):
        club = need_club(db, club_id)
        if side not in ("home", "away") or len(sha) != 64 or not all(c in "0123456789abcdef" for c in sha):
            raise HTTPException(422, "Pedido inválido")
        out = ingest.resolve_side(club_id, sha, filename, side, bool(remember), league_label or None)
        return render(request, "upload.html", club=club, leagues=db.leagues(club_id), outcomes=[out])

    @app.get("/clubs/{club_id}/matches", response_class=HTMLResponse)
    def matches_page(request: Request, club_id: int):
        return render(request, "matches.html", club=need_club(db, club_id), matches=db.matches(club_id), leagues=db.leagues(club_id))

    @app.get("/clubs/{club_id}/identity", response_class=HTMLResponse)
    def identity_page(request: Request, club_id: int):
        return render(request, "identity.html", club=need_club(db, club_id), audit=db.identity_audit(club_id), leagues=db.leagues(club_id))

    def match_ctx(match_id: int):
        m = db.match(match_id)
        if not m:
            raise HTTPException(404, "Jogo não encontrado")
        return m, db.participations(match_id)

    @app.get("/matches/{match_id}", response_class=HTMLResponse)
    def match_page(request: Request, match_id: int, error: str = ""):
        m, parts = match_ctx(match_id)
        return render(request, "match.html", club=need_club(db, m["club_id"]), leagues=db.leagues(m["club_id"]), m=m, parts=parts, error=error,
                      c=correction_view(ingest.review(match_id), m["side"]))

    app.include_router(match_corrections_router(ingest))

    @app.post("/matches/{match_id}/duration")
    def correct(match_id: int, nominal: int = Form(...), s1: int = Form(0), s2: int = Form(0)):
        try:
            ingest.correct_duration(match_id, nominal, s1, s2)
        except MatchDataError as exc:
            from urllib.parse import quote
            return RedirectResponse(f"/matches/{match_id}?error={quote(str(exc))}", status_code=303)
        return RedirectResponse(f"/matches/{match_id}", status_code=303)

    @app.post("/matches/{match_id}/duration/clear")
    def clear(match_id: int):
        try:
            ingest.clear_correction(match_id)
        except MatchDataError as exc:
            raise HTTPException(422, str(exc))
        return RedirectResponse(f"/matches/{match_id}", status_code=303)

    return app


def run() -> None:  # console script: fpf-tracker
    host = os.environ.get("FPF_HOST", "127.0.0.1")   # localhost by default: data includes minors' names
    uvicorn.run(create_app(), host=host, port=int(os.environ.get("FPF_PORT", "8000")))

