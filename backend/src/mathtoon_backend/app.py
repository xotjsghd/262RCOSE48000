"""FastAPI application factory: uvicorn mathtoon_backend.app:create_app --factory."""

from contextlib import asynccontextmanager
from decimal import Decimal
from typing import Annotated

import jwt
from fastapi import APIRouter, BackgroundTasks, Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from mathtoon_engine import CheckReport, Episode, GenerationSpec, check_episode, grade
from mathtoon_engine.schema import GENRE_LABELS, UNIT_LABELS, GenreId, UnitId
from sqlalchemy import func, select
from starlette.exceptions import HTTPException

from mathtoon_backend import schemas as api
from mathtoon_backend.auth import DUMMY_HASH, decode_token, issue_token, passwords
from mathtoon_backend.config import Settings
from mathtoon_backend.db import Database
from mathtoon_backend.jobs import recover_interrupted_jobs, run_generation
from mathtoon_backend.models import (
    Attempt,
    EpisodeRow,
    GenerationJob,
    Play,
    UsageRow,
    User,
    new_id,
    now,
)


class APIError(Exception):
    def __init__(self, status: int, code: str, message: str):
        self.status, self.code, self.message = status, code, message


bearer = HTTPBearer(auto_error=False)


def require_role(*roles):
    def authorize(
        request: Request,
        credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    ) -> User:
        if credentials is None:
            raise APIError(401, "unauthorized", "A bearer token is required")
        try:
            user_id = decode_token(credentials.credentials, request.app.state.settings)
        except jwt.InvalidTokenError:
            raise APIError(401, "unauthorized", "Invalid or expired token") from None
        with request.app.state.db.transaction() as session:
            user = session.get(User, user_id)
            if user is None:
                raise APIError(401, "unauthorized", "Unknown account")
            if user.role not in roles:
                required = " or ".join(roles)
                raise APIError(403, "forbidden", f"The {required} role is required")
            return user

    return authorize


Student = Annotated[User, Depends(require_role("student"))]
Admin = Annotated[User, Depends(require_role("admin"))]
CatalogUser = Annotated[User, Depends(require_role("student", "admin"))]

EPISODE_ID_PREFIXES = {
    GenreId.DUNGEON_ADVENTURE: "g5s1-dungeon-",
    GenreId.MAGIC_SHOP: "g5s1-shop-",
    GenreId.SCHOOL_MISCHIEF: "g5s1-school-",
}


def get_episode(session, episode_id, *, published=False):
    row = session.get(EpisodeRow, episode_id)
    if row is None or (published and row.status != "published"):
        raise APIError(404, "not_found", "Episode not found")
    return row


def get_play(session, play_id, student_id):
    play = session.get(Play, play_id)
    if play is None:
        raise APIError(404, "not_found", "Play not found")
    if play.student_id != student_id:
        raise APIError(403, "forbidden", "This play belongs to another student")
    return play


def admin_detail(row):
    return {
        "id": row.id,
        "status": row.status,
        "version": row.version,
        "episode": row.content,
        "check_report": CheckReport(issues=row.check_report["issues"])
        if row.check_report
        else None,
    }


