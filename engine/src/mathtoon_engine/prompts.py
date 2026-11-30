"""Generation prompts. Bump PROMPT_VERSION whenever the wording changes.

Generation runs in two steps: an outline, then the full episode draft.
"""

from __future__ import annotations

from pathlib import Path

from mathtoon_engine.draft import Outline, dumps, episode_to_draft
from mathtoon_engine.fraction import format_value
from mathtoon_engine.rules import RULE_DESCRIPTIONS, Problem
from mathtoon_engine.schema import (
    GENRE_BACKGROUNDS,
    GENRE_LABELS,
    MAX_BUBBLE_CHARS,
    MAX_BUBBLES_PER_CUT,
    MAX_CHARACTERS_PER_CUT,
    MAX_DIAGRAMS_PER_CUT,
    MAX_MAIN_CUTS,
    MAX_PROPS_PER_CUT,
    MAX_SFX_CHARS,
    MAX_SFX_PER_CUT,
    MIN_MAIN_CUTS,
    UNIT_LABELS,
    Episode,
    Expression,
    GenerationSpec,
    GenreId,
    Operation,
    Pose,
    Position,
)

PROMPT_VERSION = "gen-v4"

SAMPLE_EPISODE_PATH = Path(__file__).resolve().parents[3] / "content" / "sample_episode.json"

GENRE_WORLDS: dict[GenreId, str] = {
    GenreId.DUNGEON_ADVENTURE: """\
## 세계관: 조각의 미궁 (던전 판타지 어드벤처)
- 옛 대마법사가 '온전한 별'을 조각내어 숨긴 지하 미궁.
- 미궁의 문, 함정, 물약, 보물은 모두 '조각(분수)'의 규칙으로 움직인다.
- 미궁의 마법 도구는 외친 숫자대로 움직인다. 맞는 수를 외치면 길이 열리고, 틀린 수를 외치면 엉뚱한 일이 벌어진다.
- 최종 목표는 별 조각을 모아 하나의 온전한 별(= 1)을 완성하는 것. 에피소드 1편 = 미궁의 방 하나를 통과하는 이야기.
- 분수 소재 예: 물약 섞기, 끊어진 다리·밧줄 길이, 횃불 연료 시간, 보물 나누기, 자물쇠 눈금, 모래시계.
- 배경: bg_dungeon_gate(미궁 입구), bg_dungeon_hall(복도·구덩이), bg_potion_room(물약 방).""",
    GenreId.MAGIC_SHOP: """\
## 세계관: 신비한 가게 (마법 가게 코미디)
- 조각의 미궁 한가운데 있는 작은 마법 가게. 파이는 이곳에서 아르바이트를 하며 별 조각을 모은다.
- 요정, 골렘, 말하는 고양이 같은 손님이 엉뚱한 주문을 들고 찾아온다.
- 가게의 마법 도구(계량컵, 오븐, 저울, 리본 기계)는 외친 숫자대로 움직인다. 맞는 수를 외치면 주문이 완성되고, 틀린 수를 외치면 엉뚱한 일이 벌어진다.
- 에피소드 1편 = 손님의 주문 하나를 해결하는 이야기. 주문을 마치면 손님이 보수로 별 조각을 준다.
- 분수 소재 예: 레시피 계량, 케이크·파이 나누기, 리본 길이, 반죽 무게, 병 채우기.
- 배경: bg_shop_front(가게 입구·계산대), bg_shop_kitchen(주방), bg_shop_storage(창고).""",
    GenreId.SCHOOL_MISCHIEF: """\
## 세계관: 학교 대소동 (학교 코미디)
- 견습 모험가 파이가 사람들의 초등학교로 체험학습을 왔다. 정령인 루트는 들키면 안 되어서 가방이나 필통 뒤에 숨어 다닌다.
- 파이의 눈금 지팡이는 외친 숫자대로 움직인다. 맞는 수를 외치면 일이 척척 풀리고, 틀린 수를 외치면 학교가 엉망이 되는 소동이 벌어진다.
- 친구들과 선생님은 지팡이 마법을 신기한 마술쇼로 여긴다. 루트가 들킬 뻔하는 순간이 웃음 포인트.
- 에피소드 1편 = 학교 행사 하나(급식, 피자 파티, 운동회 등)를 무사히 마치는 이야기. 마치면 가방 속에서 별 조각이 빛난다.
- 분수 소재 예: 급식 나누기, 피자 파티, 이어달리기 거리, 줄다리기 줄 길이, 화분에 물 주기.
- 배경: bg_school_classroom(교실), bg_school_cafeteria(급식실), bg_school_playground(운동장).""",
}

