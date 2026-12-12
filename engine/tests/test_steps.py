"""Worked solutions made by code: Root's short steps with fraction bars."""

import random

import pytest

from mathtoon_engine.fraction import format_value
from mathtoon_engine.rules import UNIT_KINDS, generate_problem
from mathtoon_engine.schema import MAX_STEP_CHARS, FractionValue, Operation, ProblemKind
from mathtoon_engine.steps import solution_steps

K = ProblemKind
ADD, SUB, MUL, DIV = Operation.ADD, Operation.SUB, Operation.MUL, Operation.DIV
TO_DEN, LCD, MAX = Operation.TO_DEN, Operation.LCD, Operation.MAX
ALL_KINDS = [kind for kinds in UNIT_KINDS.values() for kind in kinds]


def fv(whole: int, num: int = 0, den: int = 1) -> FractionValue:
    return FractionValue(whole=whole, num=num, den=den)


def texts(operation, a, b) -> list[str]:
    return [step.text for step in solution_steps(operation, [a, b])]


@pytest.mark.parametrize("kind", ALL_KINDS)
def test_every_kind_gets_steps_that_end_with_the_answer(kind):
    for seed in range(50):
        problem = generate_problem(kind, random.Random(seed))
        steps = solution_steps(problem.operation, problem.operands)
        assert len(steps) >= 2
        assert steps[-1].text.endswith(f"답은 {format_value(problem.answer)}!")
        for step in steps:
            assert 0 < len(step.text) <= MAX_STEP_CHARS
            assert len(step.diagrams) <= 3


def test_addition_steps():
    assert texts(ADD, fv(0, 1, 2), fv(0, 1, 3)) == [
        "통분하면 1/2 = 3/6, 1/3 = 2/6",
        "분자끼리 더해: 3 + 2 = 5",
        "답은 5/6!",
    ]


def test_addition_steps_tidy_the_result():
    assert texts(ADD, fv(0, 3, 4), fv(0, 1, 2))[-1] == "정리하면 5/4 = 1 1/4. 답은 1 1/4!"


def test_mixed_subtraction_with_borrowing():
    assert texts(SUB, fv(3, 1, 6), fv(1, 2, 3)) == [
        "통분하면 3 1/6 = 3 1/6, 1 2/3 = 1 4/6",
        "분자가 모자라면 1을 빌려 와: 3 1/6 = 2 7/6",
        "자연수끼리 2 − 1 = 1, 분자끼리 7 − 4 = 3",
        "정리하면 1 3/6 = 1 1/2. 답은 1 1/2!",
    ]


def test_fraction_times_natural():
    assert texts(MUL, fv(0, 2, 5), fv(3)) == [
        "분자에 자연수를 곱해: 2/5 × 3 = 6/5",
        "정리하면 6/5 = 1 1/5. 답은 1 1/5!",
    ]


def test_mixed_times_mixed():
    assert texts(MUL, fv(1, 1, 2), fv(2, 1, 3)) == [
        "대분수를 가분수로 바꿔: 1 1/2 = 3/2, 2 1/3 = 7/3",
        "분자끼리 3 × 7 = 21, 분모끼리 2 × 3 = 6",
        "정리하면 21/6 = 3 1/2. 답은 3 1/2!",
    ]


def test_natural_divided_by_natural():
    assert texts(DIV, fv(3), fv(4)) == [
        "나누는 수가 분모, 나뉘는 수가 분자: 3 ÷ 4 = 3/4",
        "답은 3/4!",
    ]


def test_fraction_divided_by_natural():
    assert texts(DIV, fv(0, 4, 5), fv(2)) == [
        "분자를 나눠: 4 ÷ 2 = 2, 그래서 4/5 ÷ 2 = 2/5",
        "답은 2/5!",
    ]
    assert texts(DIV, fv(0, 3, 4), fv(2)) == [
        "나누기를 곱하기로 바꿔: 3/4 ÷ 2 = 3/4 × 1/2",
        "계산하면 3/8",
        "답은 3/8!",
    ]


def test_equivalent_fraction_steps():
    assert texts(TO_DEN, fv(0, 2, 3), fv(12)) == [
        "분모를 보면 3 × 4 = 12",
        "분자에도 똑같이 곱해: 2 × 4 = 8",
        "답은 8!",
    ]
    assert texts(TO_DEN, fv(0, 8, 12), fv(3)) == [
        "분모를 보면 12 ÷ 4 = 3",
        "분자도 똑같이 나눠: 8 ÷ 4 = 2",
        "답은 2!",
    ]


def test_smallest_common_denominator_steps():
    assert texts(LCD, fv(0, 1, 4), fv(0, 1, 6)) == [
        "4의 배수: 4, 8, 12",
        "6의 배수: 6, 12",
        "처음 겹치는 수가 가장 작은 공통분모. 답은 12!",
    ]


def test_compare_steps():
    assert texts(MAX, fv(0, 3, 4), fv(0, 5, 6)) == [
        "통분하면 3/4 = 9/12, 5/6 = 10/12",
        "분자를 비교하면 9 < 10",
        "답은 5/6!",
    ]


def test_steps_show_bars_on_a_common_grid():
    steps = solution_steps(ADD, [fv(0, 1, 2), fv(0, 1, 3)])
    bars = steps[0].diagrams
    assert [(bar.den, bar.shaded) for bar in bars] == [(6, 3), (6, 2)]
    assert [(bar.den, bar.shaded) for bar in steps[-1].diagrams] == [(6, 5)]


def test_equivalent_fraction_bars_show_the_same_amount():
    bars = solution_steps(TO_DEN, [fv(0, 2, 3), fv(12)])[1].diagrams
    assert [(bar.den, bar.shaded) for bar in bars] == [(3, 2), (12, 8)]


def test_no_bars_when_the_wholes_do_not_fit():
    # 45/10 needs four full bars and a half one: a lone half bar next to "4 1/2" would mislead
    assert solution_steps(MUL, [fv(0, 9, 10), fv(5)])[-1].diagrams == []
