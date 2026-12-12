"""The learning path (content/path.json): 4 units × 5 lessons, Duolingo style."""

import pytest
from pydantic import ValidationError

from mathtoon_engine.checks import check_episode
from mathtoon_engine.path import LearningPath, LessonType, find_episode_file, load_path
from mathtoon_engine.rules import UNIT_KINDS
from mathtoon_engine.schema import Episode, UnitId

LESSON_ORDER = [
    LessonType.STORY,
    LessonType.PRACTICE,
    LessonType.PRACTICE,
    LessonType.STORY,
    LessonType.CHALLENGE,
]


@pytest.fixture(scope="module")
def path() -> LearningPath:
    return load_path()


def test_path_has_the_four_units_in_curriculum_order(path):
    assert [unit.id for unit in path.units] == list(UnitId)
    assert [unit.grade for unit in path.units] == [5, 5, 5, 6]
    assert path.daily_goal_xp == 30 and path.lesson_xp == 10 and path.perfect_bonus_xp == 5
    assert len(path.coming_soon) >= 3


def test_every_unit_has_five_lessons(path):
    for unit in path.units:
        assert [lesson.type for lesson in unit.lessons] == LESSON_ORDER
        practice = [lesson for lesson in unit.lessons if lesson.type == LessonType.PRACTICE]
        assert all(lesson.count == 5 for lesson in practice)
        challenge = unit.lessons[-1]
        assert challenge.count == 10 and tuple(challenge.kinds) == UNIT_KINDS[unit.id]


def test_story_lessons_point_at_checked_episodes_of_their_unit(path):
    for unit in path.units:
        for lesson in unit.lessons:
            if lesson.type != LessonType.STORY:
                continue
            file = find_episode_file(lesson.episode_id)
            assert file is not None, lesson.episode_id
            episode = Episode.model_validate_json(file.read_text(encoding="utf-8"))
            assert episode.unit == unit.id
            assert check_episode(episode).passed, lesson.episode_id


def test_lesson_lookup(path):
    unit, lesson = path.lesson("mul-3")
    assert unit.id == UnitId.G5S2_FRAC_MUL and lesson.type == LessonType.PRACTICE
    with pytest.raises(KeyError):
        path.lesson("nope-1")


def _data(path: LearningPath) -> dict:
    return path.model_dump(mode="json")


def test_story_lessons_need_an_episode(path):
    data = _data(path)
    data["units"][0]["lessons"][0]["episode_id"] = None
    with pytest.raises(ValidationError):
        LearningPath.model_validate(data)


def test_practice_kinds_must_belong_to_the_unit(path):
    data = _data(path)
    data["units"][0]["lessons"][1]["kinds"] = ["add_proper"]
    with pytest.raises(ValidationError):
        LearningPath.model_validate(data)


def test_lesson_ids_are_unique(path):
    data = _data(path)
    data["units"][1]["lessons"][0]["id"] = data["units"][0]["lessons"][0]["id"]
    with pytest.raises(ValidationError):
        LearningPath.model_validate(data)
