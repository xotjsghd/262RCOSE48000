"""Offline stand-in for an LLM: fills fixed templates with the problem numbers.

Used with LLM_PROVIDER=fake so the backend and admin screens can run the whole generation
pipeline without a key. The output is valid and passes the checks, but the story is plain.
"""

from __future__ import annotations

from typing import Any

from mathtoon_engine.draft import Outline, dumps, question_ids
from mathtoon_engine.fraction import format_value
from mathtoon_engine.llm import LLMRequest, LLMResponse
from mathtoon_engine.rules import Problem
from mathtoon_engine.schema import FractionValue, MisconceptionRuleId, Operation

_HERO = "hero"
_BUDDY = "buddy"


def _char(cid: str, expression: str, pose: str, position: str) -> dict[str, str]:
    return {"id": cid, "expression": expression, "pose": pose, "position": position}


def _cut(
    cut_id: str,
    background: str,
    characters: list[dict[str, str]],
    bubbles: list[tuple[str, str]],
    diagrams: list[dict[str, Any]] | None = None,
    props: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "id": cut_id,
        "background": background,
        "props": props or [],
        "characters": characters,
        "bubbles": [{"speaker": speaker, "text": text} for speaker, text in bubbles],
        "diagrams": diagrams or [],
    }


def _bar(value: FractionValue, label: str) -> dict[str, Any]:
    if value.num == 0:
        return {"type": "fraction_bar", "den": 1, "shaded": 1, "label": label}
    return {"type": "fraction_bar", "den": value.den, "shaded": value.num, "label": label}


_SETTINGS = {
    Operation.ADD: {
        "background": "bg_potion_room",
        "setup": "물약 {a}병과 {b}병을 솥에 모두 부어야 해.",
        "rule": "부은 양을 정확히 외쳐야 문이 열려!",
        "blank": "솥에 부은 물약은 모두 {{{{{qid}}}}}병!",
        "after": "솥이 빛나며 다음 문이 열렸다.",
        "success": "솥이 환하게 빛났다! 딱 맞는 양이야.",
        "mishap": "펑! 솥에서 보라색 연기가 피어올랐다.",
        "generic": "솥이 부글부글 끓다가 잠잠해졌다.",
        "props": ["🧪", "🧪"],
        "mishap_props": ["💨"],
    },
    Operation.SUB: {
        "background": "bg_dungeon_hall",
        "setup": "밧줄 {a}m 중 {b}m는 기둥에 묶어야 해.",
        "rule": "남은 길이를 외치면 밧줄이 풀려!",
        "blank": "남은 밧줄은 {{{{{qid}}}}}m야!",
        "after": "밧줄이 풀리고 건너편 길이 이어졌다.",
        "success": "밧줄이 딱 맞는 길이로 풀렸다!",
        "mishap": "밧줄이 엉뚱하게 늘어나다 툭 풀렸다!",
        "generic": "밧줄이 이리저리 꼬여 버렸다.",
        "props": ["🪢"],
        "mishap_props": ["🪢", "💦"],
    },
}


_RULE_KEYS = {
    MisconceptionRuleId.COMBINE_NUM_DEN: "combine",
    MisconceptionRuleId.NUM_NOT_SCALED: "notscaled",
    MisconceptionRuleId.BORROW_AS_TEN: "borrow",
}


def _hint(rule: MisconceptionRuleId, problem: Problem) -> str:
    verb = "더하면" if problem.operation == Operation.ADD else "빼면"
    big_l = problem.common_den
    return {
        MisconceptionRuleId.COMBINE_NUM_DEN: f"분자끼리, 분모끼리 {verb} 안 돼. 분모부터 맞춰 봐!",
        MisconceptionRuleId.NUM_NOT_SCALED: "분모를 바꾸면 분자에도 같은 수를 곱해야 해!",
        MisconceptionRuleId.BORROW_AS_TEN: f"받아내린 1은 10이 아니라 {big_l}/{big_l}이야!",
    }[rule]


