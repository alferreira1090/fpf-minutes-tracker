import runpy
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from lxml import html

from fpf_tracker.web.app import create_app

ENTRYPOINT = Path(__file__).resolve().parents[1] / "app.py"
ORIGIN = "https://fpf-preview.example"
GENERATED_ORIGIN = "https://fpf-deployment.vercel.app"
PRIVATE = "private, no-store"


@pytest.fixture(autouse=True)
def admin_surface(monkeypatch):
    monkeypatch.setenv("FPF_HOSTED_SURFACE", "admin")
    monkeypatch.delenv("FPF_CLERK_ADMIN_SECRET", raising=False)


def test_surface_must_be_explicit(monkeypatch):
    monkeypatch.delenv("FPF_HOSTED_SURFACE")
    with pytest.raises(RuntimeError, match="FPF_HOSTED_SURFACE"):
        runpy.run_path(str(ENTRYPOINT))


def test_member_cannot_fall_back_to_admin(monkeypatch):
    monkeypatch.setenv("FPF_HOSTED_SURFACE", "member")
    monkeypatch.setenv("FPF_DATABASE_URL", "postgresql://fpf_viewer@db.example/test")
    monkeypatch.setenv("FPF_ALLOWED_ORIGINS", ORIGIN)
    monkeypatch.setenv("FPF_MEMBER_ORIGIN", ORIGIN)
    monkeypatch.delenv("FPF_MEMBER_OIDC_ISSUER", raising=False)
    with pytest.raises(RuntimeError, match="FPF_MEMBER_OIDC_ISSUER"):
        runpy.run_path(str(ENTRYPOINT))


@pytest.mark.parametrize(
    ("database_url", "origins", "deployment_host", "setting"),
    [
        (None, ORIGIN, None, "FPF_DATABASE_URL"),
        ("sqlite:///fpf.sqlite3", ORIGIN, None, "FPF_DATABASE_URL"),
        ("postgresql://", ORIGIN, None, "FPF_DATABASE_URL"),
        ("postgresql://user@db.example/test", None, None, "FPF_ALLOWED_ORIGINS"),
        ("postgresql://user@db.example/test", "https://*.example", None, "FPF_ALLOWED_ORIGINS"),
        ("postgresql://user@db.example/test", None, "bad.example/path", "VERCEL_URL"),
    ],
)
def test_entrypoint_requires_hosted_configuration(monkeypatch, tmp_path, database_url, origins, deployment_host, setting):
    local = tmp_path / "unused-local-data"
    monkeypatch.setenv("FPF_DATA_DIR", str(local))
    for key, value in (("FPF_DATABASE_URL", database_url), ("FPF_ALLOWED_ORIGINS", origins), ("VERCEL_URL", deployment_host)):
        if value is None:
            monkeypatch.delenv(key, raising=False)
        else:
            monkeypatch.setenv(key, value)

    with pytest.raises(RuntimeError, match=setting):
        runpy.run_path(str(ENTRYPOINT))
    assert not local.exists()


@pytest.fixture
def hosted_client(monkeypatch, tmp_path, postgres_url):
    monkeypatch.setenv("FPF_DATABASE_URL", postgres_url)
    monkeypatch.setenv("FPF_ALLOWED_ORIGINS", ORIGIN)
    monkeypatch.setenv("VERCEL_URL", "fpf-deployment.vercel.app")
    monkeypatch.setenv("VERCEL_PROJECT_PRODUCTION_URL", "fpf-production.example")
    local = tmp_path / "unused-local-data"
    monkeypatch.setenv("FPF_DATA_DIR", str(local))
    app = runpy.run_path(str(ENTRYPOINT))["app"]
    with TestClient(app, base_url=ORIGIN, raise_server_exceptions=False) as client:
        yield client
    assert not local.exists()


