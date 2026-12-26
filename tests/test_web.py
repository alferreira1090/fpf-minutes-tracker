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


def _match_page(client, match_id):
    doc = html.fromstring(client.get(f"/matches/{match_id}").text)
    return doc, doc.xpath("//input[@name='seen']/@value")[0]


def _cell(client, match_id, name, column):
    rows = html.fromstring(client.get(f"/matches/{match_id}").text).xpath("//table[@data-sortable]//tbody/tr")
    return next(r[column].text_content().strip() for r in rows if r[1].text_content().strip() == name)


def test_owner_corrects_a_match_from_its_page_and_removes_the_correction(client):
    cid = make_club(client)
    upload(client, cid, scenario_basic())
    match_id = client.app.state.db.matches(cid)[0]["id"]
    doc, seen = _match_page(client, match_id)
    events = " ".join(e.text_content() for e in doc.xpath("//div[@class='event']"))
    assert "entra Beta Reserva16, sai Beta Quinze" in events and "Alfa Suplente07" not in events
    assert "Golo: Beta Quinze" in events and "Alfa Jogador05" not in events

    url = f"/matches/{match_id}/corrections"
    done = client.post(url, data={"seen": seen, "kind": "substitution", "period": "2", "minute": "80",
                                  "out_name": "Beta Dois", "in_name": "Beta Nunca"}, follow_redirects=False)
    assert done.status_code == 303 and "error" not in done.headers["location"]
    assert _cell(client, match_id, "Beta Nunca", 5) == "13"
    assert "corrigido" in client.get(f"/clubs/{cid}/matches").text

    bad = client.post(url, data={"seen": seen, "kind": "substitution", "period": "2", "minute": "85", "out_name": "Beta Dois"})
    assert "Correção rejeitada" in bad.text and "não estava em campo" in bad.text

    doc, _ = _match_page(client, match_id)
    delete = doc.xpath("//form[contains(@action,'/delete')]/@action")[0]
    client.post(delete)
    assert _cell(client, match_id, "Beta Nunca", 5) == "0"
    assert "Sem correções" in client.get(f"/matches/{match_id}").text


def test_goal_and_card_forms_post_back_report_events(client):
    cid = make_club(client)
    upload(client, cid, scenario_basic())
    match_id = client.app.state.db.matches(cid)[0]["id"]
    doc, seen = _match_page(client, match_id)
    goal = next(e for e in doc.xpath("//div[@class='event']") if "Golo: Beta Nove" in e.text_content())
    target = goal.xpath(".//input[@name='target']/@value")[0]
    url = f"/matches/{match_id}/corrections"
    client.post(url, data={"seen": seen, "kind": "goal", "target": target, "player": "Beta Dois"})
    client.post(url, data={"seen": seen, "kind": "yellow", "player": "Beta Tres", "period": "2", "minute": "", "added": ""})
    assert (_cell(client, match_id, "Beta Dois", 6), _cell(client, match_id, "Beta Nove", 6),
            _cell(client, match_id, "Beta Tres", 8)) == ("1", "0", "1")
    page = client.get(f"/matches/{match_id}").text
    assert "Golo: Beta Nove (1.ª parte, 30&#39;)" in page and "minuto desconhecido" in page


def test_post_match_card_can_only_be_removed(client):
    cid = make_club(client)
    page = build_page(home="Beta FC", away="Alfa", home_starters=[(str(i), f"Beta {i}", i) for i in range(1, 12)],
                      away_starters=[("1", "A Um", 100)],
                      extra_periods=[("Depois do Jogo", "90'", [("red", "0'", "Beta 3")])])
    upload(client, cid, page)
    match_id = client.app.state.db.matches(cid)[0]["id"]
    text = client.get(f"/matches/{match_id}").text
    assert "Cartão depois do jogo" in text and "depois do jogo" in text
    assert "Guardar como vermelho" not in text.split("Acrescentar um evento")[0]
    seen = _match_page(client, match_id)[1]
    url = f"/matches/{match_id}/corrections"
    refused = client.post(url, data={"seen": seen, "kind": "red", "target": "0", "player": "Beta 4",
                                     "period": "2", "minute": "80"})
    assert "só pode ser anulado" in refused.text
    removed = client.post(url, data={"seen": seen, "kind": "remove", "target": "0"}).text
    assert "Vermelho: Beta 3 (depois do jogo)" in removed and "Cartão depois do jogo" not in removed


