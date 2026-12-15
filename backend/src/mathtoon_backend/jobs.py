"""In-process MVP jobs, with persisted results and restart recovery."""

from mathtoon_engine import GenerationSpec, generate_episode
from sqlalchemy import select

from mathtoon_backend.db import Database
from mathtoon_backend.models import EpisodeRow, GenerationJob, UsageRow


def failure_report(message: str):
    return {
        "passed": False,
        "issues": [{"code": "generation_failed", "severity": "error", "message": message}],
    }


CHECKS_FAILED = "Generation failed automatic checks; inspect the check report"


def _failure_reason(result) -> str:
    # No comic came out (LLM unreachable, out of credit, bad output): the engine's message says why.
    if result.episode is None:
        for issue in result.report.issues:
            if issue.code == "generation_failed":
                return issue.message
    return CHECKS_FAILED


def recover_interrupted_jobs(db: Database):
    # Run once at startup with a single Uvicorn worker; there is no durable queue in the MVP.
    with db.transaction(write=True) as session:
        for job in session.scalars(select(GenerationJob).where(GenerationJob.status == "running")):
            job.status = "failed"
            job.error = "Generation interrupted by server restart; create a new job"
            episode = session.get(EpisodeRow, job.episode_id)
            episode.status = "check_failed"
            episode.check_report = failure_report(job.error)


def run_generation(db: Database, job_id: str, spec: GenerationSpec):
    # Never hold a SQLite transaction during an LLM request.
    try:
        result = generate_episode(spec)
    except Exception:
        # Unexpected engine failures must not strand the job or expose provider credentials.
        with db.transaction(write=True) as session:
            job = session.get(GenerationJob, job_id)
            job.status = "failed"
            job.error = "Unexpected generation failure"
            episode = session.get(EpisodeRow, job.episode_id)
            episode.status = "check_failed"
            episode.check_report = failure_report(job.error)
        return

    with db.transaction(write=True) as session:
        job = session.get(GenerationJob, job_id)
        episode = session.get(EpisodeRow, job.episode_id)
        passed = result.episode is not None and result.report.passed
        episode.content = result.episode.model_dump(mode="json") if result.episode else None
        episode.check_report = result.report.model_dump(mode="json")
        episode.status = "in_review" if passed else "check_failed"
        job.status = "succeeded" if passed else "failed"
        job.error = None if passed else _failure_reason(result)
        session.add(UsageRow(job_id=job.id, **result.usage.model_dump()))
