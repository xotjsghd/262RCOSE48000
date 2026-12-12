"""Worked solutions made by code: short steps in Root's voice, with fraction bars.

Shown after a practice answer. Numbers come from the problem only; no LLM is involved.
"""

from __future__ import annotations

from collections.abc import Sequence
from fractions import Fraction
from math import lcm

from mathtoon_engine.fraction import format_value, to_mixed
from mathtoon_engine.rules import correct_value
from mathtoon_engine.schema import (
    MAX_DIAGRAMS_PER_CUT,
    FractionBar,
    FractionValue,
    Operation,
    SolutionStep,
)

MAX_BAR_PIECES = 24
MAX_LISTED_MULTIPLES = 8


def _bar(den: int, shaded: int, label: str | None = None) -> FractionBar:
    return FractionBar(type="fraction_bar", den=den, shaded=shaded, label=label)


def _part_bar(num: int, den: int) -> list[FractionBar]:
    """The fractional part num/den as one labelled bar, when it fits."""
    if not 0 < num <= den <= MAX_BAR_PIECES:
        return []
    return [_bar(den, num, f"{num}/{den}")]


def _value_bars(value: Fraction, den: int) -> list[FractionBar]:
    """`value` drawn in pieces of 1/den: full bars for the wholes, then the rest."""
    pieces = value * den
    if den > MAX_BAR_PIECES or pieces.denominator != 1 or pieces <= 0:
        return []
    whole, rest = divmod(int(pieces), den)
    bars = [_bar(den, den) for _ in range(whole)] + ([_bar(den, rest)] if rest else [])
    return bars if len(bars) <= MAX_DIAGRAMS_PER_CUT else []


def _step(text: str, diagrams: list[FractionBar] | None = None) -> SolutionStep:
    return SolutionStep(text=text, diagrams=diagrams or [])


def _final(answer: FractionValue, written: FractionValue | None = None, bars=None) -> SolutionStep:
    shown = format_value(answer)
    if written is not None and format_value(written) != shown:
        return _step(f"정리하면 {format_value(written)} = {shown}. 답은 {shown}!", bars)
    return _step(f"답은 {shown}!", bars)


def _is_natural(value: FractionValue) -> bool:
    return value.num == 0


def _improper(value: FractionValue) -> tuple[int, int]:
    """Numerator and denominator of the value as an improper fraction over its own denominator."""
    return value.whole * value.den + value.num, value.den


