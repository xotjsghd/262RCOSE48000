"""Offline stand-in for an LLM: fills fixed templates with the problem numbers.

Used with LLM_PROVIDER=fake so the backend and admin screens can run the whole generation
pipeline without a key. The output is valid and passes the checks, but the story is plain.
Each genre has its own backgrounds and story frame, and the output uses effects, sound
effects, and bubble styles so the frontend can be tested with them.
"""

from __future__ import annotations

from typing import Any

from mathtoon_engine.draft import Outline, dumps, question_ids
from mathtoon_engine.fraction import format_value
from mathtoon_engine.llm import LLMRequest, LLMResponse
from mathtoon_engine.rules import Problem
from mathtoon_engine.schema import FractionValue, GenreId, MisconceptionRuleId, Operation

_HERO = "hero"
_BUDDY = "buddy"

# A bubble is (speaker, text) or (speaker, text, style).
Line = tuple[str, str] | tuple[str, str, str]


def _char(cid: str, expression: str, pose: str, position: str) -> dict[str, str]:
    return {"id": cid, "expression": expression, "pose": pose, "position": position}


def _bubble(line: Line) -> dict[str, str]:
    speaker, text, *style = line
    return {"speaker": speaker, "text": text, "style": style[0] if style else "normal"}


def _cut(
    cut_id: str,
    background: str,
    characters: list[dict[str, str]],
    bubbles: list[Line],
    diagrams: list[dict[str, Any]] | None = None,
    props: list[str] | None = None,
    effect: str | None = None,
    sfx: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "id": cut_id,
        "background": background,
        "effect": effect,
        "sfx": sfx or [],
        "props": props or [],
        "characters": characters,
        "bubbles": [_bubble(line) for line in bubbles],
        "diagrams": diagrams or [],
    }


def _bar(value: FractionValue, label: str) -> dict[str, Any]:
    if value.num == 0:
        return {"type": "fraction_bar", "den": 1, "shaded": 1, "label": label}
    return {"type": "fraction_bar", "den": value.den, "shaded": value.num, "label": label}


