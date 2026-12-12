"""Learning-path rules: which lessons are open, streaks by Korean day, star pieces.

Pure functions over the path and a student's completions, so they are easy to test.
"""

from collections.abc import Iterable
from datetime import date, datetime, timedelta, timezone

from mathtoon_engine.path import LearningPath

KST = timezone(timedelta(hours=9))  # Korea has no daylight saving time


def kst_day(moment: datetime) -> str:
    return moment.astimezone(KST).date().isoformat()


def streak_days(days: Iterable[str], today: str) -> int:
    """Days in a row with a finished lesson, ending today or (not played yet today) yesterday."""
    played = set(days)
    day = date.fromisoformat(today)
    if day.isoformat() not in played:
        day -= timedelta(days=1)
    count = 0
    while day.isoformat() in played:
        count += 1
        day -= timedelta(days=1)
    return count


def lesson_states(path: LearningPath, done: set[str], available: set[str]) -> dict[str, str]:
    """done | open | locked per lesson.

    The first lesson of every unit is open; the next one opens when the one before is done.
    A lesson that is not available (its comic is not published) stays locked and is skipped.
    """
    states = {}
    for unit in path.units:
        previous_done = True
        for lesson in unit.lessons:
            if lesson.id in done:
                states[lesson.id] = "done"
            elif lesson.id in available and previous_done:
                states[lesson.id] = "open"
            else:
                states[lesson.id] = "locked"
            if lesson.id in available:
                previous_done = lesson.id in done
    return states


def star_units(path: LearningPath, done: set[str], available: set[str]) -> list[str]:
    """Units whose available lessons are all done: one star piece each."""
    return [
        unit.id.value
        for unit in path.units
        if all(lesson.id in done for lesson in unit.lessons if lesson.id in available)
        and any(lesson.id in done for lesson in unit.lessons)
    ]


def continue_lesson(
    path: LearningPath, states: dict[str, str], last_lesson_id: str | None
) -> str | None:
    """The lesson behind "이어서 하기": next open lesson in the unit last played, else the first."""
    if last_lesson_id is not None:
        unit, _ = path.lesson(last_lesson_id)
        for lesson in unit.lessons:
            if states[lesson.id] == "open":
                return lesson.id
    for unit in path.units:
        for lesson in unit.lessons:
            if states[lesson.id] == "open":
                return lesson.id
    return None
