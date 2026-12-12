"""Misconception rules and problem generation (DECISIONS.md §7).

Notation: a = w1 n1/d1, b = w2 n2/d2, L = lcm(d1, d2), n1' = n1*L/d1, n2' = n2*L/d2.
Misconception rules exist for addition and subtraction only; other operations have none.
"""

from __future__ import annotations

import random
from collections.abc import Sequence
from dataclasses import dataclass
from fractions import Fraction
from math import gcd, lcm

from mathtoon_engine.fraction import to_mixed
from mathtoon_engine.schema import (
    FractionValue,
    InputType,
    MisconceptionRuleId,
    Operation,
    ProblemKind,
    UnitId,
)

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


INTEGER_OPERATIONS = frozenset({Operation.TO_DEN, Operation.LCD})
RULE_OPERATIONS = frozenset({Operation.ADD, Operation.SUB})  # operations with misconception rules


def input_type_for(operation: Operation) -> InputType:
    return InputType.INTEGER if operation in INTEGER_OPERATIONS else InputType.FRACTION


def correct_value(operation: Operation, a: FractionValue, b: FractionValue) -> Fraction:
    x, y = a.to_fraction(), b.to_fraction()
    if operation == Operation.ADD:
        return x + y
    if operation == Operation.SUB:
        return x - y
    if operation in (Operation.MUL, Operation.TO_DEN):
        return x * y
    if operation == Operation.DIV:
        return x / y
    if operation == Operation.LCD:
        return Fraction(lcm(a.den, b.den))
    if operation == Operation.MAX:
        return max(x, y)
    raise ValueError(f"unknown operation: {operation}")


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
    if operation not in RULE_OPERATIONS:
        return None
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


K = ProblemKind

# Problem kinds of each unit, in teaching order.
UNIT_KINDS: dict[UnitId, tuple[ProblemKind, ...]] = {
    UnitId.G5S1_FRAC_EQUIV: (K.EQUIV_UP, K.EQUIV_DOWN, K.COMMON_DEN, K.COMPARE),
    UnitId.G5S1_FRAC_ADD_SUB: (K.ADD_PROPER, K.SUB_PROPER, K.ADD_MIXED, K.SUB_MIXED_BORROW),
    UnitId.G5S2_FRAC_MUL: (
        K.MUL_PROPER_NAT,
        K.MUL_MIXED_NAT,
        K.MUL_PROPER_PROPER,
        K.MUL_MIXED_MIXED,
    ),
    UnitId.G6S1_FRAC_DIV: (K.DIV_NAT_NAT, K.DIV_PROPER_NAT, K.DIV_MIXED_NAT),
}
KIND_UNIT: dict[ProblemKind, UnitId] = {
    kind: unit for unit, kinds in UNIT_KINDS.items() for kind in kinds
}
KIND_OPERATION: dict[ProblemKind, Operation] = {
    K.EQUIV_UP: Operation.TO_DEN,
    K.EQUIV_DOWN: Operation.TO_DEN,
    K.COMMON_DEN: Operation.LCD,
    K.COMPARE: Operation.MAX,
    K.ADD_PROPER: Operation.ADD,
    K.ADD_MIXED: Operation.ADD,
    K.SUB_PROPER: Operation.SUB,
    K.SUB_MIXED_BORROW: Operation.SUB,
    **dict.fromkeys(UNIT_KINDS[UnitId.G5S2_FRAC_MUL], Operation.MUL),
    **dict.fromkeys(UNIT_KINDS[UnitId.G6S1_FRAC_DIV], Operation.DIV),
}

