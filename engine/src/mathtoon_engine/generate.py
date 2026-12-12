"""Generate one episode: numbers (code) → outline (LLM) → draft (LLM) → assemble → checks.

`generate_episode` never raises for LLM or content problems. It returns `episode=None` with a
`generation_failed` issue when no valid episode came out, or the last valid episode with its
failing check report when the retries ran out.
"""

from __future__ import annotations

import random
from collections.abc import Callable

from pydantic import BaseModel, ValidationError

from mathtoon_engine import prompts
from mathtoon_engine.checks import check_episode
from mathtoon_engine.draft import (
    EpisodeDraft,
    Outline,
    assemble_episode,
    check_outline,
    extract_json,
)
from mathtoon_engine.llm import (
    ChatMessage,
    LLMClient,
    LLMConfigError,
    LLMRequest,
    LLMSettings,
    Task,
    UsageMeter,
    create_client,
)
from mathtoon_engine.rules import Problem, generate_problems
from mathtoon_engine.schema import (
    CheckIssue,
    CheckReport,
    CheckSeverity,
    Episode,
    GenerationResult,
    GenerationSpec,
)

MAX_RETRIES = 2  # extra attempts per step after the first one
MAX_ERROR_CHARS = 4000


class GenerationFailed(Exception):
    pass


def _failed(message: str, usage: UsageMeter) -> GenerationResult:
    issue = CheckIssue(code="generation_failed", severity=CheckSeverity.ERROR, message=message)
    return GenerationResult(
        episode=None, report=CheckReport(issues=[issue]), usage=usage.to_usage()
    )


def _error_text(error: Exception) -> str:
    return str(error)[:MAX_ERROR_CHARS]


def _ask[T, M: BaseModel](
    client: LLMClient,
    usage: UsageMeter,
    *,
    task: Task,
    system: str,
    prompt: str,
    model_type: type[M],
    context: dict,
    accept: Callable[[M], tuple[T, list[str]]],
) -> T:
    """Ask, parse, and retry with feedback.

    `accept` turns a parsed output into (value, problems); no problems means done. When every
    attempt still has problems, returns the last value that parsed, or raises GenerationFailed
    if none did.
    """
    messages = [ChatMessage("user", prompt)]
    last_value: T | None = None
    problems: list[str] = []

    for _ in range(1 + MAX_RETRIES):
        request = LLMRequest(
            task=task,
            system=system,
            messages=tuple(messages),
            json_schema=model_type.model_json_schema(),
            context=context,
        )
        response = client.complete(request)
        usage.add(response)
        try:
            value, problems = accept(model_type.model_validate_json(extract_json(response.text)))
        except (ValueError, ValidationError) as error:
            problems = [_error_text(error)]
        else:
            last_value = value
            if not problems:
                return value
        messages += [
            ChatMessage("assistant", response.text),
            ChatMessage("user", prompts.retry_prompt(problems)),
        ]

    if last_value is None:
        raise GenerationFailed(f"{task} still invalid after {1 + MAX_RETRIES} attempts: {problems}")
    return last_value


def _accept_outline(problems: list[Problem]) -> Callable[[Outline], tuple[Outline, list[str]]]:
    def accept(outline: Outline) -> tuple[Outline, list[str]]:
        check_outline(outline, problems)
        return outline, []

    return accept


def _accept_draft(
    spec: GenerationSpec, problems: list[Problem], model: str
) -> Callable[[EpisodeDraft], tuple[tuple[Episode, CheckReport], list[str]]]:
    def accept(draft: EpisodeDraft) -> tuple[tuple[Episode, CheckReport], list[str]]:
        episode = assemble_episode(
            spec, problems, draft, model=model, prompt_version=prompts.PROMPT_VERSION
        )
        report = check_episode(episode)
        errors = [
            f"[{issue.code}] {issue.path}: {issue.message}"
            for issue in report.issues
            if issue.severity == CheckSeverity.ERROR
        ]
        return (episode, report), errors

    return accept


def generate_episode(
    spec: GenerationSpec,
    client: LLMClient | None = None,
    settings: LLMSettings | None = None,
) -> GenerationResult:
    usage = UsageMeter(model=client.model if client else "unknown", settings=settings)
    try:
        if client is None:
            settings = settings or LLMSettings.from_env()
            client = create_client(settings)
            usage = UsageMeter(model=client.model, settings=settings)
    except LLMConfigError as error:
        return _failed(f"LLM settings: {error}", usage)

    try:
        problems = generate_problems(
            spec.unit, spec.question_count, random.Random(spec.seed), kinds=spec.kinds
        )
    except (ValueError, RuntimeError) as error:
        return _failed(f"problem generation: {error}", usage)
    system = prompts.system_prompt(spec.genre)

    try:
        outline = _ask(
            client,
            usage,
            task="outline",
            system=system,
            prompt=prompts.outline_prompt(spec, problems),
            model_type=Outline,
            context={"spec": spec, "problems": problems},
            accept=_accept_outline(problems),
        )
        episode, report = _ask(
            client,
            usage,
            task="episode",
            system=system,
            prompt=prompts.episode_prompt(spec, problems, outline),
            model_type=EpisodeDraft,
            context={"spec": spec, "problems": problems, "outline": outline},
            accept=_accept_draft(spec, problems, client.model),
        )
    except GenerationFailed as error:
        return _failed(str(error), usage)
    except Exception as error:  # provider errors: network, auth, rate limits, not implemented
        return _failed(f"LLM call failed: {type(error).__name__}: {error}", usage)

    return GenerationResult(episode=episode, report=report, usage=usage.to_usage())