def _explanation_lines(problem: Problem) -> tuple[str, str]:
    a, b = problem.operands
    big_l = problem.common_den
    a_num, b_num = a.num * big_l // a.den, b.num * big_l // b.den
    a_conv = format_value(FractionValue(whole=a.whole, num=a_num, den=big_l))
    b_conv = format_value(FractionValue(whole=b.whole, num=b_num, den=big_l))
    sign = "+" if problem.operation == Operation.ADD else "−"
    first = f"분모를 맞추면 {a_conv} {sign} {b_conv}."
    if problem.operation == Operation.SUB and a_num < b_num:
        borrowed = format_value(FractionValue(whole=a.whole - 1, num=a_num + big_l, den=big_l))
        return first, f"받아내리면 {borrowed} − {b_conv}."
    return first, "이제 같은 크기 조각끼리 계산하면 돼."


def _question_scenes(qid: str, problem: Problem) -> dict[str, Any]:
    setting = _SETTINGS[problem.operation]
    bg = setting["background"]
    answer = format_value(problem.answer)
    hero_left = _char(_HERO, "confused", "stand", "left")

    misconceptions = []
    for rule, wrong in problem.rule_answers.items():
        key = _RULE_KEYS[rule]
        misconceptions.append(
            {
                "rule": rule.value,
                "cuts": [
                    _cut(
                        f"{qid}_{key}_1",
                        bg,
                        [_char(_HERO, "surprised", "point", "left")],
                        [("narrator", setting["mishap"]), (_HERO, "으악! 왜 이렇게 된 거야?")],
                        props=setting["mishap_props"],
                    ),
                    _cut(
                        f"{qid}_{key}_2",
                        bg,
                        [hero_left, _char(_BUDDY, "neutral", "point", "right")],
                        [
                            (_BUDDY, f"{format_value(wrong)} 말고 다시 계산해 봐."),
                            (_BUDDY, _hint(rule, problem)),
                        ],
                    ),
                ],
            }
        )

    first, second = _explanation_lines(problem)
    return {
        "id": qid,
        "misconceptions": misconceptions,
        "correct": {
            "cuts": [
                _cut(
                    f"{qid}_correct_1",
                    bg,
                    [
                        _char(_HERO, "happy", "point", "left"),
                        _char(_BUDDY, "happy", "stand", "right"),
                    ],
                    [("narrator", setting["success"]), (_BUDDY, f"정확해! 답은 {answer}!")],
                    props=["✨"],
                )
            ]
        },
        "generic": {
            "cuts": [
                _cut(
                    f"{qid}_generic_1",
                    bg,
                    [hero_left, _char(_BUDDY, "neutral", "stand", "right")],
                    [("narrator", setting["generic"]), (_HERO, "어? 이게 아닌가 봐.")],
                ),
                _cut(
                    f"{qid}_generic_2",
                    bg,
                    [
                        _char(_HERO, "neutral", "stand", "left"),
                        _char(_BUDDY, "neutral", "point", "right"),
                    ],
                    [(_BUDDY, "두 분모를 똑같이 맞춘 다음 다시 계산해 봐!")],
                ),
            ]
        },
        "explanation": {
            "cuts": [
                _cut(
                    f"{qid}_explain_1",
                    bg,
                    [
                        _char(_HERO, "neutral", "stand", "left"),
                        _char(_BUDDY, "neutral", "point", "right"),
                    ],
                    [(_BUDDY, first), (_BUDDY, second)],
                ),
                _cut(
                    f"{qid}_explain_2",
                    bg,
                    [
                        _char(_HERO, "happy", "point", "left"),
                        _char(_BUDDY, "happy", "stand", "right"),
                    ],
                    [(_BUDDY, f"계산하면 {answer}!"), (_HERO, f"알았다! 답은 {answer}!")],
                    [_bar(problem.answer, f"답 {answer}")],
                ),
            ]
        },
    }


