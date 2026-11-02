"""HTTP contracts used to generate the frontend's OpenAPI types."""

from typing import Literal

from mathtoon_engine import Episode, RawAnswer, StudentEpisode
from mathtoon_engine.schema import (
    CheckReport,
    FractionValue,
    GenreId,
    GradeResult,
    LLMUsage,
    UnitId,
)
from pydantic import BaseModel, ConfigDict, Field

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


class PlayCompleted(BaseModel):
    play_id: str
    completed_at: str


class ProgressItem(BaseModel):
    episode_id: str
    completed_at: str


class Progress(BaseModel):
    completed_episodes: list[ProgressItem]


class GenerationBody(Body):
    unit: UnitId
    genre: GenreId
    question_count: int = Field(default=2, ge=1, le=3)
    notes: str | None = Field(default=None, max_length=200)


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
