"""Idempotent demo data; existing passwords, records and admin edits are preserved.

Content files are the source of truth for demo episodes the admin never edited (version 1):
after `git pull`, rerunning the seed (or restarting the server) brings in their new text.
"""

import logging
from typing import NamedTuple

from mathtoon_engine import Episode, check_episode
from pydantic import ValidationError
from sqlalchemy import select

from mathtoon_backend.auth import passwords
from mathtoon_backend.config import ROOT
from mathtoon_backend.db import Database
from mathtoon_backend.models import EpisodeRow, User

logger = logging.getLogger(__name__)


class SeedResult(NamedTuple):
    added: int
    refreshed: int


def seed(db: Database, student_password: str, admin_password: str) -> SeedResult:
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
        added = refreshed = 0
        for episode, report in episodes:
            content = episode.model_dump(mode="json")
            row = session.get(EpisodeRow, episode.id)
            if row is None:
                session.add(
                    EpisodeRow(
                        id=episode.id,
                        unit=episode.unit,
                        genre=episode.genre,
                        status="published",
                        version=1,
                        content=content,
                        check_report=report.model_dump(mode="json"),
                    )
                )
                added += 1
            elif row.version == 1 and row.content != content:
                # Never edited by the admin (an edit raises the version): follow the file.
                # Plays keep their own snapshot, and the status the admin chose stays.
                row.content = content
                row.unit, row.genre = episode.unit, episode.genre
                row.check_report = report.model_dump(mode="json")
                refreshed += 1
    return SeedResult(added, refreshed)
