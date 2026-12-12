"""Operations and problem kinds beyond addition and subtraction (contest plan: 4 fraction units)."""

import random
from fractions import Fraction
from math import gcd, lcm

import pytest

from mathtoon_engine.expressions import expression, instruction
from mathtoon_engine.rules import (
    KIND_OPERATION,
    MAX_COMMON_DEN,
    UNIT_KINDS,
    UNIT_PLANS,
    ProblemKind,
    applicable_rules,
    correct_value,
    generate_problem,
    generate_problems,
    input_type_for,
    make_problem,
)
from mathtoon_engine.schema import FractionValue, InputType, Operation, UnitId

K = ProblemKind
ADD, SUB, MUL, DIV = Operation.ADD, Operation.SUB, Operation.MUL, Operation.DIV
TO_DEN, LCD, MAX = Operation.TO_DEN, Operation.LCD, Operation.MAX


def fv(whole: int, num: int = 0, den: int = 1) -> FractionValue:
    return FractionValue(whole=whole, num=num, den=den)


# --- values ---------------------------------------------------------------------


@pytest.mark.parametrize(
    ("operation", "a", "b", "expected"),
    [
        (MUL, fv(0, 2, 5), fv(3), Fraction(6, 5)),
        (MUL, fv(0, 2, 3), fv(0, 3, 4), Fraction(1, 2)),
        (MUL, fv(1, 1, 2), fv(2, 1, 3), Fraction(7, 2)),
        (DIV, fv(0, 4, 5), fv(2), Fraction(2, 5)),
        (DIV, fv(3), fv(4), Fraction(3, 4)),
        (DIV, fv(2, 1, 4), fv(3), Fraction(3, 4)),
        (TO_DEN, fv(0, 2, 3), fv(12), Fraction(8)),
        (TO_DEN, fv(0, 8, 12), fv(3), Fraction(2)),
        (LCD, fv(0, 1, 4), fv(0, 1, 6), Fraction(12)),
        (MAX, fv(0, 3, 4), fv(0, 5, 6), Fraction(5, 6)),
        (MAX, fv(0, 5, 6), fv(0, 3, 4), Fraction(5, 6)),
    ],
)
def test_correct_value_for_every_operation(operation, a, b, expected):
    assert correct_value(operation, a, b) == expected


@pytest.mark.parametrize(
    ("operation", "input_type"),
    [
        (ADD, InputType.FRACTION),
        (SUB, InputType.FRACTION),
        (MUL, InputType.FRACTION),
        (DIV, InputType.FRACTION),
        (MAX, InputType.FRACTION),
        (TO_DEN, InputType.INTEGER),
        (LCD, InputType.INTEGER),
    ],
)
def test_input_type_follows_the_operation(operation, input_type):
    assert input_type_for(operation) == input_type


@pytest.mark.parametrize("operation", [MUL, DIV, TO_DEN, LCD, MAX])
def test_misconception_rules_only_cover_addition_and_subtraction(operation):
    assert applicable_rules(operation, fv(0, 1, 2), fv(0, 1, 3)) == {}


def test_make_problem_for_a_new_operation():
    problem = make_problem(MUL, fv(0, 2, 5), fv(3))
    assert problem is not None
    assert problem.answer == fv(1, 1, 5)
    assert problem.rule_answers == {}


def test_make_problem_rejects_a_non_integer_answer_for_integer_input():
    assert make_problem(TO_DEN, fv(0, 2, 3), fv(10)) is None  # 2/3 = □/10 has no whole answer


def test_make_problem_rejects_equal_values_to_compare():
    assert make_problem(MAX, fv(0, 1, 2), fv(0, 2, 4)) is None


# --- text -----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("operation", "a", "b", "text"),
    [
        (ADD, fv(0, 1, 2), fv(0, 1, 3), "1/2 + 1/3 = □"),
        (SUB, fv(3, 1, 6), fv(1, 2, 3), "3 1/6 − 1 2/3 = □"),
        (MUL, fv(0, 2, 5), fv(3), "2/5 × 3 = □"),
        (DIV, fv(3), fv(4), "3 ÷ 4 = □"),
        (TO_DEN, fv(0, 2, 3), fv(12), "2/3 = □/12"),
        (TO_DEN, fv(0, 8, 12), fv(3), "8/12 = □/3"),
        (LCD, fv(0, 1, 4), fv(0, 1, 6), "1/4, 1/6"),
        (MAX, fv(0, 3, 4), fv(0, 5, 6), "3/4, 5/6"),
    ],
)
def test_expression(operation, a, b, text):
    assert expression(operation, [a, b]) == text


def test_instruction_names_the_task():
    assert instruction(ADD) == instruction(DIV) == "계산해 보세요."
    assert instruction(TO_DEN) == "□ 안에 알맞은 수를 써넣으세요."
    assert instruction(LCD) == "가장 작은 공통분모를 구하세요."
    assert instruction(MAX) == "더 큰 분수를 쓰세요."


# --- generation -----------------------------------------------------------------


def _proper(value: FractionValue) -> bool:
    return value.whole == 0 and 0 < value.num < value.den and gcd(value.num, value.den) == 1


def _mixed(value: FractionValue) -> bool:
    return value.whole >= 1 and 0 < value.num < value.den and gcd(value.num, value.den) == 1


