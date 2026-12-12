"""Path states, streaks and XP: pure functions behind GET /path and lesson rewards."""

from datetime import UTC, datetime

from mathtoon_engine.path import load_path

from mathtoon_backend.progress import (
    continue_lesson,
    kst_day,
    lesson_states,
    star_units,
    streak_days,
)

PATH = load_path()
ALL_LESSONS = {lesson.id for unit in PATH.units for lesson in unit.lessons}


def test_kst_day_turns_at_midnight_in_korea():
    assert kst_day(datetime(2026, 12, 7, 14, 59, tzinfo=UTC)) == "2026-12-07"
    assert kst_day(datetime(2026, 12, 7, 15, 0, tzinfo=UTC)) == "2026-12-08"


def test_streak_counts_days_in_a_row_up_to_today_or_yesterday():
    days = {"2026-12-05", "2026-12-06", "2026-12-07"}
    assert streak_days(days, today="2026-12-07") == 3
    assert streak_days(days, today="2026-12-08") == 3  # today not played yet: still alive
    assert streak_days(days, today="2026-12-09") == 0  # a day skipped
    assert streak_days({"2026-12-01", "2026-12-03"}, today="2026-12-03") == 1
    assert streak_days(set(), today="2026-12-03") == 0


def test_first_lesson_of_every_unit_is_open():
    states = lesson_states(PATH, done=set(), available=ALL_LESSONS)
    for unit in PATH.units:
        assert [states[lesson.id] for lesson in unit.lessons] == ["open"] + ["locked"] * 4


def test_lessons_open_in_order_inside_a_unit():
    states = lesson_states(PATH, done={"mul-1", "mul-2"}, available=ALL_LESSONS)
    assert [states[f"mul-{n}"] for n in range(1, 6)] == ["done", "done", "open", "locked", "locked"]


def test_an_unavailable_story_does_not_block_its_unit():
    available = ALL_LESSONS - {"div-1"}
    states = lesson_states(PATH, done=set(), available=available)
    assert states["div-1"] == "locked" and states["div-2"] == "open"


def test_star_piece_when_every_lesson_of_a_unit_is_done():
    done = {f"div-{n}" for n in range(1, 6)} | {"mul-1"}
    assert star_units(PATH, done, ALL_LESSONS) == ["g6s1_frac_div"]


def test_continue_goes_on_in_the_last_unit_played():
    states = lesson_states(PATH, done={"mul-1"}, available=ALL_LESSONS)
    assert continue_lesson(PATH, states, last_lesson_id="mul-1") == "mul-2"


def test_continue_falls_back_to_the_first_open_lesson():
    done = {f"div-{n}" for n in range(1, 6)}
    states = lesson_states(PATH, done=done, available=ALL_LESSONS)
    assert continue_lesson(PATH, states, last_lesson_id="div-5") == "equiv-1"
    states = lesson_states(PATH, done=set(), available=ALL_LESSONS)
    assert continue_lesson(PATH, states, last_lesson_id=None) == "equiv-1"
    states = lesson_states(PATH, done=ALL_LESSONS, available=ALL_LESSONS)
    assert continue_lesson(PATH, states, last_lesson_id="div-5") is None