CHARACTERS = """\
## 캐릭터
- 파이 (id: hero): 초등 고학년 또래의 견습 모험가. 탐구심 많고 호기롭고 영민하다. 궁금한 건 바로 뛰어든다.
  말투: 웹툰·애니 주인공식 반말. 예) "좋아, 가 보자고!", "잠깐, 이거 뭔가 수상한데?"
  역할: 빈칸의 답을 말하는 인물. 학생이 파이 대신 답을 정한다. 틀리면 파이가 서두르다 실수한 것으로 연출하고, 재도전에서 스스로 깨닫는다.
- 루트 (id: buddy): 미궁 지도에 깃든 작은 랜턴 정령. 공중에 떠서 파이를 따라다닌다. 신중하고 아는 게 많지만 겁이 많다.
  말투: 걱정 많은 반말. 예) "파이, 또 그냥 막 하려고?", "잠깐! 조각 크기부터 맞춰야지!"
  역할: 상황 설명, 오답 뒤 힌트, 해설.
- 나레이션 (speaker: narrator): 장면 설명용 사각형 박스. characters에 넣지 않는다.
- 그 밖의 인물(손님, 친구, 선생님 등)은 그림이 없다. characters에 넣지 않고 나레이션이나 파이·루트의 대사로만 등장시킨다."""

STORY_RULES = """\
## 연출 원칙
- 실패 장면은 코믹하고 안전하게: 펑 하고 연기, 슬라임에 퐁당, 문이 엉뚱한 방으로 열림.
- 부상, 공포, 죽음, 욕설, 학생을 놀리는 표현은 절대 쓰지 않는다.
- 오개념 장면은 그 오개념대로 계산한 값이 이야기 속에서 실제로 일으키는 결과를 보여 준다.
  외친 값이 정답보다 크면 '너무 많아서/길어서', 작으면 '모자라서/짧아서' 생기는 일로 연출한다.
- 같은 문항의 실패 장면(각 오개념 장면, generic)은 사건이 서로 겹치지 않게 다르게 만든다.
  예: 하나가 '슬라임에 퐁당'이면 다른 하나는 '다리가 휘어 미끄럼틀이 됨'처럼.
- 힌트는 정답을 직접 말하지 않고, 왜 틀렸는지 깨닫게 한다.
- 해설은 루트가 분수 막대로 계산 과정을 보여 주고, 마지막에 정답을 말한다.
- 초등 5학년이 읽기 쉬운 짧은 문장으로 쓴다."""

MATH_RULES = """\
## 숫자 규칙
- 숫자는 주어진 문항의 값만 쓴다. 새로운 수를 만들거나 계산 결과를 바꾸지 않는다.
- 문항의 두 수는 빈칸이 나오기 전 본편 대사에 그대로 적는다 (예: "3 1/6m", "1/2병").
- 표기: 대분수는 "3 1/6", 진분수는 "1/2". 빼기 기호는 "−"."""


def system_prompt(genre: GenreId) -> str:
    return "\n\n".join(
        [
            "너는 초등 고학년용 인터랙티브 수학 학습만화 'MathToon'의 시나리오 작가야.\n"
            "출력은 요청한 형식의 JSON 객체 하나뿐이야. 설명, 마크다운, 코드 블록 없이 JSON만 출력해.",
            GENRE_WORLDS[genre],
            CHARACTERS,
            STORY_RULES,
            MATH_RULES,
        ]
    )


