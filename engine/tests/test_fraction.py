from fractions import Fraction

import pytest

from mathtoon_engine.fraction import format_value, parse_answer, to_mixed
from mathtoon_engine.schema import FractionValue, InputType, InvalidReason, RawAnswer

F = InputType.FRACTION
I = InputType.INTEGER  # noqa: E741


@pytest.mark.parametrize(
    ("whole", "num", "den", "input_type", "expected"),
    [
        ("", "5", "6", F, Fraction(5, 6)),
        ("1", "1", "2", F, Fraction(3, 2)),
        ("", "10", "12", F, Fraction(5, 6)),  # unreduced
        ("", "7", "6", F, Fraction(7, 6)),  # improper
        ("2", "", "", F, Fraction(2)),  # whole number in a fraction question
        ("0", "0", "5", F, Fraction(0)),
        (" 3 ", " 1 ", " 4 ", F, Fraction(13, 4)),  # spaces are trimmed
        ("１", "２", "３", F, Fraction(5, 3)),  # full-width digits
        ("4", "", "", I, Fraction(4)),
        ("", "", "", F, InvalidReason.EMPTY),
        ("  ", "", "", F, InvalidReason.EMPTY),
        ("", "1", "", F, InvalidReason.INCOMPLETE),
        ("1", "", "3", F, InvalidReason.INCOMPLETE),
        ("", "1", "0", F, InvalidReason.ZERO_DENOMINATOR),
        ("1.5", "", "", F, InvalidReason.NOT_A_NUMBER),
        ("-1", "", "", F, InvalidReason.NOT_A_NUMBER),
        ("", "a", "2", F, InvalidReason.NOT_A_NUMBER),
        ("", "", "", I, InvalidReason.EMPTY),
        ("4", "1", "2", I, InvalidReason.NOT_A_NUMBER),
        ("", "3", "4", I, InvalidReason.NOT_A_NUMBER),
    ],
)
def test_parse_answer(whole, num, den, input_type, expected):
    raw = RawAnswer(whole=whole, num=num, den=den)
    assert parse_answer(raw, input_type) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (Fraction(3, 2), FractionValue(whole=1, num=1, den=2)),
        (Fraction(5, 6), FractionValue(num=5, den=6)),
        (Fraction(2), FractionValue(whole=2)),
        (Fraction(0), FractionValue()),
    ],
)
def test_to_mixed(value, expected):
    assert to_mixed(value) == expected


def test_to_mixed_rejects_negative():
    with pytest.raises(ValueError):
        to_mixed(Fraction(-1, 2))


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (FractionValue(whole=1, num=3, den=6), "1 3/6"),  # written form is kept
        (FractionValue(num=1, den=2), "1/2"),
        (FractionValue(whole=2), "2"),
        (FractionValue(whole=1, num=7, den=6), "1 7/6"),
        (Fraction(9, 6), "1 1/2"),  # Fractions are reduced
        (Fraction(4), "4"),
    ],
)
def test_format_value(value, expected):
    assert format_value(value) == expected
