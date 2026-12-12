"""Grade one student input against a question (DECISIONS.md §8)."""

from __future__ import annotations

from mathtoon_engine.fraction import parse_answer
from mathtoon_engine.schema import (
    FractionValue,
    GradeResult,
    GradeResultType,
    InputType,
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


def grade_value(input_type: InputType, answer: FractionValue, raw: RawAnswer) -> GradeResult:
    """Grade a practice problem: correct, wrong (generic), or invalid input."""
    value = parse_answer(raw, input_type)
    if isinstance(value, InvalidReason):
        return GradeResult(result=GradeResultType.INVALID, invalid_reason=value)
    if value == answer.to_fraction():
        return GradeResult(result=GradeResultType.CORRECT)
    return GradeResult(result=GradeResultType.GENERIC)