def _problem_lines(problems: list[Problem]) -> str:
    lines = []
    for index, problem in enumerate(problems, start=1):
        a, b = (format_value(o) for o in problem.operands)
        sign, name = ("+", "덧셈") if problem.operation == Operation.ADD else ("−", "뺄셈")
        answer = problem.answer.to_fraction()
        lines.append(
            f"q{index} ({name}): {a} {sign} {b} = {format_value(problem.answer)} "
            f"(공통분모 {problem.common_den})"
        )
        lines.append("  오개념 장면이 필요한 규칙:")
        for rule, wrong in problem.rule_answers.items():
            direction = "정답보다 큼" if wrong.to_fraction() > answer else "정답보다 작음"
            lines.append(
                f"  - {rule.value}: {RULE_DESCRIPTIONS[rule]} → 학생 답: "
                f'"{format_value(wrong)}" ({direction})'
            )
    return "\n".join(lines)


def _conditions(spec: GenerationSpec) -> str:
    lines = [
        f"- 단원: {UNIT_LABELS[spec.unit]}",
        f"- 장르: {GENRE_LABELS[spec.genre]}",
    ]
    if spec.notes:
        lines.append(f"- 운영자 요청: {spec.notes}")
    return "\n".join(lines)


def outline_prompt(spec: GenerationSpec, problems: list[Problem]) -> str:
    ids = ", ".join(f"q{i}" for i in range(1, len(problems) + 1))
    return f"""\
아래 조건과 문항으로 에피소드 1편의 개요를 짜 줘.

## 에피소드 조건
{_conditions(spec)}

## 문항 (나오는 순서대로)
{_problem_lines(problems)}

## 출력 형식 (JSON)
{{
  "title": "에피소드 제목 (40자 이하)",
  "summary": "한두 문장 줄거리 (100자 이하)",
  "beats": ["본편 흐름을 순서대로 한 줄씩 (3~{MAX_MAIN_CUTS}개)"],
  "questions": [
    {{
      "id": "q1",
      "situation": "이 문항의 숫자가 이야기 속 어떤 물건·장치로 등장하는지",
      "correct_result": "파이가 정답을 외쳤을 때 일어나는 일",
      "mishap": "틀린 값을 외쳤을 때 일어나는 엉뚱하고 안전한 일 (값이 크거나 작은 경우 모두)"
    }}
  ]
}}
questions의 id는 {ids} 순서 그대로 쓴다.
샘플과 같은 상황(물약 섞기, 밧줄)은 운영자 요청이 없으면 피한다."""


def _id_lists(genre: GenreId) -> str:
    def values(members) -> str:
        return ", ".join(member.value for member in members)

    return f"""\
- background (이 장르 배경만): {values(GENRE_BACKGROUNDS[genre])}
- characters[].id: hero, buddy / expression: {values(Expression)} / pose: {values(Pose)}
- characters[].position: {values(Position)}
- bubbles[].speaker: hero, buddy, narrator"""