def test_held_corrections_are_shown_and_player_names_stay_escaped(client):
    name = 'Beta <img src=x onerror="a">'
    escaped = 'Beta &lt;img src=x onerror=&#34;a&#34;&gt;'
    cid = make_club(client)

    def page(minute):
        return build_page(home="Beta FC", away="Alfa", home_starters=[("1", name, 1)], away_starters=[("1", "A Um", 2)],
                          second_events=[("yellow", minute, name)])

    upload(client, cid, page("50'"))
    match_id = client.app.state.db.matches(cid)[0]["id"]
    _, seen = _match_page(client, match_id)
    client.post(f"/matches/{match_id}/corrections", data={"seen": seen, "kind": "remove", "target": "0"})
    assert escaped in client.get(f"/matches/{match_id}").text and name not in client.get(f"/matches/{match_id}").text
    assert "correções por rever" in upload(client, cid, page("51'")).text.lower()
    held = client.get(f"/matches/{match_id}").text
    assert "Aplicar à ficha atual" in held and name not in held
    assert "correções por rever" in client.get(f"/clubs/{cid}/matches").text
    failed = client.post(f"/matches/{match_id}/corrections/apply")
    assert "Correção rejeitada" in failed.text
    client.post(f"/matches/{match_id}/corrections/discard")
    assert "Aplicar à ficha atual" not in client.get(f"/matches/{match_id}").text


def test_empty_state_and_navigation(client):
    assert "Ainda não há clubes" in client.get("/").text
    cid = make_club(client)
    assert "Ainda não há jogos" in client.get(f"/clubs/{cid}").text


def test_upload_league_global_and_match_pages_render(client):
    cid = make_club(client)
    r = upload(client, cid, scenario_basic(), scenario_basic(match_id="2", date="22/11/2026"), league="Sub-16")
    assert r.status_code == 200 and r.text.count("Importado") == 2
    league = client.get(f"/clubs/{cid}/league", params={"name": "Sub-16"}).text
    assert "Beta Dois" in league and "Hugo Martins" in league and '<span class="opp">Alfa Clube</span>' in league
    assert 'title="Suplente não utilizado"' in league
    assert "Convocados que tiveram minutos" in league
    g = client.get(f"/clubs/{cid}/global").text
    assert "<h1>Total</h1>" in g and "Beta Quinze" in g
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