def test_generated_preview_url_can_be_the_only_approved_origin(monkeypatch, postgres_url):
    monkeypatch.setenv("FPF_DATABASE_URL", postgres_url)
    monkeypatch.setenv("VERCEL_URL", "fpf-deployment.vercel.app")
    monkeypatch.delenv("FPF_ALLOWED_ORIGINS", raising=False)
    with TestClient(runpy.run_path(str(ENTRYPOINT))["app"], base_url=GENERATED_ORIGIN) as client:
        denied = client.post("/clubs", headers={"Origin": ORIGIN}, data={"name": "Clube Rejeitado"})
        assert denied.status_code == 403
        created = client.post("/clubs", headers={"Origin": GENERATED_ORIGIN}, data={"name": "Beta FC"})
        assert created.status_code == 200 and "Beta FC" in created.text


def test_hosted_writes_must_target_their_approved_origin(hosted_client):
    # Even though both preview aliases are approved, they may not write across origins.
    forbidden = [
        (f"{ORIGIN}/clubs", []),
        (f"{ORIGIN}/clubs", [("Origin", "null")]),
        (f"{ORIGIN}/clubs", [("Origin", "https://other.example"), ("X-Forwarded-Host", "other.example")]),
        (f"{ORIGIN}/clubs", [("Origin", ORIGIN), ("Origin", "https://other.example")]),
        (f"{ORIGIN}/clubs", [("Origin", GENERATED_ORIGIN)]),
        ("https://other.example/clubs", [("Origin", ORIGIN), ("X-Forwarded-Host", "fpf-preview.example")]),
        ("https://fpf-production.example/clubs", [("Origin", "https://fpf-production.example")]),
    ]
    assert hosted_client.get("/api/clubs").json() == []
    for target, headers in forbidden:
        response = hosted_client.post(target, headers=headers, data={"name": "Clube Rejeitado"})
        assert response.status_code == 403
        assert response.headers["Cache-Control"] == PRIVATE
    assert hosted_client.get("/api/clubs").json() == []

    for origin, name in ((ORIGIN, "Alfa FC"), (GENERATED_ORIGIN, "Beta FC")):
        response = hosted_client.post(
            f"{origin}/clubs", headers={"Origin": origin}, data={"name": name}, follow_redirects=False,
        )
        assert response.status_code == 303
        assert response.headers["Cache-Control"] == PRIVATE
        assert name in hosted_client.get(response.headers["Location"]).text
    assert {club["name"] for club in hosted_client.get("/api/clubs").json()} == {"Alfa FC", "Beta FC"}


def test_hosted_pages_and_errors_are_private(hosted_client):
    @hosted_client.app.get("/unexpected-error")
    def fail():
        raise RuntimeError("Private failure details")

    document = hosted_client.get("/")
    assert document.status_code == 200 and document.headers["Cache-Control"] == PRIVATE
    assert "acesso privado" in document.text
    assets = html.fromstring(document.content).xpath("//link/@href | //script/@src")
    assert assets and all(url.startswith("/static/") for url in assets)

    for path, status in [
        ("/api/clubs", 200), ("/api/openapi.json", 200), ("/api/clubs/999/summary", 404),
        ("/api/docs", 404), ("/redoc", 404), ("/unexpected-error", 500),
    ]:
        response = hosted_client.get(path)
        assert response.status_code == status
        assert response.headers["Cache-Control"] == PRIVATE
        assert "Private failure details" not in response.text

    response = hosted_client.post("/clubs", headers={"Origin": ORIGIN})
    assert response.status_code == 422 and response.headers["Cache-Control"] == PRIVATE


def test_local_forms_and_api_docs_stay_available(tmp_path):
    with TestClient(create_app(tmp_path)) as client:
        assert "acesso local" in client.get("/").text
        assert client.get("/api/docs").status_code == 200
        response = client.post("/clubs", data={"name": "Beta FC"}, follow_redirects=False)
        assert response.status_code == 303
        assert "Beta FC" in client.get(response.headers["Location"]).text
