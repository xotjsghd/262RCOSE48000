"""Idempotent demo data; existing passwords and edited content are preserved."""

from mathtoon_engine import Episode, check_episode
from sqlalchemy import select

from mathtoon_backend.auth import passwords
from mathtoon_backend.config import ROOT
from mathtoon_backend.db import Database
from mathtoon_backend.models import EpisodeRow, User


def seed(db: Database, student_password: str, admin_password: str):
    if not student_password or not admin_password:
        raise ValueError("Set SEED_STUDENT_PASSWORD and SEED_ADMIN_PASSWORD before seeding")
    episode = Episode.model_validate_json(
        (ROOT / "content/sample_episode.json").read_text(encoding="utf-8")
    )
    report = check_episode(episode)
    if not report.passed:
        raise ValueError("Sample episode failed engine checks")
    with db.transaction(write=True) as session:
        for username, role, password in (
            ("demo_student", "student", student_password),
            ("admin", "admin", admin_password),
        ):
            if session.scalar(select(User).where(User.username == username)) is None:
                session.add(
                    User(username=username, role=role, password_hash=passwords.hash(password))
                )
        if session.get(EpisodeRow, episode.id) is None:
            session.add(
                EpisodeRow(
                    id=episode.id,
                    unit=episode.unit,
                    genre=episode.genre,
                    status="published",
                    version=1,
                    content=episode.model_dump(mode="json"),
                    check_report=report.model_dump(mode="json"),
                )
            )
