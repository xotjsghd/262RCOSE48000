import pytest

from mathtoon_engine.grade import grade, grade_value
from mathtoon_engine.schema import (
    FractionValue,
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


# --- practice problems: only right or wrong -------------------------------------


@pytest.mark.parametrize(
    ("input_type", "answer", "boxes", "result"),
    [
        (InputType.INTEGER, (8, 0, 1), ("8", "", ""), CORRECT),
        (InputType.INTEGER, (8, 0, 1), ("12", "", ""), GENERIC),
        (InputType.FRACTION, (1, 1, 5), ("", "6", "5"), CORRECT),
        (InputType.FRACTION, (1, 1, 5), ("1", "2", "10"), CORRECT),
        (InputType.FRACTION, (1, 1, 5), ("", "5", "6"), GENERIC),
    ],
)
def test_grade_value(input_type, answer, boxes, result):
    whole, num, den = answer
    graded = grade_value(
        input_type,
        FractionValue(whole=whole, num=num, den=den),
        RawAnswer(whole=boxes[0], num=boxes[1], den=boxes[2]),
    )
    assert graded.result == result and graded.rule is None


def test_grade_value_reports_invalid_input():
    graded = grade_value(InputType.INTEGER, FractionValue(whole=8), RawAnswer(num="1", den="2"))
    assert graded.result == INVALID and graded.invalid_reason == InvalidReason.NOT_A_NUMBER
