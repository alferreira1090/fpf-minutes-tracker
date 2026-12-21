import pytest
from fastapi.testclient import TestClient
from lxml import html

from fpf_tracker.web.app import create_app
from tests.fpf_fixture import build_page, scenario_basic


@pytest.fixture
def client(tmp_path):
    return TestClient(create_app(tmp_path))


def make_club(client, name="Beta FC") -> int:
    r = client.post("/clubs", data={"name": name}, follow_redirects=False)
    assert r.status_code == 303
    return int(r.headers["location"].rsplit("/", 1)[1])


def upload(client, cid, *pages, league=""):
    files = [("files", (f"J{i}.html", p, "text/html")) for i, p in enumerate(pages, start=1)]
    return client.post(f"/clubs/{cid}/upload", files=files, data={"league_label": league})


def test_empty_state_and_navigation(client):
    assert "Ainda não há clubes" in client.get("/").text
    cid = make_club(client)
    assert "Ainda não há jogos" in client.get(f"/clubs/{cid}").text


def test_upload_league_global_and_match_pages_render(client):
    cid = make_club(client)
    r = upload(client, cid, scenario_basic(), scenario_basic(match_id="2", date="22/11/2026"), league="Sub-16")
    assert r.status_code == 200 and r.text.count("Importado") == 2
    league = client.get(f"/clubs/{cid}/league", params={"name": "Sub-16"}).text
    assert "Beta Dois" in league and "Hugo Martins" in league and "vs Alfa Clube" in league
    assert 'title="Suplente não utilizado"' in league
    assert "Convocados que tiveram minutos" in league
    g = client.get(f"/clubs/{cid}/global").text
    assert "Resumo global" in g and "Beta Quinze" in g
    m = client.get("/matches/1").text
    assert "Reconciliado" in m and "1023" in m
    assert client.get(f"/clubs/{cid}/matches").status_code == 200
    assert client.get(f"/clubs/{cid}/identity").status_code == 200


def test_player_tables_rank_by_minutes_in_each_scope(client):
    cid = make_club(client)
    assert "Importado" in upload(client, cid, scenario_basic(), league="Sub-16").text
    other_league = build_page(
        home="Outro Clube", away="Beta FC", match_id="900002",
        home_starters=[(str(i), f"Casa {i:02}", 100 + i) for i in range(1, 12)],
        away_starters=[("15", "Beta Quinze", 2015),
                       *((str(i), f"Estreante {i:02}", 3000 + i) for i in range(1, 11))],
    )
    assert "Importado" in upload(client, cid, other_league, league="Sub-15").text

    def ranked_players(path):
        response = client.get(f"/clubs/{cid}/{path}")
        assert response.status_code == 200
        table = html.fromstring(response.content).xpath("//table[@data-sortable]")[0]
        assert table.xpath("./thead/tr/th[position() <= 2]/text()") == ["#", "Jogador"]
        rows = [(int(tr[0].text_content()), tr[1].text_content()) for tr in table.xpath("./tbody/tr")]
        assert [rank for rank, _ in rows] == list(range(1, len(rows) + 1))
        return rows

    sub16 = ranked_players("league?name=Sub-16")
    assert sub16[:2] == [(1, "Beta Cinco"), (2, "Beta Dois")]  # both played 93 minutes
    assert (9, "Beta Quinze") in sub16
    assert ranked_players("league?name=Sub-15")[0] == (1, "Beta Quinze")
    assert ranked_players("global")[0] == (1, "Beta Quinze")  # 65 + 93 minutes


