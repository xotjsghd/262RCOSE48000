"""Misconception rules and problem generation (DECISIONS.md §7).

Notation: a = w1 n1/d1, b = w2 n2/d2, L = lcm(d1, d2), n1' = n1*L/d1, n2' = n2*L/d2.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from enum import StrEnum
from fractions import Fraction
from math import gcd, lcm

from mathtoon_engine.fraction import to_mixed
from mathtoon_engine.schema import FractionValue, MisconceptionRuleId, Operation, UnitId

# Denominators that grade-5 textbooks use; large primes (7, 11) make the common denominator awkward.
DENOMINATORS = (2, 3, 4, 5, 6, 8, 9, 10, 12)
MAX_COMMON_DEN = 24  # fraction bars hold at most 24 pieces
MAX_WHOLE = 5

RULE_DESCRIPTIONS: dict[MisconceptionRuleId, str] = {
    MisconceptionRuleId.COMBINE_NUM_DEN: "분자는 분자끼리, 분모는 분모끼리 계산한다",
    MisconceptionRuleId.NUM_NOT_SCALED: "통분할 때 분모만 바꾸고 분자는 그대로 둔다",
    MisconceptionRuleId.BORROW_AS_TEN: (
        "대분수 뺄셈에서 받아내린 1을 10으로 생각해 분자에 10을 더한다"
    ),
}


def _parts(value: FractionValue) -> tuple[int, int, int]:
    return value.whole, value.num, value.den


def common_den(a: FractionValue, b: FractionValue) -> int:
    return lcm(a.den, b.den)


def correct_value(operation: Operation, a: FractionValue, b: FractionValue) -> Fraction:
    if operation == Operation.ADD:
        return a.to_fraction() + b.to_fraction()
    return a.to_fraction() - b.to_fraction()


def _written(value: Fraction, den: int) -> FractionValue:
    """`value` written over `den` without reducing, as a student would write it."""
    whole = value.numerator // value.denominator
    num = (value - whole) * den
    if num.denominator != 1:
        raise ValueError(f"{value} cannot be written over {den}")
    return FractionValue(whole=whole, num=int(num), den=den)


def rule_answer(
    rule: MisconceptionRuleId, operation: Operation, a: FractionValue, b: FractionValue
) -> FractionValue | None:
    """The answer a student following `rule` writes, or None when the rule does not apply."""
    sign = 1 if operation == Operation.ADD else -1
    w1, n1, d1 = _parts(a)
    w2, n2, d2 = _parts(b)
    big_l = lcm(d1, d2)

    if rule == MisconceptionRuleId.COMBINE_NUM_DEN:
        whole, num, den = w1 + sign * w2, n1 + sign * n2, d1 + sign * d2
        if den <= 0 or num < 0 or whole < 0:
            return None
        return FractionValue(whole=whole, num=num, den=den)

    if rule == MisconceptionRuleId.NUM_NOT_SCALED:
        if d1 == d2:
            return None
        value = (w1 + Fraction(n1, big_l)) + sign * (w2 + Fraction(n2, big_l))
        return _written(value, big_l) if value >= 0 else None

    if rule == MisconceptionRuleId.BORROW_AS_TEN:
        n1s, n2s = n1 * big_l // d1, n2 * big_l // d2
        if operation != Operation.SUB or n1s >= n2s or w1 < 1:
            return None
        whole, num = w1 - 1 - w2, n1s + 10 - n2s
        if whole < 0 or num < 0:
            return None
        return FractionValue(whole=whole, num=num, den=big_l)

    raise ValueError(f"unknown rule: {rule}")


def applicable_rules(
    operation: Operation, a: FractionValue, b: FractionValue
) -> dict[MisconceptionRuleId, FractionValue]:
    """Rules that apply to the problem, in rule-list order, with the answer each produces."""
    answers = {rule: rule_answer(rule, operation, a, b) for rule in MisconceptionRuleId}
    return {rule: answer for rule, answer in answers.items() if answer is not None}


# ---------------------------------------------------------------------------
# Problem generation
# ---------------------------------------------------------------------------


class ProblemKind(StrEnum):
    ADD_PROPER = "add_proper"  # 진분수 + 진분수
    ADD_MIXED = "add_mixed"  # 대분수 + 대분수
    SUB_PROPER = "sub_proper"  # 진분수 - 진분수
    SUB_MIXED_BORROW = "sub_mixed_borrow"  # 받아내림이 있는 대분수 - 대분수


# Problem kinds per unit, by question count. Every kind uses different denominators.
UNIT_PLANS: dict[UnitId, dict[int, tuple[ProblemKind, ...]]] = {
    UnitId.G5S1_FRAC_ADD_SUB: {
        1: (ProblemKind.ADD_PROPER,),
        2: (ProblemKind.ADD_PROPER, ProblemKind.SUB_MIXED_BORROW),
        3: (ProblemKind.ADD_PROPER, ProblemKind.ADD_MIXED, ProblemKind.SUB_MIXED_BORROW),
    },
}


@dataclass(frozen=True)
class Problem:
    kind: ProblemKind | None  # None for hand-written problems
    operation: Operation
    operands: tuple[FractionValue, FractionValue]
    answer: FractionValue
    rule_answers: dict[MisconceptionRuleId, FractionValue]

    @property
    def common_den(self) -> int:
        return common_den(*self.operands)


def make_problem(
    operation: Operation, a: FractionValue, b: FractionValue, kind: ProblemKind | None = None
) -> Problem | None:
    """A usable problem, or None if it breaks a generation rule (DECISIONS.md §7)."""
    if common_den(a, b) > MAX_COMMON_DEN:
        return None
    answer = correct_value(operation, a, b)
    if answer <= 0:
        return None
    rule_answers = applicable_rules(operation, a, b)
    if not rule_answers:
        return None
    values = [answer] + [r.to_fraction() for r in rule_answers.values()]
    if len(set(values)) != len(values):
        return None
    return Problem(kind, operation, (a, b), to_mixed(answer), rule_answers)


def _proper(rng: random.Random, den: int) -> int:
    return rng.choice([n for n in range(1, den) if gcd(n, den) == 1])


def _draw(kind: ProblemKind, rng: random.Random) -> tuple[Operation, FractionValue, FractionValue]:
    d1, d2 = rng.sample(DENOMINATORS, 2)
    n1, n2 = _proper(rng, d1), _proper(rng, d2)

    if kind in (ProblemKind.ADD_PROPER, ProblemKind.SUB_PROPER):
        w1 = w2 = 0
    elif kind == ProblemKind.ADD_MIXED:
        w1, w2 = rng.randint(1, MAX_WHOLE - 1), rng.randint(1, MAX_WHOLE - 1)
    else:
        w1 = rng.randint(2, MAX_WHOLE)
        w2 = rng.randint(1, w1 - 1)

    a = FractionValue(whole=w1, num=n1, den=d1)
    b = FractionValue(whole=w2, num=n2, den=d2)
    if kind == ProblemKind.SUB_PROPER and a.to_fraction() < b.to_fraction():
        a, b = b, a
    operation = Operation.ADD if kind.value.startswith("add") else Operation.SUB
    return operation, a, b


# The misconception each kind exists to catch; problems where it does not apply are redrawn.
REQUIRED_RULES: dict[ProblemKind, MisconceptionRuleId] = {
    ProblemKind.ADD_PROPER: MisconceptionRuleId.COMBINE_NUM_DEN,
    ProblemKind.ADD_MIXED: MisconceptionRuleId.NUM_NOT_SCALED,
    ProblemKind.SUB_MIXED_BORROW: MisconceptionRuleId.BORROW_AS_TEN,
}


def generate_problem(kind: ProblemKind, rng: random.Random, max_tries: int = 2000) -> Problem:
    required = REQUIRED_RULES.get(kind)
    for _ in range(max_tries):
        operation, a, b = _draw(kind, rng)
        problem = make_problem(operation, a, b, kind)
        if problem is not None and (required is None or required in problem.rule_answers):
            return problem
    raise RuntimeError(f"could not generate a {kind} problem in {max_tries} tries")


def generate_problems(unit: UnitId, count: int, rng: random.Random) -> list[Problem]:
    try:
        kinds = UNIT_PLANS[unit][count]
    except KeyError:
        raise ValueError(f"no problem plan for {unit} with {count} questions") from None
    return [generate_problem(kind, rng) for kind in kinds]
