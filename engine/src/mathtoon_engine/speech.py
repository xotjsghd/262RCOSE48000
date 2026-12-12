"""Turn what a speech recognizer heard into answer boxes ("일과 육분의 일" -> 1, 1, 6).

Recognizers return digits ("1과 6분의 1") or Hangul numbers ("육분의 일"), sometimes with an
ending ("이요", "입니다") or a unit ("m", "개"). Alternatives are tried in order; the first that
reads as a number wins. The student still sees the boxes and presses 확인 to submit.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterator, Sequence

from mathtoon_engine.schema import InputType, RawAnswer, SpokenAnswer

_SINO_DIGITS = {
    "영": 0,
    "공": 0,
    "일": 1,
    "이": 2,
    "삼": 3,
    "사": 4,
    "오": 5,
    "육": 6,
    "륙": 6,
    "칠": 7,
    "팔": 8,
    "구": 9,
}
_SINO_PLACES = {"백": 100, "십": 10}
_NATIVE_UNITS = {
    "하나": 1,
    "한": 1,
    "둘": 2,
    "두": 2,
    "셋": 3,
    "세": 3,
    "석": 3,
    "넷": 4,
    "네": 4,
    "다섯": 5,
    "여섯": 6,
    "일곱": 7,
    "여덟": 8,
    "아홉": 9,
}
_NATIVE_TENS = {"열": 10, "스물": 20, "스무": 20}

_LEADING = ("정답은", "답은", "정답", "답", "음", "어", "그러니까")
# Sentence endings, shortest first: "십이요" reads as 12 + 요 before 10 + 이요.
_ENDINGS = ("", "요", "야", "다", "이요", "이야", "이다", "예요", "이에요", "입니다")
_UNITS = re.compile(r"(개|조각|칸|컵|센티미터|센티|미터|cm|m|리터|l|킬로그램|kg)$")
_CONNECTORS = ("그리고", "하고", "이랑", "랑", "과", "와")
_SLASH_MIXED = re.compile(r"^(\d+)\s+(\d+)\s*/\s*(\d+)$")
_SLASH = re.compile(r"^(\d+)\s*/\s*(\d+)$")
_OF = re.compile(r"분\s*(?:의|에)")


def _sino(word: str) -> int | None:
    total, digit, last_place = 0, None, 1000
    for ch in word:
        if ch in _SINO_DIGITS:
            if digit is not None:
                return None  # two digits in a row ("팔이")
            digit = _SINO_DIGITS[ch]
        elif ch in _SINO_PLACES:
            place = _SINO_PLACES[ch]
            if place >= last_place or digit == 0:
                return None
            total += (1 if digit is None else digit) * place
            digit, last_place = None, place
        else:
            return None
    if digit == 0 and total:
        return None
    return total + (digit or 0)


def _native(word: str) -> int | None:
    for tens_word, tens in [("", 0), *_NATIVE_TENS.items()]:
        if not word.startswith(tens_word):
            continue
        rest = word[len(tens_word) :]
        if rest == "" and tens:
            return tens
        if rest in _NATIVE_UNITS and not (tens_word == "스무"):
            return tens + _NATIVE_UNITS[rest]
    return None


def _number(word: str) -> int | None:
    word = word.strip()
    if not word:
        return None
    if word.isdigit():
        return int(word)
    return (
        _sino(word)
        if all(ch in _SINO_DIGITS or ch in _SINO_PLACES for ch in word)
        else (_native(word))
    )


def _boxes(whole: int | None, num: int | None, den: int | None) -> RawAnswer:
    return RawAnswer(
        whole="" if whole is None else str(whole),
        num="" if num is None else str(num),
        den="" if den is None else str(den),
    )


def _read(text: str) -> RawAnswer | None:
    """The boxes one cleaned phrase stands for, or None."""
    if match := _SLASH_MIXED.match(text):
        return _boxes(*(int(g) for g in match.groups()))
    if match := _SLASH.match(text):
        return _boxes(None, int(match[1]), int(match[2]))

    parts = _OF.split(text)
    if len(parts) == 1:
        value = _number(text.replace(" ", ""))
        return None if value is None else _boxes(value, None, None)
    if len(parts) != 2:
        return None

    left, right = parts
    num = _number(right.replace(" ", ""))
    for connector in _CONNECTORS:
        left = left.replace(connector, " ")
    words = left.split()
    if num is None or not 1 <= len(words) <= 2:
        return None
    numbers = [_number(word) for word in words]
    if any(n is None for n in numbers):
        return None
    whole, den = (None, numbers[0]) if len(numbers) == 1 else numbers
    if den == 0:
        return None
    return _boxes(whole, num, den)


def _candidates(text: str) -> Iterator[str]:
    text = unicodedata.normalize("NFKC", text).lower()
    text = re.sub(r"[.,!?~…\"']", " ", text).strip()
    stripped = True
    while stripped:
        stripped = False
        for word in _LEADING:
            if text.startswith(word):
                text, stripped = text[len(word) :].strip(), True
    for ending in _ENDINGS:
        if ending and not text.endswith(ending):
            continue
        body = text[: len(text) - len(ending)].strip()
        yield body
        unitless = _UNITS.sub("", body).strip()
        if unitless != body:
            yield unitless


def parse_spoken(texts: Sequence[str], input_type: InputType) -> SpokenAnswer:
    """The first recognizer alternative that reads as an answer of the right type."""
    for text in texts:
        for candidate in _candidates(text):
            answer = _read(candidate) if candidate else None
            if answer is None:
                continue
            if input_type == InputType.INTEGER and (answer.num or answer.den):
                continue
            return SpokenAnswer(heard=text, answer=answer)
    return SpokenAnswer(heard=texts[0] if texts else "", answer=None)