def _natural(value: FractionValue) -> bool:
    return value.num == 0 and value.den == 1 and value.whole >= 1


SHAPES = {
    K.EQUIV_UP: lambda a, b: (
        _proper(a) and _natural(b) and b.whole % a.den == 0 and a.den < b.whole <= MAX_COMMON_DEN
    ),
    K.EQUIV_DOWN: lambda a, b: (
        a.whole == 0
        and 0 < a.num < a.den <= MAX_COMMON_DEN
        and gcd(a.num, a.den) > 1
        and _natural(b)
        and b.whole == a.den // gcd(a.num, a.den)
    ),
    K.COMMON_DEN: lambda a, b: (
        _proper(a)
        and _proper(b)
        and a.den != b.den
        and gcd(a.den, b.den) > 1
        and lcm(a.den, b.den) <= MAX_COMMON_DEN
    ),
    K.COMPARE: lambda a, b: (
        _proper(a)
        and _proper(b)
        and a.den != b.den
        and a.to_fraction() != b.to_fraction()
        and lcm(a.den, b.den) <= MAX_COMMON_DEN
    ),
    K.MUL_PROPER_NAT: lambda a, b: _proper(a) and _natural(b) and 2 <= b.whole <= 6,
    K.MUL_MIXED_NAT: lambda a, b: _mixed(a) and a.whole <= 3 and _natural(b) and 2 <= b.whole <= 4,
    K.MUL_PROPER_PROPER: lambda a, b: _proper(a) and _proper(b) and a.den * b.den <= MAX_COMMON_DEN,
    K.MUL_MIXED_MIXED: lambda a, b: (
        _mixed(a)
        and _mixed(b)
        and a.whole <= 2
        and b.whole <= 2
        and a.den * b.den <= MAX_COMMON_DEN
    ),
    K.DIV_NAT_NAT: lambda a, b: (
        _natural(a) and _natural(b) and b.whole >= 2 and a.whole % b.whole != 0
    ),
    K.DIV_PROPER_NAT: lambda a, b: (
        _proper(a) and _natural(b) and b.whole >= 2 and a.den * b.whole <= MAX_COMMON_DEN
    ),
    K.DIV_MIXED_NAT: lambda a, b: (
        _mixed(a)
        and a.whole <= 3
        and _natural(b)
        and b.whole >= 2
        and a.den * b.whole <= MAX_COMMON_DEN
    ),
}


@pytest.mark.parametrize("kind", list(SHAPES))
def test_generated_problems_have_the_kind_shape(kind):
    for seed in range(200):
        problem = generate_problem(kind, random.Random(seed))
        a, b = problem.operands
        assert problem.kind == kind
        assert problem.operation == KIND_OPERATION[kind]
        assert SHAPES[kind](a, b), (seed, a, b)
        answer = correct_value(problem.operation, a, b)
        assert answer > 0 and problem.answer.to_fraction() == answer
        assert problem.answer.den <= MAX_COMMON_DEN
        if input_type_for(problem.operation) == InputType.INTEGER:
            assert problem.answer.num == 0
        assert problem.rule_answers == {}


def test_every_kind_belongs_to_exactly_one_unit():
    owners = [kind for kinds in UNIT_KINDS.values() for kind in kinds]
    assert sorted(owners) == sorted(ProblemKind)
    assert set(UNIT_KINDS) == set(UnitId)
    assert UNIT_KINDS[UnitId.G5S1_FRAC_ADD_SUB] == (
        K.ADD_PROPER,
        K.SUB_PROPER,
        K.ADD_MIXED,
        K.SUB_MIXED_BORROW,
    )


@pytest.mark.parametrize("unit", list(UnitId))
@pytest.mark.parametrize("count", [1, 2, 3])
def test_every_unit_has_a_plan_for_each_count(unit, count):
    kinds = UNIT_PLANS[unit][count]
    assert len(kinds) == count and set(kinds) <= set(UNIT_KINDS[unit])
    problems = generate_problems(unit, count, random.Random(3))
    assert tuple(p.kind for p in problems) == kinds


def test_generate_problems_with_chosen_kinds():
    unit = UnitId.G5S2_FRAC_MUL
    problems = generate_problems(
        unit, 2, random.Random(5), kinds=(K.MUL_PROPER_PROPER, K.MUL_MIXED_MIXED)
    )
    assert [p.kind for p in problems] == [K.MUL_PROPER_PROPER, K.MUL_MIXED_MIXED]


def test_generate_problems_rejects_kinds_from_another_unit():
    with pytest.raises(ValueError):
        generate_problems(UnitId.G5S2_FRAC_MUL, 1, random.Random(5), kinds=(K.ADD_PROPER,))


def test_generate_problems_rejects_a_kind_count_mismatch():
    with pytest.raises(ValueError):
        generate_problems(UnitId.G5S2_FRAC_MUL, 2, random.Random(5), kinds=(K.MUL_MIXED_NAT,))


def test_problems_in_one_episode_differ():
    for seed in range(100):
        problems = generate_problems(
            UnitId.G6S1_FRAC_DIV,
            2,
            random.Random(seed),
            kinds=(K.DIV_PROPER_NAT, K.DIV_PROPER_NAT),
        )
        assert problems[0].operands != problems[1].operands