def resolved(attempts):
    return bool(attempts) and (attempts[-1].result == "correct" or len(attempts) >= 2)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    db = Database(settings.database_url)

    @asynccontextmanager
    async def lifespan(app):
        db.initialize()
        recover_interrupted_jobs(db)
        yield
        db.engine.dispose()

    app = FastAPI(title="MathToon API", version="0.1.0", lifespan=lifespan)
    app.state.settings = settings
    app.state.db = db

    @app.exception_handler(APIError)
    async def api_error(request, error):
        return JSONResponse(
            {"error": {"code": error.code, "message": error.message}},
            status_code=error.status,
            headers={"WWW-Authenticate": "Bearer"} if error.status == 401 else None,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, error):
        malformed = any(e["type"] == "json_invalid" for e in error.errors())
        # Field locations only: rejected inputs may contain passwords or private text.
        fields = sorted({".".join(map(str, e["loc"])) for e in error.errors()})
        return await api_error(
            request,
            APIError(
                400 if malformed else 422,
                "bad_request" if malformed else "validation_error",
                "Invalid fields: " + ", ".join(fields),
            ),
        )

    @app.exception_handler(HTTPException)
    async def http_error(request, error):
        codes = {400: "bad_request", 401: "unauthorized", 403: "forbidden", 404: "not_found"}
        return await api_error(
            request,
            APIError(
                error.status_code, codes.get(error.status_code, "http_error"), str(error.detail)
            ),
        )

    @app.exception_handler(Exception)
    async def internal_error(request, error):
        return await api_error(request, APIError(500, "internal_error", "Internal server error"))

    router = APIRouter(
        prefix="/api/v1",
        responses={
            code: {"model": api.ErrorResponse} for code in (400, 401, 403, 404, 409, 422, 500)
        },
    )

    @router.post("/auth/login", response_model=api.LoginResponse, tags=["auth"])
    def login(body: api.LoginBody):
        with db.transaction() as session:
            user = session.scalar(select(User).where(User.username == body.username))
            valid = passwords.verify(body.password, user.password_hash if user else DUMMY_HASH)
            if not user or not valid:
                raise APIError(401, "unauthorized", "Invalid username or password")
            return {"access_token": issue_token(user.id, settings), "role": user.role}

    @router.get("/catalog", response_model=api.Catalog, tags=["student", "admin"])
    def catalog(user: CatalogUser):
        return {
            "units": [{"id": key, "label": label} for key, label in UNIT_LABELS.items()],
            "genres": [{"id": key, "label": label} for key, label in GENRE_LABELS.items()],
        }

    @router.get("/episodes", response_model=list[api.EpisodeSummary], tags=["student"])
    def episodes(student: Student, unit: UnitId | None = None, genre: GenreId | None = None):
        with db.transaction() as session:
            query = select(EpisodeRow).where(EpisodeRow.status == "published")
            if unit is not None:
                query = query.where(EpisodeRow.unit == unit)
            if genre is not None:
                query = query.where(EpisodeRow.genre == genre)
            completed = set(
                session.scalars(
                    select(Play.episode_id).where(
                        Play.student_id == student.id, Play.completed_at.is_not(None)
                    )
                )
            )
            return [
                {
                    "id": row.id,
                    "unit": row.unit,
                    "genre": row.genre,
                    "title": row.content["title"],
                    "summary": row.content["summary"],
                    "version": row.version,
                    "completed": row.id in completed,
                }
                for row in session.scalars(query.order_by(EpisodeRow.id))
            ]

    @router.get("/episodes/{episode_id}", response_model=api.StudentDetail, tags=["student"])
    def episode_detail(episode_id: str, student: Student):
        with db.transaction() as session:
            row = get_episode(session, episode_id, published=True)
            return {
                "version": row.version,
                "episode": Episode.model_validate(row.content).to_student(),
            }

    @router.post(
        "/episodes/{episode_id}/plays",
        status_code=201,
        response_model=api.PlayCreated,
        tags=["student"],
    )
    def start_play(episode_id: str, student: Student):
        with db.transaction(write=True) as session:
            episode = get_episode(session, episode_id, published=True)
            play = Play(
                student_id=student.id,
                episode_id=episode.id,
                episode_version=episode.version,
                episode_snapshot=episode.content,
            )
            session.add(play)
            session.flush()
            return {
                "play_id": play.id,
                "episode_id": episode.id,
                "episode_version": episode.version,
            }

    @router.post(
        "/plays/{play_id}/questions/{question_id}/attempts",
        response_model=api.AttemptResponse,
        tags=["student"],
    )
    def attempt(play_id: str, question_id: str, body: api.AttemptBody, student: Student):
        with db.transaction(write=True) as session:
            play = get_play(session, play_id, student.id)
            if play.completed_at:
                raise APIError(409, "play_completed", "The play is completed")
            try:
                question = Episode.model_validate(play.episode_snapshot).question(question_id)
            except KeyError:
                raise APIError(404, "not_found", "Question not found") from None
            previous = list(
                session.scalars(
                    select(Attempt)
                    .where(Attempt.play_id == play.id, Attempt.question_id == question_id)
                    .order_by(Attempt.attempt_no)
                )
            )
            if resolved(previous):
                raise APIError(409, "question_already_resolved", "Question is already resolved")
            result = grade(question, body.input)
            number = len(previous)
            next_step = None
            if result.result != "invalid":
                number += 1
                next_step = (
                    "continue"
                    if result.result == "correct"
                    else "retry"
                    if number == 1
                    else "explanation"
                )
                session.add(
                    Attempt(
                        play_id=play.id,
                        question_id=question_id,
                        attempt_no=number,
                        raw_input=body.input.model_dump(),
                        result=result.result,
                        rule=result.rule,
                    )
                )
            return api.AttemptResponse(
                **result.model_dump(),
                attempt_no=number,
                next=next_step,
                answer=question.answer if next_step in ("continue", "explanation") else None,
            )

    @router.post("/plays/{play_id}/complete", response_model=api.PlayCompleted, tags=["student"])
    def complete(play_id: str, student: Student):
        with db.transaction(write=True) as session:
            play = get_play(session, play_id, student.id)
            if not play.completed_at:
                episode = Episode.model_validate(play.episode_snapshot)
                attempts = list(
                    session.scalars(
                        select(Attempt)
                        .where(Attempt.play_id == play.id)
                        .order_by(Attempt.attempt_no)
                    )
                )
                if any(
                    not resolved([a for a in attempts if a.question_id == q.id])
                    for q in episode.questions
                ):
                    raise APIError(409, "questions_unresolved", "Resolve all questions first")
                play.completed_at = now()
            return {"play_id": play.id, "completed_at": play.completed_at}

    @router.get("/me/progress", response_model=api.Progress, tags=["student"])
    def progress(student: Student):
        with db.transaction() as session:
            rows = session.execute(
                select(Play.episode_id, func.max(Play.completed_at))
                .where(Play.student_id == student.id, Play.completed_at.is_not(None))
                .group_by(Play.episode_id)
                .order_by(Play.episode_id)
            )
            return {
                "completed_episodes": [
                    {"episode_id": eid, "completed_at": date} for eid, date in rows
                ]
            }

    @router.post(
        "/admin/generation-jobs", status_code=202, response_model=api.JobCreated, tags=["admin"]
    )
    def generate(body: api.GenerationBody, background: BackgroundTasks, admin: Admin):
        with db.transaction(write=True) as session:
            spent = session.scalar(select(func.sum(UsageRow.cost_usd))) or Decimal("0")
            if spent >= settings.llm_budget_usd:
                raise APIError(409, "budget_exceeded", "The LLM budget has been reached")
            episode_id = EPISODE_ID_PREFIXES[body.genre] + new_id()
            session.add(
                EpisodeRow(
                    id=episode_id, unit=body.unit, genre=body.genre, status="generating", version=1
                )
            )
            session.flush()
            job = GenerationJob(episode_id=episode_id, status="running")
            session.add(job)
            session.flush()
            job_id = job.id
        spec = GenerationSpec(episode_id=episode_id, **body.model_dump())
        background.add_task(run_generation, db, job_id, spec)
        return {"job_id": job_id, "episode_id": episode_id, "status": "running"}

    @router.get("/admin/generation-jobs/{job_id}", response_model=api.JobDetail, tags=["admin"])
    def job_detail(job_id: str, admin: Admin):
        with db.transaction() as session:
            job = session.get(GenerationJob, job_id)
            if job is None:
                raise APIError(404, "not_found", "Job not found")
            episode = get_episode(session, job.episode_id)
            usage = session.get(UsageRow, job_id)
            return {
                "job_id": job.id,
                "episode_id": job.episode_id,
                "status": job.status,
                "episode_status": episode.status,
                "error": job.error,
                "usage": {
                    field: getattr(usage, field)
                    for field in ("model", "calls", "input_tokens", "output_tokens", "cost_usd")
                }
                if usage
                else None,
            }

    @router.get("/admin/episodes", response_model=list[api.AdminSummary], tags=["admin"])
    def admin_episodes(admin: Admin, status: api.EpisodeStatus | None = None):
        with db.transaction() as session:
            query = select(EpisodeRow)
            if status:
                query = query.where(EpisodeRow.status == status)
            return [
                {
                    "id": row.id,
                    "title": row.content["title"] if row.content else None,
                    "unit": row.unit,
                    "genre": row.genre,
                    "status": row.status,
                    "version": row.version,
                    "check_passed": bool(row.check_report and row.check_report["passed"]),
                    "updated_at": row.updated_at,
                }
                for row in session.scalars(query.order_by(EpisodeRow.created_at, EpisodeRow.id))
            ]

    @router.get("/admin/episodes/{episode_id}", response_model=api.AdminDetail, tags=["admin"])
    def admin_episode(episode_id: str, admin: Admin):
        with db.transaction() as session:
            return admin_detail(get_episode(session, episode_id))

    @router.put("/admin/episodes/{episode_id}", response_model=api.AdminDetail, tags=["admin"])
    def edit(episode_id: str, body: api.EditBody, admin: Admin):
        if body.episode.id != episode_id:
            raise APIError(400, "bad_request", "Episode id must match the URL")
        with db.transaction(write=True) as session:
            row = get_episode(session, episode_id)
            if row.status == "generating":
                raise APIError(409, "episode_generating", "Generation is still running")
            report = check_episode(body.episode)
            row.content = body.episode.model_dump(mode="json")
            row.unit, row.genre = body.episode.unit, body.episode.genre
            row.check_report = report.model_dump(mode="json")
            row.version += 1
            row.status = "in_review" if report.passed else "check_failed"
            return admin_detail(row)

    @router.post(
        "/admin/episodes/{episode_id}/publish", response_model=api.AdminDetail, tags=["admin"]
    )
    def publish(episode_id: str, admin: Admin):
        with db.transaction(write=True) as session:
            row = get_episode(session, episode_id)
            if row.status != "in_review" or not row.check_report or not row.check_report["passed"]:
                raise APIError(
                    409, "not_publishable", "Episode must be in review with passing checks"
                )
            row.status = "published"
            return admin_detail(row)

    @router.post(
        "/admin/episodes/{episode_id}/reject", response_model=api.AdminDetail, tags=["admin"]
    )
    def reject(episode_id: str, admin: Admin):
        with db.transaction(write=True) as session:
            row = get_episode(session, episode_id)
            if row.status not in ("in_review", "check_failed"):
                raise APIError(409, "not_rejectable", "Episode cannot be rejected in this state")
            row.status = "rejected"
            return admin_detail(row)

    app.include_router(router)
    return app