# Per genre: the story frame, and one situation per operation. Every genre uses its three
# backgrounds: `home` for the opening and ending, one for addition, one for subtraction.
_GENRES: dict[GenreId, dict[str, Any]] = {
    GenreId.DUNGEON_ADVENTURE: {
        "home": "bg_dungeon_gate",
        "end": "bg_dungeon_hall",
        "opening": ("조각의 미궁, 새로운 방 앞에 섰다.", "좋아, 이번 방도 가 보자고!"),
        "opening_props": ["🚪"],
        "warning": "파이, 조심해! 조각 규칙을 잘 따져야 해.",
        "arrival": "방 안에 마법 장치가 기다리고 있다.",
        "found": ("방 깊은 곳에서 별 조각이 반짝였다.", "찾았다! 별 조각!"),
        "praise": ("잘했어, 파이! 이번에도 해냈네.", "다음 방도 문제없어!"),
        "title": "조각의 미궁: 마법 장치의 방",
        "summary": "파이와 루트가 분수 장치를 풀고 새로운 별 조각을 찾아 나선다.",
        "beats": ["미궁의 새 방에 들어선다", "마법 장치의 수수께끼를 푼다", "별 조각을 찾는다"],
        "correct_result": "장치가 빛나며 길이 열린다",
        "mishap_outline": "연기가 나거나 밧줄이 엉뚱하게 풀린다",
        Operation.ADD: {
            "background": "bg_potion_room",
            "situation": "물약 섞기",
            "setup": "물약 {a}병과 {b}병을 솥에 모두 부어야 해.",
            "rule": "부은 양을 정확히 외쳐야 문이 열려!",
            "blank": "솥에 부은 물약은 모두 {{{{{qid}}}}}병!",
            "after": "솥이 빛나며 다음 문이 열렸다.",
            "success": "솥이 환하게 빛났다! 딱 맞는 양이야.",
            "mishap": "펑! 솥에서 보라색 연기가 뭉게뭉게 솟았다.",
            "generic": "솥이 부글부글 끓다가 잠잠해졌다.",
            "props": ["🧪", "🧪"],
            "mishap_props": ["💨"],
            "mishap_effect": "boom",
            "mishap_sfx": ["펑"],
            "generic_sfx": ["부글부글"],
            "success_sfx": ["반짝"],
        },
        Operation.SUB: {
            "background": "bg_dungeon_hall",
            "situation": "밧줄 길이",
            "setup": "밧줄 {a}m 중 {b}m는 기둥에 묶어야 해.",
            "rule": "남은 길이를 외치면 밧줄이 풀려!",
            "blank": "남은 밧줄은 {{{{{qid}}}}}m야!",
            "after": "밧줄이 풀리고 건너편 길이 이어졌다.",
            "success": "밧줄이 딱 맞는 길이로 풀렸다!",
            "mishap": "밧줄이 엉뚱하게 늘어나다 툭 풀렸다!",
            "generic": "밧줄이 이리저리 꼬여 버렸다.",
            "props": ["🪢"],
            "mishap_props": ["🪢", "💦"],
            "mishap_effect": "shake",
            "mishap_sfx": ["툭"],
            "generic_sfx": ["뱅글뱅글"],
            "success_sfx": ["스르륵"],
        },
    },
    GenreId.MAGIC_SHOP: {
        "home": "bg_shop_front",
        "end": "bg_shop_front",
        "opening": ("미궁 속 마법 가게에 손님이 찾아왔다.", "어서 오세요! 뭐든 만들어 드려요!"),
        "opening_props": ["🛎️"],
        "warning": "파이, 주문서 숫자를 꼼꼼히 봐야 해.",
        "arrival": "주문을 해결할 마법 도구가 기다리고 있다.",
        "found": ("손님이 고맙다며 별 조각을 건넸다.", "받았다! 별 조각!"),
        "praise": ("잘했어, 파이! 주문 완료야.", "다음 손님도 문제없어!"),
        "title": "신비한 가게: 엉뚱한 주문",
        "summary": "파이와 루트가 마법 가게에서 손님의 엉뚱한 주문을 해결하고 별 조각을 받는다.",
        "beats": [
            "가게에 손님이 찾아온다",
            "마법 도구로 주문을 해결한다",
            "보수로 별 조각을 받는다",
        ],
        "correct_result": "마법 도구가 움직여 주문이 완성된다",
        "mishap_outline": "가게 물건이 엉뚱하게 부풀거나 엉킨다",
        Operation.ADD: {
            "background": "bg_shop_kitchen",
            "situation": "레시피 계량",
            "setup": "우유 {a}컵과 {b}컵을 반죽에 모두 넣어야 해.",
            "rule": "넣은 양을 정확히 외쳐야 오븐이 켜져!",
            "blank": "반죽에 넣은 우유는 모두 {{{{{qid}}}}}컵!",
            "after": "오븐이 켜지고 케이크가 부풀기 시작했다.",
            "success": "케이크가 폭신하게 딱 맞게 부풀었다!",
            "mishap": "펑! 케이크가 풍선처럼 부풀어 터졌다.",
            "generic": "반죽이 부글부글 끓다가 가라앉았다.",
            "props": ["🥛", "🥣"],
            "mishap_props": ["🎂", "💨"],
            "mishap_effect": "boom",
            "mishap_sfx": ["펑"],
            "generic_sfx": ["부글부글"],
            "success_sfx": ["반짝"],
        },
        Operation.SUB: {
            "background": "bg_shop_storage",
            "situation": "리본 길이",
            "setup": "리본 {a}m 중 {b}m는 선물 상자에 썼어.",
            "rule": "남은 길이를 외치면 리본이 감겨!",
            "blank": "남은 리본은 {{{{{qid}}}}}m야!",
            "after": "리본이 스르륵 감기며 선반 문이 열렸다.",
            "success": "리본이 딱 맞는 길이로 감겼다!",
            "mishap": "리본이 엉뚱하게 늘어나 파이를 칭칭 감았다!",
            "generic": "리본이 이리저리 엉켜 버렸다.",
            "props": ["🎀"],
            "mishap_props": ["🎀", "🌀"],
            "mishap_effect": "shake",
            "mishap_sfx": ["칭칭"],
            "generic_sfx": ["뱅글뱅글"],
            "success_sfx": ["스르륵"],
        },
    },
    GenreId.SCHOOL_MISCHIEF: {
        "home": "bg_school_classroom",
        "end": "bg_school_classroom",
        "opening": ("체험학습 날, 파이는 사람 학교에 왔다.", "와, 여기가 학교구나! 신난다!"),
        "opening_props": ["🏫"],
        "warning": "쉿! 나는 숨어 있을게. 조심해, 파이.",
        "arrival": "오늘도 학교에 작은 소동이 기다리고 있다.",
        "found": ("가방 속에서 별 조각이 반짝였다.", "찾았다! 별 조각!"),
        "praise": ("잘했어, 파이! 들키지도 않았어.", "내일도 문제없어!"),
        "title": "학교 대소동: 체험학습 첫날",
        "summary": "체험학습을 온 파이가 루트를 숨긴 채 학교 행사의 분수 소동을 해결한다.",
        "beats": [
            "사람 학교에 체험학습을 온다",
            "지팡이로 학교 소동을 해결한다",
            "별 조각을 찾는다",
        ],
        "correct_result": "지팡이 마법으로 일이 척척 풀린다",
        "mishap_outline": "학교 물건이 엉뚱하게 튀어 오르거나 꼬인다",
        Operation.ADD: {
            "background": "bg_school_cafeteria",
            "situation": "피자 파티",
            "setup": "피자 {a}판과 {b}판을 한 상자에 모두 담아야 해.",
            "rule": "담은 양을 외치면 지팡이가 상자를 닫아 줘!",
            "blank": "상자에 담은 피자는 모두 {{{{{qid}}}}}판!",
            "after": "상자가 착 닫히고 친구들이 박수를 쳤다.",
            "success": "피자 상자가 딱 맞게 닫혔다!",
            "mishap": "펑! 피자 조각이 천장까지 튀어 올랐다.",
            "generic": "상자 뚜껑이 덜컹거리다 멈췄다.",
            "props": ["🍕", "📦"],
            "mishap_props": ["🍕", "💨"],
            "mishap_effect": "boom",
            "mishap_sfx": ["펑"],
            "generic_sfx": ["덜컹"],
            "success_sfx": ["착"],
        },
        Operation.SUB: {
            "background": "bg_school_playground",
            "situation": "줄다리기 줄 길이",
            "setup": "줄다리기 줄 {a}m 중 {b}m는 잘라서 썼어.",
            "rule": "남은 길이를 외치면 지팡이가 줄을 펴 줘!",
            "blank": "남은 줄은 {{{{{qid}}}}}m야!",
            "after": "줄이 쭉 펴지고 운동회가 시작됐다.",
            "success": "줄이 딱 맞는 길이로 쭉 펴졌다!",
            "mishap": "줄이 엉뚱하게 늘어나 운동장을 빙빙 감았다!",
            "generic": "줄이 이리저리 꼬여 버렸다.",
            "props": ["🪢"],
            "mishap_props": ["🪢", "🌀"],
            "mishap_effect": "shake",
            "mishap_sfx": ["빙빙"],
            "generic_sfx": ["뱅글뱅글"],
            "success_sfx": ["쭉"],
        },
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
        MisconceptionRuleId.BORROW_AS_TEN: f"받아내린 1은 {big_l}/{big_l}이야. 10이 아니야!",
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


def _question_scenes(genre: GenreId, qid: str, problem: Problem) -> dict[str, Any]:
    setting = _GENRES[genre][problem.operation]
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
                        [
                            ("narrator", setting["mishap"]),
                            (_HERO, "으악! 왜 이렇게 된 거야?", "shout"),
                        ],
                        props=setting["mishap_props"],
                        effect=setting["mishap_effect"],
                        sfx=setting["mishap_sfx"],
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
                    effect="sparkle",
                    sfx=setting["success_sfx"],
                )
            ]
        },
        "generic": {
            "cuts": [
                _cut(
                    f"{qid}_generic_1",
                    bg,
                    [hero_left, _char(_BUDDY, "neutral", "stand", "right")],
                    [("narrator", setting["generic"]), (_HERO, "어라? 뭔가 이상한데?", "thought")],
                    effect="shake",
                    sfx=setting["generic_sfx"],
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
                    effect="flash",
                ),
            ]
        },
    }


