"""What the LLM writes, and how code turns it into an Episode.

The LLM never writes numbers that matter: operands, answers, and misconception values
come from `rules.Problem` and are filled in by `assemble_episode`.
"""

from __future__ import annotations

import json

from pydantic import BaseModel, ConfigDict, Field

from mathtoon_engine.rules import Problem, input_type_for
from mathtoon_engine.schema import (
    MAX_MAIN_CUTS,
    SCHEMA_VERSION,
    Cut,
    Episode,
    GenerationSpec,
    MisconceptionRuleId,
    Scene,
)


class _Draft(BaseModel):
    model_config = ConfigDict(extra="forbid")


class OutlineQuestion(_Draft):
    id: str
    situation: str = Field(min_length=1, max_length=200)  # where the numbers appear in the story
    correct_result: str = Field(min_length=1, max_length=200)  # what happens on a right answer
    mishap: str = Field(min_length=1, max_length=200)  # what goes wrong on a wrong answer


class Outline(_Draft):
    title: str = Field(min_length=1, max_length=40)
    summary: str = Field(min_length=1, max_length=100)
    beats: list[str] = Field(min_length=3, max_length=MAX_MAIN_CUTS)  # main-story beats in order
    questions: list[OutlineQuestion] = Field(min_length=1)


class DraftMisconception(_Draft):
    rule: MisconceptionRuleId
    cuts: list[Cut] = Field(min_length=1)


class DraftQuestion(_Draft):
    id: str
    misconceptions: list[DraftMisconception]
    correct: Scene
    generic: Scene
    explanation: Scene


class EpisodeDraft(_Draft):
    title: str = Field(min_length=1, max_length=40)
    summary: str = Field(min_length=1, max_length=100)
    cuts: list[Cut] = Field(min_length=1)
    questions: list[DraftQuestion] = Field(min_length=1)


def question_ids(problems: list[Problem]) -> list[str]:
    return [f"q{i}" for i in range(1, len(problems) + 1)]


def extract_json(text: str) -> str:
    """The JSON object in a model reply, tolerating code fences or stray prose around it."""
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end < start:
        raise ValueError("the reply contains no JSON object")
    return text[start : end + 1]


def check_outline(outline: Outline, problems: list[Problem]) -> None:
    expected = question_ids(problems)
    got = [q.id for q in outline.questions]
    if got != expected:
        raise ValueError(f"outline questions must be {expected}, got {got}")


def assemble_episode(
    spec: GenerationSpec,
    problems: list[Problem],
    draft: EpisodeDraft,
    *,
    model: str,
    prompt_version: str,
) -> Episode:
    """Merge the draft with the code-made numbers. Raises ValueError or ValidationError."""
    expected = question_ids(problems)
    got = [q.id for q in draft.questions]
    if got != expected:
        raise ValueError(f"questions must be {expected}, got {got}")

    questions = []
    for problem, drafted in zip(problems, draft.questions, strict=True):
        scenes = {branch.rule: branch for branch in drafted.misconceptions}
        wanted = list(problem.rule_answers)
        if len(scenes) != len(drafted.misconceptions) or set(scenes) != set(wanted):
            raise ValueError(
                f"{drafted.id}: write exactly one misconception scene for each of "
                f"{[r.value for r in wanted]}, got {[b.rule.value for b in drafted.misconceptions]}"
            )
        questions.append(
            {
                "id": drafted.id,
                "input_type": input_type_for(problem.operation),
                "operation": problem.operation,
                "operands": [o.model_dump() for o in problem.operands],
                "answer": problem.answer.model_dump(),
                "misconceptions": [
                    {
                        "rule": rule,
                        "value": problem.rule_answers[rule].model_dump(),
                        "cuts": [c.model_dump() for c in scenes[rule].cuts],
                    }
                    for rule in wanted
                ],
                "correct": drafted.correct.model_dump(),
                "generic": drafted.generic.model_dump(),
                "explanation": drafted.explanation.model_dump(),
            }
        )

    return Episode.model_validate(
        {
            "schema_version": SCHEMA_VERSION,
            "id": spec.episode_id,
            "unit": spec.unit,
            "genre": spec.genre,
            "title": draft.title,
            "summary": draft.summary,
            "meta": {"author": "llm", "model": model, "prompt_version": prompt_version},
            "cuts": [c.model_dump() for c in draft.cuts],
            "questions": questions,
        }
    )


def episode_to_draft(episode: Episode) -> dict:
    """An episode in draft form (used as the example in prompts)."""
    data = episode.model_dump(mode="json")
    questions = [
        {
            "id": q["id"],
            "misconceptions": [{"rule": m["rule"], "cuts": m["cuts"]} for m in q["misconceptions"]],
            "correct": q["correct"],
            "generic": q["generic"],
            "explanation": q["explanation"],
        }
        for q in data["questions"]
    ]
    return {
        "title": data["title"],
        "summary": data["summary"],
        "cuts": data["cuts"],
        "questions": questions,
    }


def dumps(data: object) -> str:
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))