def test_global_minutes_heatmap_uses_available_minutes_and_callups(client):
    cid = make_club(client)
    home = [(str(i), f"Alfa {i:02}", 100 + i) for i in range(1, 12)]
    regulars = [(str(i), f"Beta {i:02}", 200 + i) for i in range(1, 12)]
    other_players = [(str(i), f"Outro {i:02}", 300 + i) for i in range(1, 12)]

    def match(match_id, opponent, starters, subs=()):
        return build_page(match_id=match_id, home=opponent, away="Beta FC", second_end="90'",
                          home_starters=home, away_starters=starters, away_subs=subs)

    first = match("101", "Alfa", regulars, [("12", "Banco", 212)])
    assert "Importado" in upload(client, cid, first, league="Sub-15").text
    second = match("102", "Delta", regulars)
    third = match("103", "Gama", other_players)
    assert upload(client, cid, second, third, league="Sub-16").text.count("Importado") == 2

    def cell_values(cell):
        return cell.get("data-v"), cell.text_content().strip(), cell.xpath("string(./span/@style)")

    def global_minutes(scope=""):
        response = client.get(f"/clubs/{cid}/global", params={"scope": scope})
        assert response.status_code == 200
        table = html.fromstring(response.content).xpath("//table[@data-sortable]")[0]
        return {row[1].text_content(): [cell_values(cell) for cell in row[3:6]]
                for row in table.xpath("./tbody/tr")}

    green = "background:rgba(56,189,120,0.42)"
    amber = "background:rgba(232,176,60,0.42)"
    red = "background:rgba(224,82,82,0.42)"
    initial = global_minutes()
    assert initial["Beta 01"] == [
        ("90", "90", green), ("90", "90", amber), ("180", "180", "background:rgba(173,180,80,0.42)"),
    ]
    assert initial["Banco"] == [
        ("0", "0 — Convocado, sem minutos", red), ("0", "0 — Não convocado", ""), ("0", "0", red),
    ]
    assert global_minutes("Sub-15") == initial

    league = client.get(f"/clubs/{cid}/league", params={"name": "Sub-16"})
    row = html.fromstring(league.content).xpath("//tbody/tr[td[2][@data-v='Beta 01']]")[0]
    assert cell_values(row[4]) == initial["Beta 01"][1]

    summary = client.get(f"/api/clubs/{cid}/summary").json()
    assert summary.keys() == {"leagues", "players", "indicators"}
    player = next(p for p in summary["players"] if p["name"] == "Beta 01")
    assert player.keys() == {
        "player_id", "name", "minutes_by_league", "minutes", "goals", "yellows",
        "appearances", "callups", "leagues", "multi_league", "matches_analysed",
    }
    assert player["minutes_by_league"] == {"Sub-15": 90, "Sub-16": 90} and player["minutes"] == 180

    corrected = client.post("/matches/3/duration", data={"nominal": 90, "s1": 4, "s2": 6})
    assert "Corrigida pelo utilizador" in corrected.text
    assert global_minutes()["Beta 01"] == [
        ("90", "90", green), ("90", "90", "background:rgba(232,171,61,0.42)"),
        ("180", "180", "background:rgba(182,180,77,0.42)"),
    ]


def test_api_matches_pages(client):
    cid = make_club(client)
    upload(client, cid, scenario_basic(), league="Sub-16")
    api = client.get(f"/api/clubs/{cid}/league", params={"name": "Sub-16"}).json()
    quinze = next(p for p in api["players"] if p["name"] == "Beta Quinze")
    assert quinze["minutes"] == 65 and quinze["goals"] == 1 and quinze["callups"] == 1
    assert f">{quinze['minutes']}<" in client.get(f"/clubs/{cid}/league", params={"name": "Sub-16"}).text.replace("<b>", ">").replace("</b>", "<")
    ind = client.get(f"/api/clubs/{cid}/indicators").json()
    assert ind["with_minutes"]["numerator"] == 16 and ind["with_minutes"]["denominator"] == 17
    assert ind["bench_minutes"]["numerator"] == 155 and ind["bench_minutes"]["denominator"] == 6
    assert api["indicators"] == ind
    summ = client.get(f"/api/clubs/{cid}/summary").json()
    assert sum(p["minutes"] for p in summ["players"]) == 1023


def test_unknown_club_needs_input_then_resolves(client):
    cid = make_club(client, "Gama United")
    r = upload(client, cid, scenario_basic())
    assert "Precisa de confirmação" in r.text
    sha = r.text.split('name="sha" value="')[1].split('"')[0]
    r2 = client.post(f"/clubs/{cid}/resolve", data={"sha": sha, "filename": "J1.html", "side": "away", "remember": "1"})
    assert "Importado" in r2.text


def test_rejected_file_reports_reason(client):
    cid = make_club(client)
    r = upload(client, cid, b"<html>not fpf</html>", scenario_basic())
    assert "Rejeitado" in r.text and "Importado" in r.text


def test_duration_correction_flow_and_rejection(client):
    cid = make_club(client)
    upload(client, cid, scenario_basic())
    bad = client.post("/matches/1/duration", data={"nominal": 80, "s1": 0, "s2": 0}, follow_redirects=True)
    assert "Correção rejeitada" in bad.text and "90" in client.get("/matches/1").text
    ok = client.post("/matches/1/duration", data={"nominal": 90, "s1": 0, "s2": 5}, follow_redirects=True)
    assert "Corrigida pelo utilizador" in ok.text and "11 × 95" in ok.text
    back = client.post("/matches/1/duration/clear", follow_redirects=True)
    assert "Corrigida pelo utilizador" not in back.text


def test_hostile_name_is_escaped(client):
    cid = make_club(client)
    evil = '<script>alert(1)</script>'
    starters = [(str(i), f"Beta {i}", 300 + i) for i in range(1, 11)] + [("11", evil, 311)]
    page = build_page(home="Alfa", away="Beta FC", home_starters=[(str(i), f"Alfa {i}", i) for i in range(1, 12)], away_starters=starters)
    upload(client, cid, page, league="X")
    for url in (f"/clubs/{cid}/league?name=X", f"/clubs/{cid}/global", "/matches/1"):
        body = client.get(url).text
        assert "<script>alert(1)</script>" not in body and "&lt;script&gt;alert(1)&lt;/script&gt;" in body


def test_404s(client):
    assert client.get("/clubs/99").status_code == 404 and client.get("/matches/99").status_code == 404
