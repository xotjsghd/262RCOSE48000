"""Grade one student input against a question (DECISIONS.md §8)."""

from __future__ import annotations

from mathtoon_engine.fraction import parse_answer
from mathtoon_engine.schema import (
    GradeResult,
    GradeResultType,
    InvalidReason,
    Question,
    RawAnswer,
)


def grade(question: Question, raw: RawAnswer) -> GradeResult:
    value = parse_answer(raw, question.input_type)
    if isinstance(value, InvalidReason):
        return GradeResult(result=GradeResultType.INVALID, invalid_reason=value)

    if value == question.answer.to_fraction():
        return GradeResult(result=GradeResultType.CORRECT)
    for branch in question.misconceptions:
        if value == branch.value.to_fraction():
            return GradeResult(result=GradeResultType.MISCONCEPTION, rule=branch.rule)
    return GradeResult(result=GradeResultType.GENERIC)