def test_competition_page_puts_totals_first_and_repeats_the_figures_for_phones(client):
    cid = make_club(client)
    home = [(str(i), f"Alfa {i:02}", 100 + i) for i in range(1, 12)]
    eleven = [(str(i), f"Beta {i:02}", 200 + i) for i in range(1, 12)]
    first = build_page(match_id="201", home="Alfa", away="Beta FC", date="01/10/2026", second_end="90'",
                       home_starters=home, away_starters=eleven,
                       away_subs=[("12", "Entrou", 212), ("13", "Ficou", 213)],
                       second_events=[("sub", "70'", "Entrou", "Beta 01")])
    second = build_page(match_id="202", home="Delta", away="Beta FC", date="08/10/2026", second_end="90'",
                        home_starters=home, away_starters=eleven)
    assert upload(client, cid, first, second, league="Sub-16").text.count("Importado") == 2

    page = html.fromstring(client.get(f"/clubs/{cid}/league", params={"name": "Sub-16"}).content)
    table = page.xpath("//table[@data-sortable]")[0]
    assert [th.text_content().strip() for th in table.xpath("./thead/tr/th")][:8] == [
        "#", "Jogador", "Min", "%", "G", "A", "J", "C"]
    assert [th.xpath("string(.//span[@class='opp'])")
            for th in table.xpath("./thead/tr/th[@data-match]")] == ["Alfa", "Delta"]
    cells = {tr[1].get("data-v"): tr.xpath("./td[@data-match]") for tr in table.xpath("./tbody/tr")}
    assert [(td.get("data-v"), td.get("title")) for td in cells["Entrou"]] == [
        ("20", "Suplente utilizado"), ("-1", "Não convocado")]

    # The timeline: (class, fill) of the bar in each cell; on at 70' of 90' fills the last 20/90.
    def bars(name):
        return [[(i.get("class"), i.xpath("string(./b/@style)")) for i in td.xpath("./i")] for td in cells[name]]

    assert bars("Entrou") == [[("bar", "left:77.8%;width:22.2%")], []]
    assert bars("Beta 01")[0] == [("bar", "left:0.0%;width:77.8%")]
    assert bars("Ficou") == [[("bar zero", "")], []]

    players = page.xpath("//ol[@class='players']/li/details")
    assert [(d.xpath("string(./summary/span[@class='who'])"), d.xpath("string(./summary/span/b)"))
            for d in players] == [(tr[1].text_content(), tr[2].text_content().strip())
                                  for tr in table.xpath("./tbody/tr")]
    listed = {d.xpath("string(./summary/span[@class='who'])"):
              [" ".join(li.text_content().split()) for li in d.xpath("./ul/li")] for d in players}
    assert listed["Entrou"] == ["08/10 Delta não convocado", "01/10 Alfa 20' entrou aos 70', até 90'"]
    assert listed["Ficou"] == ["08/10 Delta não convocado", "01/10 Alfa 0' no banco, não utilizado"]
    assert listed["Beta 01"] == ["08/10 Delta 90' 0'–90'", "01/10 Alfa 70' 0'–70'"]
    strips = {d.xpath("string(./summary/span[@class='who'])"):
              [i.get("class") for i in d.xpath("./summary/span[@class='strip']/i")] for d in players}
    assert strips["Entrou"] == ["bar", "bar out"] and strips["Ficou"] == ["bar zero", "bar out"]

    fewest = html.fromstring(client.get(f"/clubs/{cid}/league", params={"name": "Sub-16", "order": "fewest"}).content)
    ordered = [(int(tr[0].text_content()), tr[1].text_content())
               for tr in fewest.xpath("//table[@data-sortable]/tbody/tr")]
    assert ordered[0][1] == "Ficou" and ordered[0][0] == len(ordered)  # keeps its most-minutes rank
    assert [d.xpath("string(./summary/span[@class='who'])")
            for d in fewest.xpath("//ol[@class='players']/li/details")] == [name for _, name in ordered]


