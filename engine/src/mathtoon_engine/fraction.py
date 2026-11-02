"""Parse what students type, and convert or format fraction values (DECISIONS.md §8)."""

from __future__ import annotations

import re
import unicodedata
from fractions import Fraction

from mathtoon_engine.schema import FractionValue, InputType, InvalidReason, RawAnswer

_DIGITS_RE = re.compile(r"[0-9]+")


def _clean(box: str) -> str:
    # NFKC turns full-width digits from some keyboards ("１２") into ASCII.
    return unicodedata.normalize("NFKC", box).strip()


def parse_answer(raw: RawAnswer, input_type: InputType) -> Fraction | InvalidReason:
    """The value the student typed, or why the input cannot be graded."""
    whole, num, den = (_clean(box) for box in (raw.whole, raw.num, raw.den))

    if any(box and not _DIGITS_RE.fullmatch(box) for box in (whole, num, den)):
        return InvalidReason.NOT_A_NUMBER
    if not (whole or num or den):
        return InvalidReason.EMPTY

    if input_type == InputType.INTEGER:
        if num or den:
            return InvalidReason.NOT_A_NUMBER
        return Fraction(int(whole))

    if bool(num) != bool(den):
        return InvalidReason.INCOMPLETE
    value = Fraction(int(whole or "0"))
    if den:
        if int(den) == 0:
            return InvalidReason.ZERO_DENOMINATOR
        value += Fraction(int(num), int(den))
    return value


def to_mixed(value: Fraction) -> FractionValue:
    """Reduced mixed-number form: 3/2 -> 1 1/2, 2 -> 2."""
    if value < 0:
        raise ValueError(f"negative value: {value}")
    whole, rest = divmod(value.numerator, value.denominator)
    if rest == 0:
        return FractionValue(whole=whole)
    return FractionValue(whole=whole, num=rest, den=value.denominator)


def format_value(value: FractionValue | Fraction) -> str:
    """Text as written in dialogue: "3 1/6", "1/2", "2". FractionValues keep their written form."""
    if isinstance(value, Fraction):
        value = to_mixed(value)
    if value.num == 0:
        return str(value.whole)
    fraction = f"{value.num}/{value.den}"
    return f"{value.whole} {fraction}" if value.whole else fraction
