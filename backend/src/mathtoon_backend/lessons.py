"""Path lessons over the database: states, rewards and progress for one student."""

from datetime import datetime

from mathtoon_engine.path import LearningPath, LessonType
from mathtoon_engine.schema import UNIT_LABELS
from sqlalchemy import select

from mathtoon_backend.models import EpisodeRow, LessonCompletion
from mathtoon_backend.progress import (
    continue_lesson,
    kst_day,
    lesson_states,
    star_units,
    streak_days,
)


def published_titles(session, path: LearningPath) -> dict[str, str]:
    """Titles of the path's comics that students can play."""
    rows = session.scalars(
        select(EpisodeRow).where(
            EpisodeRow.id.in_(path.story_episode_ids()), EpisodeRow.status == "published"
        )
    )
    return {row.id: row.content["title"] for row in rows}


def available_lessons(path: LearningPath, titles: dict[str, str]) -> set[str]:
    return {
        lesson.id
        for unit in path.units
        for lesson in unit.lessons
        if lesson.type != LessonType.STORY or lesson.episode_id in titles
    }


def _completions(session, student_id: str) -> list[LessonCompletion]:
    return list(
        session.scalars(
            select(LessonCompletion)
            .where(LessonCompletion.student_id == student_id)
            .order_by(LessonCompletion.completed_at, LessonCompletion.id)
        )
    )


def summary(session, path: LearningPath, student_id: str, today: str) -> dict:
    completions = _completions(session, student_id)
    done = {c.lesson_id for c in completions}
    available = available_lessons(path, published_titles(session, path))
    return {
        "xp_total": sum(c.xp for c in completions),
        "xp_today": sum(c.xp for c in completions if c.day == today),
        "daily_goal_xp": path.daily_goal_xp,
        "streak_days": streak_days({c.day for c in completions}, today),
        "star_pieces": len(star_units(path, done, available)),
    }


def path_view(session, path: LearningPath, student_id: str, today: str) -> dict:
    completions = _completions(session, student_id)
    done = {c.lesson_id for c in completions}
    titles = published_titles(session, path)
    available = available_lessons(path, titles)
    states = lesson_states(path, done, available)
    stars = set(star_units(path, done, available))
    last = completions[-1].lesson_id if completions else None
    return {
        "units": [
            {
                "id": unit.id,
                "grade": unit.grade,
                "title": unit.title,
                "label": UNIT_LABELS[unit.id],
                "genre": unit.genre,
                "standards": unit.standards,
                "star_piece": unit.id.value in stars,
                "lessons": [
                    {
                        "id": lesson.id,
                        "type": lesson.type,
                        "title": lesson.title or titles.get(lesson.episode_id, "준비 중인 만화"),
                        "episode_id": lesson.episode_id,
                        "count": lesson.count,
                        "state": states[lesson.id],
                    }
                    for lesson in unit.lessons
                ],
            }
            for unit in path.units
        ],
        "coming_soon": [item.model_dump() for item in path.coming_soon],
        "continue_lesson_id": continue_lesson(path, states, last),
        "progress": summary(session, path, student_id, today),
    }


def lesson_state(session, path: LearningPath, student_id: str, lesson_id: str) -> str:
    done = {c.lesson_id for c in _completions(session, student_id)}
    available = available_lessons(path, published_titles(session, path))
    return lesson_states(path, done, available)[lesson_id]


def story_lesson_id(path: LearningPath, episode_id: str) -> str | None:
    for unit in path.units:
        for lesson in unit.lessons:
            if lesson.episode_id == episode_id:
                return lesson.id
    return None


def reward(session, path: LearningPath, completion: LessonCompletion, today: str) -> dict:
    return {
        "lesson_id": completion.lesson_id,
        "xp_earned": completion.xp,
        "perfect": completion.perfect,
        "star_piece": completion.star_piece,
        "progress": summary(session, path, completion.student_id, today),
    }


def complete_lesson(
    session,
    path: LearningPath,
    *,
    student_id: str,
    lesson_id: str,
    source_id: str,
    perfect: bool,
    moment: datetime,
) -> LessonCompletion:
    """Record a finished lesson once per play or practice run, with its XP and star piece."""
    existing = session.scalar(
        select(LessonCompletion).where(LessonCompletion.source_id == source_id)
    )
    if existing is not None:
        return existing
    available = available_lessons(path, published_titles(session, path))
    done_before = {c.lesson_id for c in _completions(session, student_id)}
    stars_before = set(star_units(path, done_before, available))
    stars_after = set(star_units(path, done_before | {lesson_id}, available))
    unit, _ = path.lesson(lesson_id)
    completion = LessonCompletion(
        student_id=student_id,
        lesson_id=lesson_id,
        source_id=source_id,
        xp=path.lesson_xp + (path.perfect_bonus_xp if perfect else 0),
        perfect=perfect,
        star_piece=unit.id.value in stars_after - stars_before,
        day=kst_day(moment),
        completed_at=moment.isoformat().replace("+00:00", "Z"),
    )
    session.add(completion)
    session.flush()
    return completion