def _draft(genre: GenreId, problems: list[Problem], outline: Outline) -> dict[str, Any]:
    frame = _GENRES[genre]
    both = [_char(_HERO, "happy", "stand", "left"), _char(_BUDDY, "neutral", "stand", "right")]
    narration, hero_line = frame["opening"]
    cuts = [
        _cut(
            "c01",
            frame["home"],
            [_char(_HERO, "happy", "stand", "left")],
            [("narrator", narration), (_HERO, hero_line)],
            props=frame["opening_props"],
        ),
        _cut(
            "c02",
            frame["home"],
            [_char(_HERO, "happy", "point", "left"), _char(_BUDDY, "confused", "stand", "right")],
            [(_BUDDY, frame["warning"], "shout"), (_HERO, "걱정 마, 루트!")],
        ),
        _cut(
            "c03",
            frame[problems[0].operation]["background"],
            both,
            [("narrator", frame["arrival"])],
        ),
    ]
    for qid, problem in zip(question_ids(problems), problems, strict=True):
        setting = frame[problem.operation]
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
    found, cheer = frame["found"]
    praise, reply = frame["praise"]
    cuts += [
        _cut(
            f"c{number:02d}",
            frame["end"],
            [_char(_HERO, "happy", "point", "center")],
            [("narrator", found), (_HERO, cheer, "shout")],
            props=["⭐"],
            effect="bounce",
            sfx=["짠"],
        ),
        _cut(
            f"c{number + 1:02d}",
            frame["end"],
            [_char(_HERO, "happy", "stand", "left"), _char(_BUDDY, "happy", "stand", "right")],
            [(_BUDDY, praise), (_HERO, reply)],
        ),
    ]
    return {
        "title": outline.title,
        "summary": outline.summary,
        "cuts": cuts,
        "questions": [
            _question_scenes(genre, qid, problem)
            for qid, problem in zip(question_ids(problems), problems, strict=True)
        ],
    }


def _outline(genre: GenreId, problems: list[Problem]) -> dict[str, Any]:
    frame = _GENRES[genre]
    return {
        "title": frame["title"],
        "summary": frame["summary"],
        "beats": frame["beats"],
        "questions": [
            {
                "id": qid,
                "situation": frame[p.operation]["situation"],
                "correct_result": frame["correct_result"],
                "mishap": frame["mishap_outline"],
            }
            for qid, p in zip(question_ids(problems), problems, strict=True)
        ],
    }


class FakeLLM:
    model = "fake"

    def complete(self, request: LLMRequest) -> LLMResponse:
        problems: list[Problem] = request.context["problems"]
        spec = request.context.get("spec")
        genre = spec.genre if spec else GenreId.DUNGEON_ADVENTURE
        if request.task == "outline":
            data = _outline(genre, problems)
        else:
            data = _draft(genre, problems, request.context["outline"])
        text = dumps(data)
        prompt_chars = len(request.system) + sum(len(m.content) for m in request.messages)
        # Rough token estimate so usage numbers are not zero during development.
        return LLMResponse(text=text, input_tokens=prompt_chars // 2, output_tokens=len(text) // 2)