def _format_rules(problems: list[Problem], genre: GenreId) -> str:
    ids = ", ".join(f"{{{{q{i}}}}}" for i in range(1, len(problems) + 1))
    return f"""\
## 형식 규칙
- 본편(cuts)은 {MIN_MAIN_CUTS}~{MAX_MAIN_CUTS}컷. 본편 컷 id는 c01, c02, ... 순서.
- 분기 컷 id: q1_correct_1, q1_combine_1, q1_notscaled_1, q1_borrow_1, q1_generic_1, q1_explain_1 처럼
  "문항_장면_번호". 에피소드 전체에서 컷 id는 겹치면 안 된다.
- 한 컷: 캐릭터 최대 {MAX_CHARACTERS_PER_CUT}명(같은 position 금지), 말풍선 최대 {MAX_BUBBLES_PER_CUT}개, 분수 막대 최대 {MAX_DIAGRAMS_PER_CUT}개.
- 말풍선 하나는 {MAX_BUBBLE_CHARS}자 이하 (빈칸 표시 제외).
- hero나 buddy가 말하면 그 캐릭터가 그 컷의 characters에 있어야 한다.
- 빈칸: 본편에서 파이(hero)의 대사 안에 {ids}를 문항 순서대로 한 번씩 넣는다. 한 컷에 빈칸은 하나.
  예) "좋아, 솥에 부은 물약은 모두 {{{{q1}}}}병!"
- 분기 장면에는 빈칸을 넣지 않는다.
- 문항마다 분기 장면:
  correct(정답, 1~2컷), misconceptions(위에 적힌 규칙마다 정확히 하나씩, 각 2컷 안팎),
  generic(규칙에 없는 오답, 2컷), explanation(재도전도 틀렸을 때의 해설, 2~3컷).
- misconceptions와 generic의 마지막 컷에는 루트(buddy)의 힌트 대사가 있어야 한다.
- explanation에는 분수 막대(diagrams)를 넣는다.
- 빈칸 다음 본편 컷은 정답을 맞힌 경우와 해설을 본 경우 모두에 자연스럽게 이어져야 한다.
- diagrams: {{"type": "fraction_bar", "den": 1~24, "shaded": den 이하, "label": 20자 이하 또는 null}}
- props: 컷에 보이는 사물·동물·효과를 이모지로 0~{MAX_PROPS_PER_CUT}개. 예) ["🧪", "✨"]
  항목 하나에 이모지 하나만 (글자, 숫자, 이모지 여러 개 금지). 파이와 루트는 props로 넣지 않는다.
- effect: 컷이 나타날 때 한 번 나오는 화면 연출. 없으면 null.
  shake(놀람·실수·충격), boom(폭발·펑), sparkle(마법·성공), flash(주문·깨달음), bounce(기쁨·신남).
  강조할 컷에만 쓴다 (예: 실패 장면의 첫 컷, 정답 컷). 모든 컷에 넣지 않는다.
- sfx: 컷에 크게 쓰는 효과음 글자 0~{MAX_SFX_PER_CUT}개, 하나에 {MAX_SFX_CHARS}자 이하. 예) ["펑", "와장창"]
  숫자나 문장은 쓰지 않는다.
- bubbles[].style: normal(기본), shout(외침, 뾰족한 말풍선), thought(속마음, 구름 말풍선).
  빈칸이 있는 말풍선은 thought를 쓰지 않는다. narrator는 normal만.
- 쓸 수 있는 ID
{_id_lists(genre)}"""


def _example() -> str:
    try:
        sample = Episode.model_validate_json(SAMPLE_EPISODE_PATH.read_text(encoding="utf-8"))
    except OSError:
        return ""
    return (
        "\n\n## 예시 (형식과 문체 참고용. 상황, 대사, 배경은 이 에피소드에 맞게 새로 쓴다)\n"
        + dumps(episode_to_draft(sample))
    )


def episode_prompt(spec: GenerationSpec, problems: list[Problem], outline: Outline) -> str:
    return f"""\
아래 개요를 바탕으로 에피소드 대본 전체를 JSON으로 써 줘.

## 에피소드 조건
{_conditions(spec)}

## 개요
{dumps(outline.model_dump(mode="json"))}

## 문항 (나오는 순서대로)
{_problem_lines(problems)}

{_format_rules(problems, spec.genre)}

## 출력 형식 (JSON)
{{
  "title": "...", "summary": "...",
  "cuts": [Cut, ...],
  "questions": [
    {{"id": "q1",
     "misconceptions": [{{"rule": "규칙 id", "cuts": [Cut, ...]}}],
     "correct": {{"cuts": [Cut, ...]}},
     "generic": {{"cuts": [Cut, ...]}},
     "explanation": {{"cuts": [Cut, ...]}}}}
  ]
}}
Cut = {{"id": "c01", "background": "...", "effect": null, "sfx": ["효과음", ...],
       "props": ["이모지", ...],
       "characters": [{{"id": "hero", "expression": "...", "pose": "...", "position": "..."}}],
       "bubbles": [{{"speaker": "...", "text": "...", "style": "normal"}}],
       "diagrams": [...]}}
문항 숫자(operands, answer)는 쓰지 않는다. 코드가 채운다.{_example()}"""


def retry_prompt(errors: list[str]) -> str:
    listed = "\n".join(f"- {error}" for error in errors)
    return (
        "출력에 문제가 있어. 아래 문제를 모두 고친 JSON 전체를 다시 출력해 줘. "
        "설명 없이 JSON만.\n" + listed
    )