def test_total_page_shows_shares_of_available_minutes_and_callups(client):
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
        text = " ".join(cell.text_content().split())
        return cell.get("data-v"), text, [(i.get("class"), i.xpath("string(./b/@style)")) for i in cell.xpath("./i")]

    def bar(width=None):
        return [("bar", f"width:{width}%")] if width else [("bar zero", "")]

    def global_minutes(scope=""):
        response = client.get(f"/clubs/{cid}/global", params={"scope": scope})
        assert response.status_code == 200
        table = html.fromstring(response.content).xpath("//table[@data-sortable]")[0]
        return {row[1].text_content(): [cell_values(cell) for cell in row[3:6]]
                for row in table.xpath("./tbody/tr")}

    initial = global_minutes()
    assert initial["Beta 01"] == [
        ("90", "90", bar("100.0")), ("90", "90", bar("50.0")), ("180", "180", bar("66.7")),
    ]
    assert initial["Banco"] == [
        ("0", "0 Convocado, sem minutos", bar()), ("0", "— Não convocado", []), ("0", "0", bar()),
    ]
    assert global_minutes("Sub-15") == initial

    league = client.get(f"/clubs/{cid}/league", params={"name": "Sub-16"})
    row = html.fromstring(league.content).xpath("//tbody/tr[td[2][@data-v='Beta 01']]")[0]
    assert row[2].text_content().strip() == initial["Beta 01"][1][1]

    phone = html.fromstring(client.get(f"/clubs/{cid}/global").content).xpath("//ol[@class='players']/li/details")
    banco = next(d for d in phone if d.xpath("string(./summary/span[@class='who'])") == "Banco")
    assert [" ".join(li.text_content().split()) for li in banco.xpath("./ul/li")] == [
        "Sub-15 0' 1 convocatória", "Sub-16 não convocado"]

    # The overview lists every player, most minutes across competitions first, or fewest on request.
    def roster(**params):
        items = html.fromstring(client.get(f"/clubs/{cid}", params=params).content).xpath("//ol[@class='roster']/li")
        return [(li.xpath("string(./span[@class='who'])"), int(li.xpath("string(./span/b)")),
                 [" ".join(row.text_content().split()) for row in li.xpath("./ul/li")]) for li in items]

    most, fewest = roster(), roster(order="fewest")
    everyone = {row[1].text_content() for row in html.fromstring(client.get(f"/clubs/{cid}/global").content)
                .xpath("//table[@data-sortable]/tbody/tr")}
    assert {name for name, _, _ in most} == {name for name, _, _ in fewest} == everyone and len(everyone) > 10
    assert [total for _, total, _ in most] == sorted((total for _, total, _ in most), reverse=True)
    assert [total for _, total, _ in fewest] == sorted(total for _, total, _ in fewest)
    assert most[0][1] == 180 and most[0][2] == ["Sub-15 90' em 1 convocatória", "Sub-16 90' em 1 convocatória"]
    assert fewest[0] == ("Banco", 0, ["Sub-15 0' em 1 convocatória"])
    reversed_total = html.fromstring(client.get(f"/clubs/{cid}/global", params={"order": "fewest"}).content)
    assert reversed_total.xpath("string(//table[@data-sortable]/tbody/tr[1]/td[2])") == "Banco"

    summary = client.get(f"/api/clubs/{cid}/summary").json()
    assert summary.keys() == {"leagues", "players", "indicators"}
    player = next(p for p in summary["players"] if p["name"] == "Beta 01")
    assert player.keys() == {
        "player_id", "name", "minutes_by_league", "minutes", "goals", "yellows",
        "appearances", "callups", "leagues", "multi_league", "matches_analysed", "callups_by_league",
    }
    assert player["minutes_by_league"] == {"Sub-15": 90, "Sub-16": 90} and player["minutes"] == 180

    corrected = client.post("/matches/3/duration", data={"nominal": 90, "s1": 4, "s2": 6})
    assert "Corrigida pelo utilizador" in corrected.text
    assert global_minutes()["Beta 01"] == [
        ("90", "90", bar("100.0")), ("90", "90", bar("47.4")), ("180", "180", bar("64.3")),
    ]


def test_api_matches_pages(client):
    cid = make_club(client)
    upload(client, cid, scenario_basic(), league="Sub-16")
    api = client.get(f"/api/clubs/{cid}/league", params={"name": "Sub-16"}).json()
    quinze = next(p for p in api["players"] if p["name"] == "Beta Quinze")
    assert quinze["minutes"] == 65 and quinze["goals"] == 1 and quinze["callups"] == 1
    page = html.fromstring(client.get(f"/clubs/{cid}/league", params={"name": "Sub-16"}).content)
    assert page.xpath("//tbody/tr[td[2][@data-v='Beta Quinze']]/td[3]/@data-v") == [str(quinze["minutes"])]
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
