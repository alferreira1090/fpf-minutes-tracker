"""Read routes shared by the owner and member dashboards."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict
from typing import Protocol

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from ..domain import metrics


class DashboardStats(Protocol):
    """Statistics queries for the clubs visible to the current request."""

    def clubs(self) -> list[dict]: ...
    def club(self, club_id: int) -> dict | None: ...
    def leagues(self, club_id: int) -> list[dict]: ...
    def metric_rows(self, club_id: int, league: str | None = None) -> list[metrics.Row]: ...
    def match_infos(self, club_id: int, league: str | None = None) -> list[metrics.MatchInfo]: ...


def need_club(stats: DashboardStats, club_id: int) -> dict:
    club = stats.club(club_id)
    if not club:
        raise HTTPException(404, "Clube não encontrado")
    return club


def _league_matches(stats: DashboardStats, club_id: int, name: str) -> list[metrics.MatchInfo]:
    matches = stats.match_infos(club_id, name)
    if not matches:
        raise HTTPException(404, "Liga sem jogos")
    return matches


def dashboard_router(stats_for_request: Callable[[Request], DashboardStats],
                     templates: Jinja2Templates) -> APIRouter:
    router = APIRouter()
    stats_dep = Depends(stats_for_request)

    @router.get("/", response_class=HTMLResponse)
    def index(request: Request, stats: DashboardStats = stats_dep):
        return templates.TemplateResponse(request, "index.html", {"clubs": stats.clubs()})

    @router.get("/clubs/{club_id}", response_class=HTMLResponse)
    def club_page(request: Request, club_id: int, order: str = "", stats: DashboardStats = stats_dep):
        club = need_club(stats, club_id)
        leagues = stats.leagues(club_id)
        summary = metrics.global_summary(stats.metric_rows(club_id), [lg["league"] for lg in leagues],
                                         {lg["league"]: lg["matches"] for lg in leagues})
        per_league = {lg["league"]: metrics.indicators(stats.metric_rows(club_id, lg["league"])) for lg in leagues}
        fewest = order == "fewest"
        return templates.TemplateResponse(request, "club.html", {
            "club": club, "leagues": leagues, "ind": summary["indicators"], "per_league": per_league,
            "players": metrics.ranked(summary["players"], fewest), "fewest": fewest,
        })

    @router.get("/clubs/{club_id}/league", response_class=HTMLResponse)
    def league_page(request: Request, club_id: int, name: str, order: str = "", stats: DashboardStats = stats_dep):
        club = need_club(stats, club_id)
        matches = _league_matches(stats, club_id, name)
        rows = stats.metric_rows(club_id, name)
        table = metrics.league_table(rows, matches)
        problems = metrics.check_invariants(rows, {name: len(matches)})
        fewest = order == "fewest"
        return templates.TemplateResponse(request, "league.html", {
            "club": club, "leagues": stats.leagues(club_id), "league": name, "t": table, "problems": problems,
            "players": metrics.ranked(table["players"], fewest), "fewest": fewest,
        })

    @router.get("/clubs/{club_id}/global", response_class=HTMLResponse)
    def global_page(request: Request, club_id: int, scope: str = "", order: str = "",
                    stats: DashboardStats = stats_dep):
        club = need_club(stats, club_id)
        leagues = stats.leagues(club_id)
        possible_by_league = {lg["league"]: lg["possible_minutes"] for lg in leagues}
        rows = stats.metric_rows(club_id)
        summary = metrics.global_summary(rows, list(possible_by_league), {lg["league"]: lg["matches"] for lg in leagues})
        scope = scope if scope in possible_by_league else ""
        ind = metrics.indicators(stats.metric_rows(club_id, scope)) if scope else summary["indicators"]
        fewest = order == "fewest"
        return templates.TemplateResponse(request, "global.html", {
            "club": club, "leagues": leagues, "g": summary, "ind": ind, "scope": scope,
            "players": metrics.ranked(summary["players"], fewest), "fewest": fewest,
            "possible_by_league": possible_by_league, "possible_total": sum(possible_by_league.values()),
        })

    @router.get("/api/clubs")
    def api_clubs(stats: DashboardStats = stats_dep):
        return stats.clubs()

    @router.get("/api/clubs/{club_id}/league")
    def api_league(club_id: int, name: str, stats: DashboardStats = stats_dep):
        need_club(stats, club_id)
        matches = _league_matches(stats, club_id, name)
        table = metrics.league_table(stats.metric_rows(club_id, name), matches)
        table["matches"] = [asdict(m) for m in table["matches"]]
        return table

    @router.get("/api/clubs/{club_id}/summary")
    def api_summary(club_id: int, stats: DashboardStats = stats_dep):
        need_club(stats, club_id)
        leagues = stats.leagues(club_id)
        return metrics.global_summary(stats.metric_rows(club_id), [lg["league"] for lg in leagues],
                                      {lg["league"]: lg["matches"] for lg in leagues})

    @router.get("/api/clubs/{club_id}/indicators")
    def api_indicators(club_id: int, league: str | None = None, stats: DashboardStats = stats_dep):
        need_club(stats, club_id)
        return metrics.indicators(stats.metric_rows(club_id, league or None))

    return router
