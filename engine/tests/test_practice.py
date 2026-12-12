"""Practice lessons: code-made problems with no story (contest plan)."""

import random

import pytest

from mathtoon_engine.expressions import expression
from mathtoon_engine.fraction import format_value
from mathtoon_engine.practice import make_practice, practice_problems
from mathtoon_engine.rules import UNIT_KINDS
from mathtoon_engine.schema import InputType, ProblemKind, UnitId

K = ProblemKind


def test_practice_cycles_through_the_kinds_in_order():
    problems = practice_problems((K.EQUIV_UP, K.EQUIV_DOWN), 5, random.Random(1))
    assert [p.kind for p in problems] == [
        K.EQUIV_UP,
        K.EQUIV_DOWN,
        K.EQUIV_UP,
        K.EQUIV_DOWN,
        K.EQUIV_UP,
    ]


@pytest.mark.parametrize("unit", list(UnitId))
def test_a_unit_challenge_never_repeats_a_problem(unit):
    for seed in range(30):
        problems = practice_problems(UNIT_KINDS[unit], 10, random.Random(seed))
        keys = [(p.operation, *(v.model_dump_json() for v in p.operands)) for p in problems]
        assert len(problems) == 10 and len(set(keys)) == 10


def test_practice_is_deterministic_with_a_seed():
    kinds = UNIT_KINDS[UnitId.G6S1_FRAC_DIV]
    assert practice_problems(kinds, 5, random.Random(9)) == practice_problems(
        kinds, 5, random.Random(9)
    )


def test_practice_needs_kinds_and_a_count():
    with pytest.raises(ValueError):
        practice_problems((), 5, random.Random(0))
    with pytest.raises(ValueError):
        practice_problems((K.COMPARE,), 0, random.Random(0))


def test_practice_set_is_ready_to_send():
    problems = make_practice((K.MUL_PROPER_NAT, K.EQUIV_UP), 3, random.Random(2))
    assert [p.id for p in problems] == ["p1", "p2", "p3"]
    first, second = problems[0], problems[1]
    assert first.expression == expression(first.operation, first.operands)
    assert first.instruction == "계산해 보세요." and first.input_type == InputType.FRACTION
    assert second.input_type == InputType.INTEGER and second.expression.endswith(
        f"= □/{second.operands[1].whole}"
    )
    assert first.steps[-1].text.endswith(f"답은 {format_value(first.answer)}!")
    student = first.to_student().model_dump()
    assert "answer" not in student and "steps" not in student
    assert student["expression"] == first.expression
