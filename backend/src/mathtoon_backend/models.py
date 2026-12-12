"""Persistence models; play snapshots preserve the version used for grading."""

from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import JSON, CheckConstraint, ForeignKey, Numeric, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def new_id():
    return uuid4().hex


def now():
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint("role IN ('student', 'admin')"),)
    id: Mapped[str] = mapped_column(primary_key=True, default=new_id)
    username: Mapped[str] = mapped_column(unique=True)
    password_hash: Mapped[str]
    role: Mapped[str]


class EpisodeRow(Base):
    __tablename__ = "episodes"
    __table_args__ = (
        CheckConstraint(
            "status IN ('generating','check_failed','in_review','published','rejected')"
        ),
        CheckConstraint("version >= 1"),
    )
    id: Mapped[str] = mapped_column(primary_key=True)
    unit: Mapped[str]
    genre: Mapped[str]
    status: Mapped[str] = mapped_column(index=True)
    version: Mapped[int] = mapped_column(default=1)
    content: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    check_report: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[str] = mapped_column(default=now)
    updated_at: Mapped[str] = mapped_column(default=now, onupdate=now)


class GenerationJob(Base):
    __tablename__ = "generation_jobs"
    __table_args__ = (CheckConstraint("status IN ('running','succeeded','failed')"),)
    id: Mapped[str] = mapped_column(primary_key=True, default=new_id)
    episode_id: Mapped[str] = mapped_column(ForeignKey("episodes.id"), index=True)
    status: Mapped[str]
    error: Mapped[str | None]
    created_at: Mapped[str] = mapped_column(default=now)


class UsageRow(Base):
    __tablename__ = "llm_usage"
    job_id: Mapped[str] = mapped_column(ForeignKey("generation_jobs.id"), primary_key=True)
    model: Mapped[str]
    calls: Mapped[int]
    input_tokens: Mapped[int]
    output_tokens: Mapped[int]
    cost_usd: Mapped[Decimal | None] = mapped_column(Numeric(18, 8), nullable=True)


class Play(Base):
    __tablename__ = "plays"
    id: Mapped[str] = mapped_column(primary_key=True, default=new_id)
    student_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    episode_id: Mapped[str] = mapped_column(ForeignKey("episodes.id"), index=True)
    episode_version: Mapped[int]
    episode_snapshot: Mapped[dict] = mapped_column(JSON)
    started_at: Mapped[str] = mapped_column(default=now)
    completed_at: Mapped[str | None]


class Attempt(Base):
    __tablename__ = "attempts"
    __table_args__ = (
        UniqueConstraint("play_id", "question_id", "attempt_no"),
        CheckConstraint("attempt_no IN (1, 2)"),
        CheckConstraint("result IN ('correct', 'misconception', 'generic')"),
    )
    id: Mapped[str] = mapped_column(primary_key=True, default=new_id)
    play_id: Mapped[str] = mapped_column(ForeignKey("plays.id"), index=True)
    question_id: Mapped[str]
    attempt_no: Mapped[int]
    raw_input: Mapped[dict] = mapped_column(JSON)
    result: Mapped[str]
    rule: Mapped[str | None]
    created_at: Mapped[str] = mapped_column(default=now)


class PracticeSession(Base):
    """One run of a practice or challenge lesson; problems (with answers) stay on the server."""

    __tablename__ = "practice_sessions"
    id: Mapped[str] = mapped_column(primary_key=True, default=new_id)
    student_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    lesson_id: Mapped[str]
    problems: Mapped[list] = mapped_column(JSON)  # PracticeProblem dumps
    started_at: Mapped[str] = mapped_column(default=now)
    completed_at: Mapped[str | None]


class PracticeAttempt(Base):
    __tablename__ = "practice_attempts"
    __table_args__ = (
        UniqueConstraint("practice_id", "problem_id", "attempt_no"),
        CheckConstraint("attempt_no IN (1, 2)"),
        CheckConstraint("result IN ('correct', 'generic')"),
    )
    id: Mapped[str] = mapped_column(primary_key=True, default=new_id)
    practice_id: Mapped[str] = mapped_column(ForeignKey("practice_sessions.id"), index=True)
    problem_id: Mapped[str]
    attempt_no: Mapped[int]
    raw_input: Mapped[dict] = mapped_column(JSON)
    result: Mapped[str]
    created_at: Mapped[str] = mapped_column(default=now)


class LessonCompletion(Base):
    """A finished lesson on the path: one per play or practice run (source_id)."""

    __tablename__ = "lesson_completions"
    id: Mapped[str] = mapped_column(primary_key=True, default=new_id)
    student_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    lesson_id: Mapped[str]
    source_id: Mapped[str] = mapped_column(unique=True)  # play id or practice id
    xp: Mapped[int]
    perfect: Mapped[bool]
    star_piece: Mapped[bool] = mapped_column(default=False)  # this completion finished the unit
    day: Mapped[str] = mapped_column(index=True)  # Korean date, for streaks and daily XP
    completed_at: Mapped[str]