def _draft(problems: list[Problem], outline: Outline) -> dict[str, Any]:
    both = [_char(_HERO, "happy", "stand", "left"), _char(_BUDDY, "neutral", "stand", "right")]
    cuts = [
        _cut(
            "c01",
            "bg_dungeon_gate",
            [_char(_HERO, "happy", "stand", "left")],
            [
                ("narrator", "조각의 미궁, 새로운 방 앞에 섰다."),
                (_HERO, "좋아, 이번 방도 가 보자고!"),
            ],
            props=["🚪"],
        ),
        _cut(
            "c02",
            "bg_dungeon_gate",
            [_char(_HERO, "happy", "point", "left"), _char(_BUDDY, "confused", "stand", "right")],
            [(_BUDDY, "파이, 조심해! 조각 규칙을 잘 따져야 해."), (_HERO, "걱정 마, 루트!")],
        ),
        _cut(
            "c03",
            _SETTINGS[problems[0].operation]["background"],
            both,
            [("narrator", "방 안에 마법 장치가 기다리고 있다.")],
        ),
    ]
    for qid, problem in zip(question_ids(problems), problems, strict=True):
        setting = _SETTINGS[problem.operation]
        a, b = problem.operands
        number = len(cuts) + 1
        diagrams = []
        if a.whole == 0 and b.whole == 0:
            diagrams = [_bar(a, format_value(a)), _bar(b, format_value(b))]
        cuts += [
            _cut(
                f"c{number:02d}",
                setting["background"],
                [
                    _char(_HERO, "neutral", "stand", "left"),
                    _char(_BUDDY, "neutral", "point", "right"),
                ],
                [
                    (_BUDDY, setting["setup"].format(a=format_value(a), b=format_value(b))),
                    (_BUDDY, setting["rule"]),
                ],
                diagrams,
                props=setting["props"],
            ),
            _cut(
                f"c{number + 1:02d}",
                setting["background"],
                [
                    _char(_HERO, "happy", "point", "left"),
                    _char(_BUDDY, "neutral", "stand", "right"),
                ],
                [(_HERO, setting["blank"].format(qid=qid))],
            ),
            _cut(
                f"c{number + 2:02d}",
                setting["background"],
                both,
                [("narrator", setting["after"])],
            ),
        ]
    number = len(cuts) + 1
    cuts += [
        _cut(
            f"c{number:02d}",
            "bg_dungeon_hall",
            [_char(_HERO, "happy", "point", "center")],
            [("narrator", "방 깊은 곳에서 별 조각이 반짝였다."), (_HERO, "찾았다! 별 조각!")],
            props=["⭐"],
        ),
        _cut(
            f"c{number + 1:02d}",
            "bg_dungeon_hall",
            [_char(_HERO, "happy", "stand", "left"), _char(_BUDDY, "happy", "stand", "right")],
            [(_BUDDY, "잘했어, 파이! 이번에도 해냈네."), (_HERO, "다음 방도 문제없어!")],
        ),
    ]
    return {
        "title": outline.title,
        "summary": outline.summary,
        "cuts": cuts,
        "questions": [
            _question_scenes(qid, problem)
            for qid, problem in zip(question_ids(problems), problems, strict=True)
        ],
    }


def _outline(problems: list[Problem]) -> dict[str, Any]:
    return {
        "title": "조각의 미궁: 마법 장치의 방",
        "summary": "파이와 루트가 분수 장치를 풀고 새로운 별 조각을 찾아 나선다.",
        "beats": ["미궁의 새 방에 들어선다", "마법 장치의 수수께끼를 푼다", "별 조각을 찾는다"],
        "questions": [
            {
                "id": qid,
                "situation": "물약 섞기" if p.operation == Operation.ADD else "밧줄 길이",
                "correct_result": "장치가 빛나며 길이 열린다",
                "mishap": "연기가 나거나 밧줄이 엉뚱하게 풀린다",
            }
            for qid, p in zip(question_ids(problems), problems, strict=True)
        ],
    }


class FakeLLM:
    model = "fake"

    def complete(self, request: LLMRequest) -> LLMResponse:
        problems: list[Problem] = request.context["problems"]
        if request.task == "outline":
            data = _outline(problems)
        else:
            data = _draft(problems, request.context["outline"])
        text = dumps(data)
        prompt_chars = len(request.system) + sum(len(m.content) for m in request.messages)
        # Rough token estimate so usage numbers are not zero during development.
        return LLMResponse(text=text, input_tokens=prompt_chars // 2, output_tokens=len(text) // 2)
