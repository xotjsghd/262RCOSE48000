"""Idempotent demo data; existing passwords and edited content are preserved."""

import logging

from mathtoon_engine import Episode, check_episode
from pydantic import ValidationError
from sqlalchemy import select

from mathtoon_backend.auth import passwords
from mathtoon_backend.config import ROOT
from mathtoon_backend.db import Database
from mathtoon_backend.models import EpisodeRow, User

logger = logging.getLogger(__name__)


def seed(db: Database, student_password: str, admin_password: str):
    if not student_password or not admin_password:
        raise ValueError("Set SEED_STUDENT_PASSWORD and SEED_ADMIN_PASSWORD before seeding")
    episode = Episode.model_validate_json(
        (ROOT / "content/sample_episode.json").read_text(encoding="utf-8")
    )
    report = check_episode(episode)
    if not report.passed:
        raise ValueError("Sample episode failed engine checks")
    episodes = [(episode, report)]
    for path in sorted((ROOT / "content/episodes").glob("*.json")):
        try:
            demo = Episode.model_validate_json(path.read_text(encoding="utf-8"))
        except (ValidationError, UnicodeError):
            logger.warning("Skipping invalid demo episode: %s", path.name)
            continue
        demo_report = check_episode(demo)
        if demo_report.passed:
            episodes.append((demo, demo_report))
        else:
            logger.warning("Skipping demo episode that failed engine checks: %s", path.name)

    with db.transaction(write=True) as session:
        for username, role, password in (
            ("demo_student", "student", student_password),
            ("admin", "admin", admin_password),
        ):
            if session.scalar(select(User).where(User.username == username)) is None:
                session.add(
                    User(username=username, role=role, password_hash=passwords.hash(password))
                )
        for episode, report in episodes:
            if session.get(EpisodeRow, episode.id) is not None:
                continue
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
