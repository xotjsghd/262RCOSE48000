"""Spoken answers: what a speech recognizer hears, turned into answer boxes."""

import pytest

from mathtoon_engine.schema import InputType
from mathtoon_engine.speech import parse_spoken

F, N = InputType.FRACTION, InputType.INTEGER


@pytest.mark.parametrize(
    ("texts", "input_type", "boxes"),
    [
        (["6분의 1"], F, ("", "1", "6")),
        (["육분의 일"], F, ("", "1", "6")),
        (["육 분의 일"], F, ("", "1", "6")),
        (["십이분의 오"], F, ("", "5", "12")),
        (["삼분의 이"], F, ("", "2", "3")),
        (["삼분의 이요"], F, ("", "2", "3")),
        (["6분의 1이요"], F, ("", "1", "6")),
        (["1과 6분의 1"], F, ("1", "1", "6")),
        (["일과 육분의 일"], F, ("1", "1", "6")),
        (["이와 삼분의 일"], F, ("2", "1", "3")),
        (["2하고 3분의 1"], F, ("2", "1", "3")),
        (["1 1/6"], F, ("1", "1", "6")),
        (["3/4"], F, ("", "3", "4")),
        (["답은 4분의 3입니다"], F, ("", "3", "4")),
        (["5분의 2m"], F, ("", "2", "5")),
        (["6분에 1"], F, ("", "1", "6")),
        (["3"], F, ("3", "", "")),
        (["8"], N, ("8", "", "")),
        (["팔이요"], N, ("8", "", "")),
        (["8이요"], N, ("8", "", "")),
        (["여덟"], N, ("8", "", "")),
        (["열두 개"], N, ("12", "", "")),
        (["십이요"], N, ("12", "", "")),
        (["이십사"], N, ("24", "", "")),
        (["스물넷이요"], N, ("24", "", "")),
    ],
)
def test_spoken_answers(texts, input_type, boxes):
    spoken = parse_spoken(texts, input_type)
    assert spoken.answer is not None, texts
    assert (spoken.answer.whole, spoken.answer.num, spoken.answer.den) == boxes
    assert spoken.heard == texts[0]


def test_first_alternative_that_reads_as_a_number_wins():
    spoken = parse_spoken(["사 분의 삼 개", "안녕", "4분의 3"], F)
    assert spoken.heard == "사 분의 삼 개"
    assert (spoken.answer.num, spoken.answer.den) == ("3", "4")
    spoken = parse_spoken(["안녕하세요", "4분의 3"], F)
    assert spoken.heard == "4분의 3" and spoken.answer.num == "3"


@pytest.mark.parametrize(
    ("texts", "input_type"),
    [
        (["안녕하세요"], F),
        (["6분의 1"], N),  # a fraction for a whole-number blank
        (["팔이"], N),  # two numbers run together
        ([], F),
        ([""], F),
    ],
)
def test_unreadable_speech(texts, input_type):
    spoken = parse_spoken(texts, input_type)
    assert spoken.answer is None
    assert spoken.heard == (texts[0] if texts else "")
