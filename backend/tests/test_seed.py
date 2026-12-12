from fastapi.testclient import TestClient
from mathtoon_engine import Episode
from sqlalchemy import func, select

from mathtoon_backend.app import create_app
from mathtoon_backend.config import ROOT, Settings
from mathtoon_backend.models import EpisodeRow, User
from mathtoon_backend.seed import seed

BASE = "/api/v1"
DEMO = "g5s1-dungeon-002"
SECRET = "test-only-secret-that-is-at-least-32-characters"


def file_content(episode_id):
    path = ROOT / "content/episodes" / f"{episode_id}.json"
    return Episode.model_validate_json(path.read_text(encoding="utf-8")).model_dump(mode="json")


def content_ids():
    return {"g5s1-dungeon-001"} | {p.stem for p in (ROOT / "content/episodes").glob("*.json")}


def test_seed_refreshes_demo_episodes_the_admin_never_edited(app):
    with app.state.db.transaction(write=True) as session:
        row = session.get(EpisodeRow, DEMO)
        row.content = {**row.content, "title": "예전 제목"}
        row.status = "rejected"

    result = seed(app.state.db, "x", "x")

    assert result.refreshed == 1
    assert result.added == 0
    with app.state.db.transaction() as session:
        row = session.get(EpisodeRow, DEMO)
        assert row.content == file_content(DEMO)
        assert row.version == 1
        assert row.check_report["passed"]
        assert row.status == "rejected"


def test_seed_keeps_episodes_the_admin_edited(client, app, headers):
    detail = client.get(f"{BASE}/admin/episodes/{DEMO}", headers=headers["admin"]).json()
    edited = {**detail["episode"], "title": "관리자가 고친 제목"}
    response = client.put(
        f"{BASE}/admin/episodes/{DEMO}", headers=headers["admin"], json={"episode": edited}
    )
    assert response.status_code == 200, response.text

    result = seed(app.state.db, "x", "x")

    assert result.refreshed == 0
    with app.state.db.transaction() as session:
        row = session.get(EpisodeRow, DEMO)
        assert row.content["title"] == "관리자가 고친 제목"
        assert row.version == 2


def test_server_startup_seeds_when_seed_passwords_are_set(tmp_path, monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "fake")
    settings = Settings(
        database_url=f"sqlite:///{tmp_path / 'fresh.db'}",
        auth_secret=SECRET,
        seed_student_password="student-start-password",
        seed_admin_password="admin-start-password",
    )
    app = create_app(settings)

    with TestClient(app) as client:
        login = client.post(
            f"{BASE}/auth/login",
            json={"username": "demo_student", "password": "student-start-password"},
        )
        assert login.status_code == 200, login.text
        with app.state.db.transaction() as session:
            rows = session.scalars(select(EpisodeRow)).all()
            assert {row.id for row in rows} == content_ids()
            assert all(row.status == "published" for row in rows)


def test_server_startup_without_seed_passwords_adds_nothing(tmp_path, monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "fake")
    settings = Settings(database_url=f"sqlite:///{tmp_path / 'empty.db'}", auth_secret=SECRET)
    app = create_app(settings)

    with TestClient(app):
        with app.state.db.transaction() as session:
            assert session.scalar(select(func.count()).select_from(User)) == 0
            assert session.scalar(select(func.count()).select_from(EpisodeRow)) == 0


def test_settings_read_seed_passwords_from_the_environment(monkeypatch):
    monkeypatch.setenv("AUTH_SECRET", SECRET)
    monkeypatch.setenv("SEED_STUDENT_PASSWORD", "env-student")
    monkeypatch.setenv("SEED_ADMIN_PASSWORD", "env-admin")

    settings = Settings.from_env()

    assert settings.seed_student_password == "env-student"
    assert settings.seed_admin_password == "env-admin"
