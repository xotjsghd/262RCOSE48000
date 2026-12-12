"""HTTP contracts used to generate the frontend's OpenAPI types."""

from typing import Literal

from mathtoon_engine import Episode, RawAnswer, StudentEpisode
from mathtoon_engine.path import LessonType
from mathtoon_engine.rules import UNIT_KINDS
from mathtoon_engine.schema import (
    CheckReport,
    FractionValue,
    GenreId,
    GradeResult,
    InputType,
    LLMUsage,
    ProblemKind,
    SolutionStep,
    SpokenAnswer,
    StudentPracticeProblem,
    UnitId,
)
from pydantic import BaseModel, ConfigDict, Field, model_validator

EpisodeStatus = Literal["generating", "check_failed", "in_review", "published", "rejected"]
JobStatus = Literal["running", "succeeded", "failed"]


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LoginBody(Body):
    username: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1, max_length=1024)


class LoginResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    role: Literal["student", "admin"]


class CatalogItem(BaseModel):
    id: str
    label: str


class Catalog(BaseModel):
    units: list[CatalogItem]
    genres: list[CatalogItem]


class EpisodeSummary(BaseModel):
    id: str
    unit: UnitId
    genre: GenreId
    title: str
    summary: str
    version: int
    completed: bool


class StudentDetail(BaseModel):
    version: int
    episode: StudentEpisode


class PlayCreated(BaseModel):
    play_id: str
    episode_id: str
    episode_version: int


class AttemptBody(Body):
    input: RawAnswer


class AttemptResponse(GradeResult):
    attempt_no: int
    next: Literal["continue", "retry", "explanation"] | None
    answer: FractionValue | None


class ProgressSummary(BaseModel):
    xp_total: int
    xp_today: int
    daily_goal_xp: int
    streak_days: int  # Korean days in a row with a finished lesson
    star_pieces: int  # finished units (4 make the whole star)


class Reward(BaseModel):
    """What finishing a lesson earned; shown on the lesson-done screen."""

    lesson_id: str
    xp_earned: int
    perfect: bool  # no wrong answer
    star_piece: bool  # this lesson finished its unit for the first time
    progress: ProgressSummary


class PlayCompleted(BaseModel):
    play_id: str
    completed_at: str
    reward: Reward | None  # None when the episode is not a lesson on the path


class ProgressItem(BaseModel):
    episode_id: str
    completed_at: str


class Progress(ProgressSummary):
    completed_episodes: list[ProgressItem]


LessonState = Literal["done", "open", "locked"]


class PathLessonView(BaseModel):
    id: str
    type: LessonType
    title: str
    episode_id: str | None
    count: int | None  # problems in a practice or challenge lesson
    state: LessonState


class PathUnitView(BaseModel):
    id: UnitId
    grade: int
    title: str
    label: str  # e.g. "5-1 약분과 통분"
    genre: GenreId
    standards: list[str]
    star_piece: bool
    lessons: list[PathLessonView]


class ComingSoonView(BaseModel):
    grade: int
    title: str


class PathView(BaseModel):
    units: list[PathUnitView]
    coming_soon: list[ComingSoonView]
    continue_lesson_id: str | None  # the lesson behind "이어서 하기"
    progress: ProgressSummary


class PracticeStarted(BaseModel):
    practice_id: str
    lesson_id: str
    type: LessonType
    title: str
    problems: list[StudentPracticeProblem]


class PracticeAttemptResponse(GradeResult):
    attempt_no: int
    # continue: go on; retry_later: ask this problem again at the end; None: input not graded
    next: Literal["continue", "retry_later"] | None
    answer: FractionValue | None
    steps: list[SolutionStep] | None


class PracticeCompleted(BaseModel):
    practice_id: str
    completed_at: str
    correct_first: int  # problems right on the first try
    total: int
    reward: Reward


class SpeechBody(Body):
    texts: list[str] = Field(min_length=1, max_length=10)  # recognizer alternatives, best first
    input_type: InputType

    @model_validator(mode="after")
    def _short_texts(self):
        if any(len(text) > 200 for text in self.texts):
            raise ValueError("each text must be 200 characters or fewer")
        return self


class SpokenAnswerResponse(SpokenAnswer):
    pass


class GenerationBody(Body):
    unit: UnitId
    genre: GenreId
    question_count: int = Field(default=2, ge=1, le=3)
    notes: str | None = Field(default=None, max_length=600)
    kinds: list[ProblemKind] | None = None  # one per question; None = the unit's default plan

    @model_validator(mode="after")
    def _kinds_fit(self):
        if self.kinds is None:
            return self
        if len(self.kinds) != self.question_count:
            raise ValueError("give one kind per question")
        if any(kind not in UNIT_KINDS[self.unit] for kind in self.kinds):
            raise ValueError("every kind must belong to the unit")
        return self


class JobCreated(BaseModel):
    job_id: str
    episode_id: str
    status: JobStatus


class JobDetail(JobCreated):
    episode_status: EpisodeStatus
    error: str | None
    usage: LLMUsage | None


class AdminSummary(BaseModel):
    id: str
    title: str | None
    unit: UnitId
    genre: GenreId
    status: EpisodeStatus
    version: int
    check_passed: bool
    updated_at: str


class AdminDetail(BaseModel):
    id: str
    status: EpisodeStatus
    version: int
    episode: Episode | None
    check_report: CheckReport | None


class EditBody(Body):
    episode: Episode


class ErrorDetail(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    error: ErrorDetail