# Default problem kinds of an episode, by unit and question count.
UNIT_PLANS: dict[UnitId, dict[int, tuple[ProblemKind, ...]]] = {
    UnitId.G5S1_FRAC_EQUIV: {
        1: (K.EQUIV_UP,),
        2: (K.EQUIV_UP, K.EQUIV_DOWN),
        3: (K.EQUIV_UP, K.COMMON_DEN, K.COMPARE),
    },
    UnitId.G5S1_FRAC_ADD_SUB: {
        1: (K.ADD_PROPER,),
        2: (K.ADD_PROPER, K.SUB_MIXED_BORROW),
        3: (K.ADD_PROPER, K.ADD_MIXED, K.SUB_MIXED_BORROW),
    },
    UnitId.G5S2_FRAC_MUL: {
        1: (K.MUL_PROPER_NAT,),
        2: (K.MUL_PROPER_NAT, K.MUL_PROPER_PROPER),
        3: (K.MUL_PROPER_NAT, K.MUL_PROPER_PROPER, K.MUL_MIXED_MIXED),
    },
    UnitId.G6S1_FRAC_DIV: {
        1: (K.DIV_PROPER_NAT,),
        2: (K.DIV_NAT_NAT, K.DIV_PROPER_NAT),
        3: (K.DIV_NAT_NAT, K.DIV_PROPER_NAT, K.DIV_MIXED_NAT),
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
    if operation == Operation.DIV and b.to_fraction() == 0:
        return None
    answer = correct_value(operation, a, b)
    if answer <= 0:
        return None
    if operation not in RULE_OPERATIONS:
        if input_type_for(operation) == InputType.INTEGER and answer.denominator != 1:
            return None
        if operation == Operation.MAX and a.to_fraction() == b.to_fraction():
            return None
        if answer.denominator > MAX_COMMON_DEN:
            return None
        return Problem(kind, operation, (a, b), to_mixed(answer), {})

    if common_den(a, b) > MAX_COMMON_DEN:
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


def _fraction(rng: random.Random, den: int, whole: int = 0) -> FractionValue:
    return FractionValue(whole=whole, num=_proper(rng, den), den=den)


def _natural(value: int) -> FractionValue:
    return FractionValue(whole=value)


Draw = tuple[Operation, FractionValue, FractionValue]


def _draw_add_sub(kind: ProblemKind, rng: random.Random) -> Draw:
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


def _draw_equiv(kind: ProblemKind, rng: random.Random) -> Draw | None:
    if kind in (ProblemKind.EQUIV_UP, ProblemKind.EQUIV_DOWN):
        den = rng.choice([d for d in DENOMINATORS if 2 * d <= MAX_COMMON_DEN])
        times = rng.randint(2, MAX_COMMON_DEN // den)
        a = _fraction(rng, den)
        if kind == ProblemKind.EQUIV_UP:
            return Operation.TO_DEN, a, _natural(den * times)
        scaled = FractionValue(num=a.num * times, den=den * times)
        return Operation.TO_DEN, scaled, _natural(den)

    d1, d2 = rng.sample(DENOMINATORS, 2)
    if lcm(d1, d2) > MAX_COMMON_DEN:
        return None
    if kind == ProblemKind.COMMON_DEN:
        if gcd(d1, d2) == 1:  # the product would already be the answer
            return None
        return Operation.LCD, _fraction(rng, d1), _fraction(rng, d2)
    return Operation.MAX, _fraction(rng, d1), _fraction(rng, d2)


def _draw_mul(kind: ProblemKind, rng: random.Random) -> Draw | None:
    if kind == ProblemKind.MUL_PROPER_NAT:
        return Operation.MUL, _fraction(rng, rng.choice(DENOMINATORS)), _natural(rng.randint(2, 6))
    if kind == ProblemKind.MUL_MIXED_NAT:
        a = _fraction(rng, rng.choice(DENOMINATORS), whole=rng.randint(1, 3))
        return Operation.MUL, a, _natural(rng.randint(2, 4))

    d1, d2 = rng.sample(DENOMINATORS, 2)
    if d1 * d2 > MAX_COMMON_DEN:  # the product's pieces must fit on one bar
        return None
    if kind == ProblemKind.MUL_PROPER_PROPER:
        return Operation.MUL, _fraction(rng, d1), _fraction(rng, d2)
    w1, w2 = rng.randint(1, 2), rng.randint(1, 2)
    return Operation.MUL, _fraction(rng, d1, w1), _fraction(rng, d2, w2)


def _draw_div(kind: ProblemKind, rng: random.Random) -> Draw | None:
    if kind == ProblemKind.DIV_NAT_NAT:
        divisor = rng.randint(2, 9)
        dividend = rng.randint(1, 2 * divisor - 1)
        if dividend % divisor == 0:
            return None
        return Operation.DIV, _natural(dividend), _natural(divisor)

    den = rng.choice(DENOMINATORS)
    whole = 0 if kind == ProblemKind.DIV_PROPER_NAT else rng.randint(1, 3)
    divisor = rng.randint(2, 5 if whole == 0 else 4)
    if den * divisor > MAX_COMMON_DEN:  # the quotient's pieces must fit on one bar
        return None
    return Operation.DIV, _fraction(rng, den, whole), _natural(divisor)


def _draw(kind: ProblemKind, rng: random.Random) -> Draw | None:
    """Random operands of the kind's shape, or None to draw again."""
    unit = KIND_UNIT[kind]
    if unit == UnitId.G5S1_FRAC_ADD_SUB:
        return _draw_add_sub(kind, rng)
    if unit == UnitId.G5S1_FRAC_EQUIV:
        return _draw_equiv(kind, rng)
    if unit == UnitId.G5S2_FRAC_MUL:
        return _draw_mul(kind, rng)
    return _draw_div(kind, rng)


# The misconception each kind exists to catch; problems where it does not apply are redrawn.
REQUIRED_RULES: dict[ProblemKind, MisconceptionRuleId] = {
    ProblemKind.ADD_PROPER: MisconceptionRuleId.COMBINE_NUM_DEN,
    ProblemKind.ADD_MIXED: MisconceptionRuleId.NUM_NOT_SCALED,
    ProblemKind.SUB_MIXED_BORROW: MisconceptionRuleId.BORROW_AS_TEN,
}


def generate_problem(kind: ProblemKind, rng: random.Random, max_tries: int = 2000) -> Problem:
    required = REQUIRED_RULES.get(kind)
    for _ in range(max_tries):
        drawn = _draw(kind, rng)
        if drawn is None:
            continue
        problem = make_problem(*drawn, kind)
        if problem is not None and (required is None or required in problem.rule_answers):
            return problem
    raise RuntimeError(f"could not generate a {kind} problem in {max_tries} tries")


def generate_problems(
    unit: UnitId,
    count: int,
    rng: random.Random,
    kinds: Sequence[ProblemKind] | None = None,
) -> list[Problem]:
    """Problems for one episode: the unit's plan for `count`, or the given kinds in order."""
    if kinds is None:
        try:
            kinds = UNIT_PLANS[unit][count]
        except KeyError:
            raise ValueError(f"no problem plan for {unit} with {count} questions") from None
    if len(kinds) != count:
        raise ValueError(f"{len(kinds)} kinds given for {count} questions")
    stray = [kind for kind in kinds if KIND_UNIT[kind] != unit]
    if stray:
        raise ValueError(f"kinds {stray} do not belong to {unit}")

    problems: list[Problem] = []
    for kind in kinds:
        problem = generate_problem(kind, rng)
        while any(problem.operands == earlier.operands for earlier in problems):
            problem = generate_problem(kind, rng)
        problems.append(problem)
    return problems
