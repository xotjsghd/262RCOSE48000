import pytest

from mathtoon_engine.grade import grade
from mathtoon_engine.schema import (
    GradeResultType,
    InputType,
    InvalidReason,
    MisconceptionRuleId,
    RawAnswer,
)

CORRECT = GradeResultType.CORRECT
MISCONCEPTION = GradeResultType.MISCONCEPTION
GENERIC = GradeResultType.GENERIC
INVALID = GradeResultType.INVALID
COMBINE = MisconceptionRuleId.COMBINE_NUM_DEN
NOT_SCALED = MisconceptionRuleId.NUM_NOT_SCALED
BORROW = MisconceptionRuleId.BORROW_AS_TEN


@pytest.mark.parametrize(
    ("question_id", "boxes", "result", "rule"),
    [
        # q1: 1/2 + 1/3 = 5/6
        ("q1", ("", "5", "6"), CORRECT, None),
        ("q1", ("", "10", "12"), CORRECT, None),
        ("q1", ("", "2", "5"), MISCONCEPTION, COMBINE),
        ("q1", ("", "2", "6"), MISCONCEPTION, NOT_SCALED),
        ("q1", ("", "1", "3"), MISCONCEPTION, NOT_SCALED),  # same value as 2/6
        ("q1", ("", "3", "5"), GENERIC, None),
        ("q1", ("1", "", ""), GENERIC, None),
        # q2: 3 1/6 - 1 2/3 = 1 1/2
        ("q2", ("1", "1", "2"), CORRECT, None),
        ("q2", ("1", "3", "6"), CORRECT, None),
        ("q2", ("", "3", "2"), CORRECT, None),  # improper
        ("q2", ("2", "1", "6"), MISCONCEPTION, BORROW),
        ("q2", ("1", "7", "6"), MISCONCEPTION, BORROW),
        ("q2", ("1", "5", "6"), MISCONCEPTION, NOT_SCALED),
        ("q2", ("2", "", ""), GENERIC, None),
    ],
)
def test_grade_sample(sample, question_id, boxes, result, rule):
    whole, num, den = boxes
    graded = grade(sample.question(question_id), RawAnswer(whole=whole, num=num, den=den))
    assert graded.result == result
    assert graded.rule == rule
    assert graded.invalid_reason is None


@pytest.mark.parametrize(
    ("boxes", "reason"),
    [
        (("", "", ""), InvalidReason.EMPTY),
        (("", "5", ""), InvalidReason.INCOMPLETE),
        (("", "5", "0"), InvalidReason.ZERO_DENOMINATOR),
        (("x", "", ""), InvalidReason.NOT_A_NUMBER),
    ],
)
def test_grade_invalid(sample, boxes, reason):
    whole, num, den = boxes
    graded = grade(sample.question("q1"), RawAnswer(whole=whole, num=num, den=den))
    assert graded.result == INVALID
    assert graded.invalid_reason == reason
    assert graded.rule is None


def test_grade_integer_question(sample):
    question = sample.question("q1").model_copy(
        update={
            "input_type": InputType.INTEGER,
            "answer": sample.question("q1").answer.model_copy(update={"num": 0, "whole": 1}),
        }
    )
    assert grade(question, RawAnswer(whole="1")).result == CORRECT
    assert grade(question, RawAnswer(whole="2")).result == GENERIC
    invalid = grade(question, RawAnswer(whole="1", num="1", den="2"))
    assert invalid.invalid_reason == InvalidReason.NOT_A_NUMBER