def _over(value: FractionValue, den: int) -> FractionValue:
    """The same value with its fractional part written over `den` (a multiple of value.den)."""
    return FractionValue(whole=value.whole, num=value.num * den // value.den, den=den)


def _common(a: FractionValue, b: FractionValue) -> tuple[int, FractionValue, FractionValue]:
    big_l = lcm(a.den, b.den)
    return big_l, _over(a, big_l), _over(b, big_l)


def _common_step(a: FractionValue, b: FractionValue) -> SolutionStep:
    big_l, a2, b2 = _common(a, b)
    pairs = (f"{format_value(v)} = {format_value(w)}" for v, w in ((a, a2), (b, b2)))
    text = "통분하면 " + ", ".join(pairs)
    return _step(text, _part_bar(a2.num, big_l) + _part_bar(b2.num, big_l))


# --- one recipe per operation -----------------------------------------------------------


def _add_sub(operation: Operation, a: FractionValue, b: FractionValue, answer) -> list:
    big_l, a2, b2 = _common(a, b)
    steps = [_common_step(a, b)] if a.den != b.den else []
    w1, n1 = a2.whole, a2.num
    w2, n2 = b2.whole, b2.num

    if operation == Operation.ADD:
        whole, num = w1 + w2, n1 + n2
        if w1 or w2:
            steps.append(_step(f"자연수끼리 {w1} + {w2} = {whole}, 분자끼리 {n1} + {n2} = {num}"))
        else:
            steps.append(_step(f"분자끼리 더해: {n1} + {n2} = {num}"))
    else:
        if n1 < n2:
            w1, n1 = w1 - 1, n1 + big_l
            borrowed = format_value(FractionValue(whole=w1, num=n1, den=big_l))
            steps.append(_step(f"분자가 모자라면 1을 빌려 와: {format_value(a2)} = {borrowed}"))
        whole, num = w1 - w2, n1 - n2
        if w1 or w2:
            steps.append(_step(f"자연수끼리 {w1} − {w2} = {whole}, 분자끼리 {n1} − {n2} = {num}"))
        else:
            steps.append(_step(f"분자끼리 빼: {n1} − {n2} = {num}"))

    written = FractionValue(whole=whole, num=num, den=big_l)
    return [*steps, _final(answer, written, _value_bars(written.to_fraction(), big_l))]


def _to_improper_step(values: Sequence[FractionValue]) -> list[SolutionStep]:
    mixed = [v for v in values if v.whole and v.num]
    if not mixed:
        return []
    parts = []
    for value in mixed:
        num, den = _improper(value)
        parts.append(f"{format_value(value)} = {num}/{den}")
    return [_step("대분수를 가분수로 바꿔: " + ", ".join(parts))]


def _mul(a: FractionValue, b: FractionValue, answer) -> list:
    steps = _to_improper_step([a, b])
    if _is_natural(a) and _is_natural(b):
        return [_step(f"{a.whole} × {b.whole} = {answer.whole}"), _final(answer)]
    if _is_natural(a) or _is_natural(b):
        fraction, natural = (b, a) if _is_natural(a) else (a, b)
        num, den = _improper(fraction)
        written_fraction = f"{num}/{den}"
        shown = (
            f"{written_fraction} × {natural.whole}"
            if fraction is a
            else f"{natural.whole} × {written_fraction}"
        )
        product = num * natural.whole
        steps.append(_step(f"분자에 자연수를 곱해: {shown} = {product}/{den}", _part_bar(num, den)))
        written = FractionValue(num=product, den=den)
        return [*steps, _final(answer, written, _value_bars(written.to_fraction(), den))]

    (n1, d1), (n2, d2) = _improper(a), _improper(b)
    product, den = n1 * n2, d1 * d2
    steps.append(_step(f"분자끼리 {n1} × {n2} = {product}, 분모끼리 {d1} × {d2} = {den}"))
    written = FractionValue(num=product, den=den)
    return [*steps, _final(answer, written, _value_bars(written.to_fraction(), den))]


def _div(a: FractionValue, b: FractionValue, answer) -> list:
    if not _is_natural(b):  # outside the plan (÷ natural numbers only); state the answer
        return [_step(f"{format_value(a)} ÷ {format_value(b)}"), _final(answer)]
    divisor = b.whole
    if _is_natural(a):
        written = FractionValue(num=a.whole, den=divisor)
        text = f"나누는 수가 분모, 나뉘는 수가 분자: {a.whole} ÷ {divisor} = {a.whole}/{divisor}"
        bars = _value_bars(written.to_fraction(), divisor)
        return [_step(text), _final(answer, written, bars)]

    steps = _to_improper_step([a])
    num, den = _improper(a)
    if num % divisor == 0:
        quotient = num // divisor
        steps.append(
            _step(
                f"분자를 나눠: {num} ÷ {divisor} = {quotient}, "
                f"그래서 {num}/{den} ÷ {divisor} = {quotient}/{den}"
            )
        )
        written = FractionValue(num=quotient, den=den)
        return [*steps, _final(answer, written, _value_bars(written.to_fraction(), den))]

    steps.append(
        _step(f"나누기를 곱하기로 바꿔: {num}/{den} ÷ {divisor} = {num}/{den} × 1/{divisor}")
    )
    written = FractionValue(num=num, den=den * divisor)
    steps.append(_step(f"계산하면 {format_value(written)}"))
    return [*steps, _final(answer, written, _value_bars(written.to_fraction(), den * divisor))]


def _to_den(a: FractionValue, b: FractionValue, answer) -> list:
    den, target, num = a.den, b.whole, a.num
    if a.whole == 0 and target and target % den == 0:
        times = target // den
        return [
            _step(f"분모를 보면 {den} × {times} = {target}"),
            _step(
                f"분자에도 똑같이 곱해: {num} × {times} = {num * times}",
                _part_bar(num, den) + _part_bar(num * times, target),
            ),
            _final(answer),
        ]
    if a.whole == 0 and target and den % target == 0 and num % (den // target) == 0:
        times = den // target
        return [
            _step(f"분모를 보면 {den} ÷ {times} = {target}"),
            _step(
                f"분자도 똑같이 나눠: {num} ÷ {times} = {num // times}",
                _part_bar(num, den) + _part_bar(num // times, target),
            ),
            _final(answer),
        ]
    return [_step("분모와 분자에 같은 수를 곱하거나 나눠도 크기는 같아"), _final(answer)]


def _multiples(den: int, upto: int) -> str:
    values = list(range(den, upto + 1, den))
    if len(values) > MAX_LISTED_MULTIPLES:
        values = [*values[:3], "…", values[-1]]
    return f"{den}의 배수: " + ", ".join(str(v) for v in values)


def _lcd(a: FractionValue, b: FractionValue, answer) -> list:
    big_l = answer.whole
    _, a2, b2 = _common(a, b)
    return [
        _step(_multiples(a.den, big_l)),
        _step(_multiples(b.den, big_l)),
        _step(
            f"처음 겹치는 수가 가장 작은 공통분모. 답은 {big_l}!",
            _part_bar(a2.num, big_l) + _part_bar(b2.num, big_l),
        ),
    ]


def _max(a: FractionValue, b: FractionValue, answer) -> list:
    steps = [_common_step(a, b)] if a.den != b.den else []
    _, a2, b2 = _common(a, b)
    if a2.whole != b2.whole:
        sign = ">" if a2.whole > b2.whole else "<"
        steps.append(_step(f"자연수를 비교하면 {a2.whole} {sign} {b2.whole}"))
    else:
        sign = ">" if a2.num > b2.num else "<"
        steps.append(_step(f"분자를 비교하면 {a2.num} {sign} {b2.num}"))
    return [*steps, _final(answer)]


_RECIPES = {
    Operation.MUL: _mul,
    Operation.DIV: _div,
    Operation.TO_DEN: _to_den,
    Operation.LCD: _lcd,
    Operation.MAX: _max,
}


def solution_steps(operation: Operation, operands: Sequence[FractionValue]) -> list[SolutionStep]:
    """How to solve the problem, step by step; the last step states the answer."""
    a, b = operands
    answer = to_mixed(correct_value(operation, a, b))
    if operation in (Operation.ADD, Operation.SUB):
        return _add_sub(operation, a, b, answer)
    return _RECIPES[operation](a, b, answer)
