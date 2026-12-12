"""How a question is written for students: the formula with its blank, and the task line."""

from __future__ import annotations

from collections.abc import Sequence

from mathtoon_engine.fraction import format_value
from mathtoon_engine.schema import FractionValue, Operation

BLANK = "□"

_SIGNS = {
    Operation.ADD: "+",
    Operation.SUB: "−",
    Operation.MUL: "×",
    Operation.DIV: "÷",
}

_INSTRUCTIONS = {
    Operation.TO_DEN: f"{BLANK} 안에 알맞은 수를 써넣으세요.",
    Operation.LCD: "가장 작은 공통분모를 구하세요.",
    Operation.MAX: "더 큰 분수를 쓰세요.",
}


def expression(operation: Operation, operands: Sequence[FractionValue]) -> str:
    """The formula students see, operands as written: "1/2 + 1/3 = □", "2/3 = □/12", "1/4, 1/6"."""
    a, b = (format_value(value) for value in operands)
    if operation in _SIGNS:
        return f"{a} {_SIGNS[operation]} {b} = {BLANK}"
    if operation == Operation.TO_DEN:
        return f"{a} = {BLANK}/{b}"
    return f"{a}, {b}"


def instruction(operation: Operation) -> str:
    """The textbook-style task line shown above the formula."""
    return _INSTRUCTIONS.get(operation, "계산해 보세요.")
