"""The learning path: units of lessons in order, read from content/path.json.

Story lessons play a published comic episode; practice and challenge lessons are code-made
problem sets (practice.make_practice). The backend reads this file for GET /path.
"""

from __future__ import annotations

from enum import StrEnum
from functools import cache
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, model_validator

from mathtoon_engine.rules import UNIT_KINDS
from mathtoon_engine.schema import ID_PATTERN, GenreId, ProblemKind, UnitId

REPO_ROOT = Path(__file__).resolve().parents[3]
PATH_FILE = REPO_ROOT / "content" / "path.json"
EPISODE_DIRS = (REPO_ROOT / "content" / "episodes", REPO_ROOT / "content")


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LessonType(StrEnum):
    STORY = "story"  # a comic episode
    PRACTICE = "practice"  # code-made problems
    CHALLENGE = "challenge"  # the unit's last lesson: every kind mixed; earns a star piece


class PathLesson(_Model):
    id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]*$")
    type: LessonType
    title: str | None = Field(default=None, max_length=30)  # story lessons use the episode title
    episode_id: str | None = Field(default=None, pattern=ID_PATTERN)
    kinds: list[ProblemKind] | None = None
    count: int | None = Field(default=None, ge=1, le=20)

    @model_validator(mode="after")
    def _fields_fit_the_type(self) -> PathLesson:
        if self.type == LessonType.STORY:
            if not self.episode_id or self.kinds or self.count:
                raise ValueError(f"{self.id}: a story lesson has an episode_id and no problems")
        elif self.episode_id or not self.kinds or not self.count or not self.title:
            raise ValueError(f"{self.id}: a {self.type} lesson needs title, kinds and count")
        return self


class PathUnit(_Model):
    id: UnitId
    grade: int = Field(ge=1, le=6)
    title: str = Field(min_length=1, max_length=30)
    genre: GenreId  # the world of the unit's comics, shown on the path banner
    standards: list[str] = Field(default_factory=list)  # 2022 curriculum codes, e.g. "6수01-08"
    lessons: list[PathLesson] = Field(min_length=1)

    @model_validator(mode="after")
    def _kinds_belong_to_the_unit(self) -> PathUnit:
        for lesson in self.lessons:
            stray = [k.value for k in lesson.kinds or [] if k not in UNIT_KINDS[self.id]]
            if stray:
                raise ValueError(f"{lesson.id}: kinds {stray} are not in {self.id}")
        return self


class ComingSoonUnit(_Model):
    grade: int = Field(ge=1, le=6)
    title: str = Field(min_length=1, max_length=30)


class LearningPath(_Model):
    daily_goal_xp: int = Field(ge=1)
    lesson_xp: int = Field(ge=0)  # for finishing any lesson
    perfect_bonus_xp: int = Field(ge=0)  # extra when no answer was wrong
    units: list[PathUnit] = Field(min_length=1)
    coming_soon: list[ComingSoonUnit] = Field(default_factory=list)  # shown locked

    @model_validator(mode="after")
    def _ids_are_unique(self) -> LearningPath:
        unit_ids = [unit.id for unit in self.units]
        lesson_ids = [lesson.id for unit in self.units for lesson in unit.lessons]
        if len(set(unit_ids)) != len(unit_ids):
            raise ValueError("a unit is listed twice")
        if len(set(lesson_ids)) != len(lesson_ids):
            raise ValueError("lesson ids must be unique across the path")
        return self

    def lesson(self, lesson_id: str) -> tuple[PathUnit, PathLesson]:
        for unit in self.units:
            for lesson in unit.lessons:
                if lesson.id == lesson_id:
                    return unit, lesson
        raise KeyError(lesson_id)

    def story_episode_ids(self) -> list[str]:
        return [
            lesson.episode_id
            for unit in self.units
            for lesson in unit.lessons
            if lesson.episode_id is not None
        ]


@cache
def load_path(file: Path = PATH_FILE) -> LearningPath:
    return LearningPath.model_validate_json(file.read_text(encoding="utf-8"))


def find_episode_file(episode_id: str) -> Path | None:
    """The content file holding the episode, if it is in the repository."""
    for folder in EPISODE_DIRS:
        for candidate in (folder / f"{episode_id}.json", folder / "sample_episode.json"):
            if not candidate.exists():
                continue
            if candidate.stem == episode_id or f'"id": "{episode_id}"' in candidate.read_text(
                encoding="utf-8"
            ):
                return candidate
    return None
