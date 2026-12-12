import random
from fractions import Fraction
from math import gcd

import pytest

from mathtoon_engine.rules import (
    DENOMINATORS,
    MAX_COMMON_DEN,
    REQUIRED_RULES,
    UNIT_KINDS,
    UNIT_PLANS,
    ProblemKind,
    applicable_rules,
    common_den,
    correct_value,
    generate_problem,
    generate_problems,
    make_problem,
    rule_answer,
)
from mathtoon_engine.schema import FractionValue, MisconceptionRuleId, Operation, UnitId

COMBINE = MisconceptionRuleId.COMBINE_NUM_DEN
NOT_SCALED = MisconceptionRuleId.NUM_NOT_SCALED
BORROW = MisconceptionRuleId.BORROW_AS_TEN
ADD, SUB = Operation.ADD, Operation.SUB


def fv(whole: int, num: int = 0, den: int = 1) -> FractionValue:
    return FractionValue(whole=whole, num=num, den=den)


def value(answer: FractionValue | None) -> Fraction | None:
    return None if answer is None else answer.to_fraction()


# --- rule formulas (DECISIONS.md §7) ----------------------------------------


def test_sample_q1_rules():
    a, b = fv(0, 1, 2), fv(0, 1, 3)
    assert rule_answer(COMBINE, ADD, a, b) == fv(0, 2, 5)
    assert rule_answer(NOT_SCALED, ADD, a, b) == fv(0, 2, 6)
    assert rule_answer(BORROW, ADD, a, b) is None


def test_sample_q2_rules():
    a, b = fv(3, 1, 6), fv(1, 2, 3)
    assert rule_answer(COMBINE, SUB, a, b) is None  # 1 - 2 < 0
    assert rule_answer(NOT_SCALED, SUB, a, b) == fv(1, 5, 6)
    assert rule_answer(BORROW, SUB, a, b) == fv(1, 7, 6)  # = 2 1/6
    assert value(rule_answer(BORROW, SUB, a, b)) == Fraction(13, 6)


def test_combine_adds_wholes_separately():
    assert rule_answer(COMBINE, ADD, fv(1, 2, 3), fv(2, 1, 4)) == fv(3, 3, 7)


def test_combine_not_applicable_when_denominator_difference_is_not_positive():
    assert rule_answer(COMBINE, SUB, fv(0, 1, 2), fv(0, 1, 3)) is None  # 2 - 3 < 0


def test_num_not_scaled_needs_different_denominators():
    assert rule_answer(NOT_SCALED, ADD, fv(0, 1, 5), fv(0, 2, 5)) is None


def test_num_not_scaled_keeps_numerators_over_the_common_denominator():
    # 1/4 + 1/6: L = 12, student writes 1/12 + 1/12
    assert rule_answer(NOT_SCALED, ADD, fv(0, 1, 4), fv(0, 1, 6)) == fv(0, 2, 12)


def test_borrow_not_applicable_without_borrowing():
    assert rule_answer(BORROW, SUB, fv(3, 5, 6), fv(1, 1, 3)) is None


def test_borrow_not_applicable_when_ten_is_not_enough():
    # L = 24: 1/24 + 10/24 still less than 12/24
    assert rule_answer(BORROW, SUB, fv(2, 1, 24), fv(1, 1, 2)) is None


def test_borrow_not_applicable_without_a_whole_to_borrow_from():
    assert rule_answer(BORROW, SUB, fv(0, 1, 3), fv(0, 1, 2)) is None


def test_applicable_rules_keeps_rule_order():
    rules = applicable_rules(SUB, fv(3, 1, 6), fv(1, 2, 3))
    assert list(rules) == [NOT_SCALED, BORROW]


def test_correct_value():
    assert correct_value(ADD, fv(0, 1, 2), fv(0, 1, 3)) == Fraction(5, 6)
    assert correct_value(SUB, fv(3, 1, 6), fv(1, 2, 3)) == Fraction(3, 2)


# --- problem validity ---------------------------------------------------------


def test_make_problem_matches_sample():
    problem = make_problem(SUB, fv(3, 1, 6), fv(1, 2, 3))
    assert problem is not None
    assert problem.answer == fv(1, 1, 2)
    assert problem.common_den == 6


def test_make_problem_rejects_value_collisions():
    # combine gives 3 + 0/1 and num_not_scaled gives 3: the misconception can't be told apart
    assert make_problem(SUB, fv(4, 1, 3), fv(1, 1, 2)) is None


def test_make_problem_rejects_large_common_denominator():
    assert make_problem(ADD, fv(0, 1, 8), fv(0, 1, 9)) is None


def test_make_problem_rejects_non_positive_results():
    assert make_problem(SUB, fv(0, 1, 3), fv(0, 1, 2)) is None


# --- generation ---------------------------------------------------------------


@pytest.mark.parametrize("kind", UNIT_KINDS[UnitId.G5S1_FRAC_ADD_SUB])
def test_generated_problems_follow_the_rules(kind):
    for seed in range(200):
        problem = generate_problem(kind, random.Random(seed))
        a, b = problem.operands
        assert a.den in DENOMINATORS and b.den in DENOMINATORS and a.den != b.den
        for operand in (a, b):
            assert 0 < operand.num < operand.den and gcd(operand.num, operand.den) == 1
        assert common_den(a, b) <= MAX_COMMON_DEN

        answer = correct_value(problem.operation, a, b)
        assert answer > 0 and problem.answer.to_fraction() == answer
        assert problem.rule_answers
        values = [answer] + [r.to_fraction() for r in problem.rule_answers.values()]
        assert len(set(values)) == len(values)
        if kind in REQUIRED_RULES:
            assert REQUIRED_RULES[kind] in problem.rule_answers

        if kind in (ProblemKind.ADD_PROPER, ProblemKind.SUB_PROPER):
            assert a.whole == b.whole == 0
        else:
            assert a.whole >= 1 and b.whole >= 1


def test_generation_is_deterministic_with_a_seed():
    unit = UnitId.G5S1_FRAC_ADD_SUB
    first = generate_problems(unit, 3, random.Random(42))
    second = generate_problems(unit, 3, random.Random(42))
    assert first == second


@pytest.mark.parametrize("count", [1, 2, 3])
def test_generate_problems_follows_the_unit_plan(count):
    unit = UnitId.G5S1_FRAC_ADD_SUB
    problems = generate_problems(unit, count, random.Random(0))
    assert tuple(p.kind for p in problems) == UNIT_PLANS[unit][count]


def test_generate_problems_rejects_unplanned_counts():
    with pytest.raises(ValueError):
        generate_problems(UnitId.G5S1_FRAC_ADD_SUB, 4, random.Random(0))
