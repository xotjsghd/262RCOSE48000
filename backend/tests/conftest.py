from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from mathtoon_backend.app import create_app
from mathtoon_backend.auth import issue_token
from mathtoon_backend.config import Settings
from mathtoon_backend.models import User
from mathtoon_backend.seed import seed


@pytest.fixture
def settings(tmp_path):
    return Settings(
        database_url=f"sqlite:///{tmp_path / 'test.db'}",
        auth_secret="test-only-secret-that-is-at-least-32-characters",
        llm_budget_usd=Decimal("20"),
    )


@pytest.fixture
def app(settings, monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "fake")
    app = create_app(settings)
    app.state.db.initialize()
    seed(app.state.db, "student-test-password", "admin-test-password")
    return app


@pytest.fixture
def client(app):
    with TestClient(app) as client:
        yield client


@pytest.fixture
def headers(app, settings):
    with app.state.db.transaction() as session:
        return {
            user.role: {"Authorization": "Bearer " + issue_token(user.id, settings)}
            for user in session.scalars(select(User))
        }
