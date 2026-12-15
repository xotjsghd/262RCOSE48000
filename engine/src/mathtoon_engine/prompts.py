"""Generation prompts. Bump PROMPT_VERSION whenever the wording changes.

Generation runs in two steps: an outline, then the full episode draft.
"""

from __future__ import annotations

from functools import cache
from pathlib import Path

from mathtoon_engine.draft import Outline, dumps, episode_to_draft
from mathtoon_engine.expressions import BLANK
from mathtoon_engine.fraction import format_value
from mathtoon_engine.rules import RULE_DESCRIPTIONS, Problem
from mathtoon_engine.schema import (
    EFFECT_EMOJI,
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
    UNIT_LABELS,
    BackgroundId,
    Cut,
    Episode,
    Expression,
    GenerationSpec,
    GenreId,
    Operation,
    Pose,
    Position,
    UnitId,
)

PROMPT_VERSION = "gen-v10"

SAMPLE_EPISODE_PATH = Path(__file__).resolve().parents[3] / "content" / "sample_episode.json"

# Main-story length asked of the model (the checks still accept MIN_MAIN_CUTS..MAX_MAIN_CUTS).
TARGET_MAIN_CUTS = (10, 12)

# Story material that fits each unit's meaning of the operation.
UNIT_TOPICS: dict[UnitId, str] = {
    UnitId.G5S1_FRAC_EQUIV: (
        "같은 양을 더 잘게 또는 더 크게 다시 나누기(케이크·피자 다시 자르기, 조각 수 맞추기), "
        "두 양을 같은 크기 조각으로 맞춰 비교하기"
    ),
    UnitId.G5S1_FRAC_ADD_SUB: "두 양을 합치거나 덜어 내기(물약 섞기, 밧줄 자르기, 남은 양 구하기)",
    UnitId.G5S2_FRAC_MUL: (
        "같은 양을 여러 번 모으기(몇 배), 어떤 양의 일부만큼(리본의 3/4만큼 자르기), 넓이 구하기"
    ),
    UnitId.G6S1_FRAC_DIV: (
        "똑같이 나누어 주기(주스를 몇 명이 나눠 마시기, 리본을 똑같이 자르기), 한 명이 받는 양"
    ),
}

GENRE_WORLDS: dict[GenreId, str] = {
    GenreId.DUNGEON_ADVENTURE: """\
## 세계관: 조각의 미궁 (던전 판타지 어드벤처)
- 옛 대마법사가 '온전한 별'을 조각내어 숨긴 지하 미궁.
- 미궁의 문, 함정, 물약, 보물은 모두 '조각(분수)'의 규칙으로 움직인다.
- 미궁의 마법 도구는 외친 숫자대로 움직인다. 맞는 수를 외치면 길이 열리고, 틀린 수를 외치면 엉뚱한 일이 벌어진다.
- 최종 목표는 별 조각을 모아 하나의 온전한 별(= 1)을 완성하는 것. 에피소드 1편 = 미궁의 방 하나를 통과하는 이야기.
- 별 조각은 단원의 마지막 시험(단원 도전)을 통과해야 얻는다. 에피소드는 별빛, 별 조각 지도, 잠긴 별 조각을 찾는 데까지만 간다.
- 분수 소재 예: 물약 섞기, 끊어진 다리·밧줄 길이, 횃불 연료 시간, 보물 나누기, 자물쇠 눈금, 모래시계.
- 배경: bg_dungeon_gate(미궁 입구), bg_dungeon_hall(복도·구덩이), bg_potion_room(물약 방).""",
    GenreId.MAGIC_SHOP: """\
## 세계관: 신비한 가게 (마법 가게 코미디)
- 조각의 미궁 한가운데 있는 작은 마법 가게. 파이는 이곳에서 아르바이트를 하며 별 조각을 모은다.
- 요정, 골렘, 말하는 고양이 같은 손님이 엉뚱한 주문을 들고 찾아온다.
- 가게의 마법 도구(계량컵, 오븐, 저울, 리본 기계)는 외친 숫자대로 움직인다. 맞는 수를 외치면 주문이 완성되고, 틀린 수를 외치면 엉뚱한 일이 벌어진다.
- 에피소드 1편 = 손님의 주문 하나를 해결하는 이야기. 주문을 마치면 손님이 고마워한다.
  별 조각 보수는 단원의 마지막 주문(단원 도전)을 마쳐야 받는다.
- 분수 소재 예: 레시피 계량, 케이크·파이 나누기, 리본 길이, 반죽 무게, 병 채우기.
- 배경: bg_shop_front(가게 입구·계산대), bg_shop_kitchen(주방), bg_shop_storage(창고).""",
    GenreId.SCHOOL_MISCHIEF: """\
## 세계관: 학교 대소동 (학교 코미디)
- 견습 모험가 파이가 사람들의 초등학교로 체험학습을 왔다. 정령인 루트는 들키면 안 되어서 가방이나 필통 뒤에 숨어 다닌다.
- 파이의 눈금 지팡이는 외친 숫자대로 움직인다. 맞는 수를 외치면 일이 척척 풀리고, 틀린 수를 외치면 학교가 엉망이 되는 소동이 벌어진다.
- 친구들과 선생님은 지팡이 마법을 신기한 마술쇼로 여긴다. 루트가 들킬 뻔하는 순간이 웃음 포인트.
- 에피소드 1편 = 학교 행사 하나(급식, 피자 파티, 운동회 등)를 무사히 마치는 이야기. 마치면 가방 속 별 지도가 반짝인다.
  별 조각은 단원의 마지막 도전(단원 도전)을 마쳐야 나타난다.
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
- 그 밖의 인물(손님, 친구, 선생님 등)은 캐릭터 그림이 없다. characters에 넣지 않고 나레이션이나 파이·루트의 대사로 등장시킨다.
  대신 그 인물이 나오거나 말하는 컷에는 그 인물을 나타내는 이모지를 props 맨 앞에 넣는다. 그래야 화면에 보인다.
  예) 요정 🧚, 골렘 🗿, 고양이 손님 🐈, 선생님 🧑‍🏫, 친구 🧒. 둘이 함께 있으면 두 번 넣는다 (쌍둥이 요정 ["🧚", "🧚"])."""

STORY_DESIGN = """\
## 이야기 구성 (가장 중요)
- 한 화는 목표 하나(주문 하나, 방 하나, 행사 하나)를 따라가는 한 줄기 이야기다. 목표는 첫 두세 컷 안에 한 문장으로 분명하게 보여 준다.
- 이 화를 처음 읽는 학생도 알 수 있게, 첫 컷에서 파이와 루트가 어디에 왜 있는지 세계관을 한 줄로 보여 준다.
- 문항들은 그 목표를 이루는 단계다. 다음 문항의 상황은 앞 문항의 결과에서 이어진다 (같은 인물, 같은 물건, 원인과 결과).
  앞 일과 상관없는 물건이나 다툼을 갑자기 꺼내지 않는다.
- 숫자가 필요한 이유가 이야기 안에 있어야 한다. 학생이 "왜 이걸 구해?"라고 묻지 않게, 그 수를 모르면 무엇을 못 하는지 먼저 보여 준다.
- 새 인물이나 물건은 처음 나올 때 무엇이고 왜 여기 있는지 한 줄로 알려 준다. 이름 붙은 도구는 이름과 하는 일을 함께 말한다.
- 모든 반응은 바로 앞에서 실제로 나온 말이나 일에 대한 것이다. 예) 도구 이름이 나오지 않았는데 "이름부터 멋있다"고 하지 않는다.
- 빈칸 앞 본편에서는 계산 방법(분모를 몇으로 맞춰라, 받아내림, 가분수로 바꿔라, 공배수를 찾아라)을 알려 주지 않는다.
  무엇을 구하는지, 틀리면 무슨 일이 생기는지만 말한다. 어떤 셈인지(모두 → 더하기, 남은 → 빼기, ~의 1/3 → 곱하기)는 말해도 된다.
  방법은 학생이 먼저 풀어 본 뒤, 오개념·generic 장면의 힌트와 해설에서 루트가 쉬운 말과 분수 막대로 알려 준다.
- 개그는 상황과 인물에서 나온다. 문제와 상관없는 말장난이나 갑작스러운 소동으로 흐름을 끊지 않는다.
- 별 조각은 학생이 단원의 레슨을 모두 마쳐야 앱에서 받는다. 만화 안에서 파이가 별 조각을 얻거나 받거나 손에 넣는 장면은 쓰지 않는다.

## 문제 제시
- 빈칸 직전 1~2컷에서 문제를 한 번에 분명하게 말한다: 무엇이 얼마나 있는지(수와 단위), 무엇을 구하는지.
- 문제를 말한 컷과 빈칸 컷 사이에는 다른 이야기나 개그를 끼우지 않는다.
- 빈칸 대사는 물음에 그대로 답하는 문장이고, 문항의 수를 다시 넣어 그 컷만 봐도 무엇을 답하는지 알 수 있게 한다.
  예) "케이크 1/2은 6조각 중 {{q1}}조각이야!", "2/3m씩 4개니까 리본은 모두 {{q1}}m!"
- 비유와 마법 장치는 수학 관계와 맞아야 한다. 조각을 다시 나누는 문제는 '한 조각을 몇 조각으로 자르는지' 또는
  '작은 조각 몇 개를 큰 조각 하나로 붙이는지'를 수로 말한다. 수학과 어긋나는 비유(접시가 6칸)는 쓰지 않는다.
- 물건이나 계산 방법을 "그건 바로… 두둥!"처럼 뜸 들여 공개하지 않는다.
- 문제 컷과 빈칸 컷에는 주어진 양의 분수 막대를 넣는다 (진분수일 때). 정답을 그대로 칠한 막대는 넣지 않는다.
  크기가 같은 분수·약분 문항은 주어진 분수 막대 아래에 바꿀 분모의 빈 막대(shaded 0)를 함께 넣어 길이를 견주게 한다.
- 분수 막대는 위아래로 쌓여 같은 길이로 그려진다. 같은 양임을 보여 줄 때는 두 막대를 한 컷에 함께 넣는다.
- 막대 label은 그 막대가 나타내는 분수(shaded/den)나 물건 이름과 맞게 쓴다. 다른 분수를 적지 않는다.

## 자연스러운 한국어
- 한국 초등학생이 읽는 학습만화처럼 자연스러운 구어체로 쓴다. 번역투, 억지 합성어, 뜻이 흐린 말은 쓰지 않는다.
  예) "싸움 손님이다!" → "손님들이 싸우면서 들어와!" / "4와 6으로 나뉘는 수" → "4로도 6으로도 나누어떨어지는 수"
- 수학 낱말은 교과서 말 그대로 쓴다 (분모, 분자, 약분, 통분, 공통분모, 공배수, 가분수, 대분수, 몫).
- 주어와 목적어를 빼먹어 무엇을 말하는지 헷갈리게 하지 않는다. 한 말풍선에는 한 가지 말만 짧게.
- 분수 바로 뒤 조사는 읽는 소리를 따른다. a/b는 'b분의 a'로 읽으므로 분자 a의 끝소리로 정한다.
  예) 1/2을(이분의 일을), 2/3를(삼분의 이를), 3/4이야(사분의 삼이야), 5/8야(팔분의 오야). 헷갈리면 단위를 붙이거나 조사 없이 쓴다."""

STORY_RULES = """\
## 연출 원칙
- 실패 장면은 코믹하고 안전하게: 펑 하고 연기, 슬라임에 퐁당, 문이 엉뚱한 방으로 열림.
- 부상, 공포, 죽음, 욕설, 학생을 놀리는 표현은 절대 쓰지 않는다.
- 오개념 장면은 그 오개념대로 계산한 값이 이야기 속에서 실제로 일으키는 결과를 보여 준다.
  외친 값이 정답보다 크면 '너무 많아서/길어서', 작으면 '모자라서/짧아서' 생기는 일로 연출한다.
- 같은 문항의 실패 장면(각 오개념 장면, generic)은 사건이 서로 겹치지 않게 다르게 만든다.
  예: 하나가 '슬라임에 퐁당'이면 다른 하나는 '다리가 휘어 미끄럼틀이 됨'처럼.
- 힌트는 정답을 직접 말하지 않고, 왜 틀렸는지 깨닫게 한다.
- 오개념 규칙이 없는 문항은 실패 장면이 generic 하나뿐이다. 그 장면도 외친 값이 크면 '너무 많아서',
  작으면 '모자라서' 생기는 일로 연출한다.
- 해설은 루트가 분수 막대로 계산 과정을 보여 주고, 마지막에 정답을 말한다.
- 초등 5학년이 읽기 쉬운 짧은 문장으로 쓴다."""

TONE_GUIDE = """\
## 개그 톤 (초등 학습만화 연출 기법)
- 리듬: 설명 한 컷 → 반응 한 컷. 설명만 두 컷 넘게 이어지지 않게, 사이사이 표정·효과음·한마디로 웃음을 넣는다.
  단, 문제를 말한 컷과 빈칸 컷 사이에는 끼우지 않는다.
- 효과음: 무언가 일어나는 컷(부딪힘, 터짐, 떨림, 깜짝 놀람)에만 sfx를 넣는다 (펑, 쿵, 다다다, 덜덜, 슬금슬금).
  sfx 낱말은 그 컷의 대사나 나레이션에 그대로 쓴다. 그래야 누가, 무엇이 낸 소리인지 보인다.
  캐릭터가 내는 소리는 그 캐릭터 대사 맨 앞에: "덜덜… 너무 깊어!" / 물건이 내는 소리는 그 물건과 함께 나레이션에: "솥이 펑 터졌다."
  힌트·해설 컷과 차분한 대화 컷에는 sfx를 넣지 않는다. 출처가 없는 소리(아무도 자지 않는데 드르렁)는 쓰지 않는다.
  대사 없이 효과음만 있는 컷은 긴장이나 반전을 만들 때 쓴다.
- 허세 → 몸개그 → 한마디: 파이가 자신만만하게 나섰다가 엉뚱하게 실패하고, 루트가 짧고 무심한 한마디로 받는다.
- 호들갑 → 태연: 루트가 별일 아닌 것에 크게 겁먹으면 파이가 태연하게 정정한다.
- 뜸 들이기: "그건 바로…"에서 컷을 끊고, 다음 컷에서 두둥(flash)으로 공개한다. 학생이 다음 컷을 넘기고 싶게 만든다.
  공개하는 것은 이야기 속 사건이나 정체(상자 안의 물건, 손님의 정체)다. 문제나 계산 방법은 뜸 들여 공개하지 않는다.
- 사물의 반응: 문이 삐지고, 상자가 슬금슬금 따라오고, 그릇이 트림한다. 나레이션과 효과음으로 보여 준다.
- 실패 장면: 다치지 않는 몸개그(거품 범벅, 머리 위 냄비, 엉덩방아, 둘둘 감김)와 웃긴 대사 한 줄.
  실패한 사람을 놀리지 않는다. 다시 풀기 전에 루트가 방법을 한 단계만 짚어 준다.
- 정답 장면: 환호(sparkle, bounce, 짠)와 캐릭터다운 한마디. 파이는 으쓱, 루트는 현실적인 한마디.
- 속마음(thought) 말풍선으로 작은 혼잣말 개그를 넣는다.
- 캐릭터 버릇을 반복 개그로 쓴다: 파이의 "가 보자고!", 루트의 잔소리와 겁.
- 말풍선 하나에는 한 가지 말만, 짧게.
- 기법은 에피소드마다 2~4개만 골라 이 에피소드의 상황에 맞게 쓴다. 아래 예시 장면을 순서대로 다 넣지 않는다.
- 다툼은 귀여운 티격태격까지만. 조롱, 남 탓, 무서운 장면, 다치는 장면은 쓰지 않는다."""

_GAG_SPOTS = {"hero": "left", "buddy": "right"}


def _gag_cut(
    cut_id: str,
    faces: dict[str, str],
    bubbles: list[tuple[str, str, str]],
    effect: str | None = None,
    sfx: tuple[str, ...] = (),
) -> Cut:
    """One cut of a gag example. faces: {"hero": expression}; bubbles: (speaker, style, text)."""
    return Cut.model_validate(
        {
            "id": cut_id,
            "background": BackgroundId.DUNGEON_HALL,  # not shown in the prompt
            "effect": effect,
            "sfx": list(sfx),
            "characters": [
                {"id": who, "expression": face, "pose": "stand", "position": _GAG_SPOTS[who]}
                for who, face in faces.items()
            ],
            "bubbles": [{"speaker": s, "style": st, "text": t} for s, st, t in bubbles],
        }
    )


# Our own example scenes with Pi and Root, one per technique in TONE_GUIDE.
# They carry no numbers so the model has nothing to copy into the math.
GAG_EXAMPLES: tuple[tuple[str, tuple[Cut, ...]], ...] = (
    (
        "허세 → 몸개그 → 한마디",
        (
            _gag_cut(
                "boast_1",
                {"hero": "happy", "buddy": "confused"},
                [
                    ("hero", "shout", "척! 이런 문쯤은 한 번에 열지!"),
                    ("buddy", "thought", "또 시작이네…"),
                ],
                effect="bounce",
                sfx=("척",),
            ),
            _gag_cut(
                "boast_2",
                {"hero": "surprised"},
                [
                    ("narrator", "normal", "파이가 문을 쿵 밀었지만 꿈쩍도 하지 않았다."),
                    ("hero", "normal", "…오늘은 문이 좀 수줍은가 봐."),
                ],
                effect="shake",
                sfx=("쿵",),
            ),
            _gag_cut(
                "boast_3",
                {"hero": "confused", "buddy": "neutral"},
                [("buddy", "normal", "이 문은 힘이 아니라 숫자로 여는 거야.")],
            ),
        ),
    ),
    (
        "호들갑 → 태연한 정정",
        (
            _gag_cut(
                "fuss_1",
                {"hero": "neutral", "buddy": "surprised"},
                [
                    ("buddy", "shout", "덜덜… 저기 괴물이 숨어 있어!"),
                    ("hero", "normal", "루트, 저건 내 배낭 그림자야."),
                ],
                effect="shake",
                sfx=("덜덜",),
            ),
            _gag_cut(
                "fuss_2",
                {"hero": "happy", "buddy": "confused"},
                [
                    ("buddy", "normal", "흠흠… 알아. 네가 겁먹나 시험해 본 거야."),
                    ("hero", "thought", "목소리가 아직 떨리는데…"),
                ],
                sfx=("흠흠",),
            ),
        ),
    ),
    (
        "뜸 들이기 → 두둥 공개",
        (
            _gag_cut(
                "reveal_1",
                {"hero": "surprised", "buddy": "happy"},
                [
                    ("buddy", "normal", "이 방에 사는 무시무시한 괴물의 정체는 바로…"),
                    ("hero", "thought", "두근두근…"),
                ],
                sfx=("두근두근",),
            ),
            _gag_cut(
                "reveal_2",
                {"hero": "confused", "buddy": "happy"},
                [
                    ("buddy", "shout", "두둥! 코 고는 아기 박쥐야!"),
                    ("hero", "thought", "괴물치고 너무 귀여운데…"),
                ],
                effect="flash",
                sfx=("두둥",),
            ),
        ),
    ),
    (
        "실패 장면: 다치지 않는 몸개그 → 방법 한 단계 짚기",
        (
            _gag_cut(
                "mishap_1",
                {"hero": "surprised"},
                [
                    ("narrator", "normal", "펑! 무지갯빛 거품이 퐁퐁 쏟아졌다."),
                    ("hero", "shout", "푸흡! 거품이 입에… 어, 딸기 맛이네?"),
                ],
                effect="boom",
                sfx=("펑", "퐁퐁"),
            ),
            _gag_cut(
                "mishap_2",
                {"hero": "confused", "buddy": "neutral"},
                [
                    ("buddy", "normal", "맛은 나중에! 조각 크기부터 같은지 봐."),
                    ("hero", "thought", "조각 크기… 그걸 깜빡했네."),
                ],
            ),
        ),
    ),
    (
        "대사 없는 효과음 컷 → 반전",
        (
            _gag_cut("silent_1", {"hero": "neutral"}, [], sfx=("슬금슬금",)),
            _gag_cut(
                "silent_2",
                {"hero": "surprised", "buddy": "surprised"},
                [
                    ("narrator", "normal", "보물 상자가 몰래 파이를 따라오고 있었다."),
                    ("hero", "shout", "움찔! 방금… 상자가 걸어온 거야?!"),
                ],
                effect="shake",
                sfx=("움찔",),
            ),
        ),
    ),
    (
        "정답 장면: 환호 → 캐릭터다운 한마디",
        (
            _gag_cut(
                "cheer_1",
                {"hero": "happy", "buddy": "happy"},
                [
                    ("hero", "shout", "짠! 봤지? 역시 나야, 나!"),
                    ("buddy", "thought", "아까 손 떨던 건 못 본 걸로 할게."),
                ],
                effect="sparkle",
                sfx=("짠",),
            ),
        ),
    ),
)

_SPEAKER_NAMES = {"hero": "파이", "buddy": "루트", "narrator": "나레이션"}
_CHARACTER_NAMES = {"hero": "파이", "buddy": "루트"}


def _gag_line(cut: Cut) -> str:
    staging = []
    if cut.effect:
        staging.append(f"effect {cut.effect.value}")
    if cut.sfx:
        staging.append("sfx " + "·".join(cut.sfx))
    faces = ", ".join(
        f"{_CHARACTER_NAMES[c.id.value]} {c.expression.value}" for c in cut.characters
    )
    talk = " / ".join(
        f'{_SPEAKER_NAMES[b.speaker.value]}({b.style.value}): "{b.text}"' for b in cut.bubbles
    )
    return f"- [{' | '.join(staging) or '연출 없음'}] [표정: {faces}] {talk or '(대사 없음)'}"


def _gag_examples() -> str:
    lines = [
        "## 개그 예시 장면 (우리 캐릭터로 만든 예시)",
        "- 기법만 참고한다. 예시와 샘플 에피소드의 대사는 한 줄도 그대로 쓰지 않는다 "
        "(같은 문장은 검사에서 걸린다).",
        "- 예시의 상황과 소품(밀어도 안 열리는 문, 괴물로 착각한 그림자, 몰래 따라오는 상자, "
        "거품 범벅)도 다시 쓰지 않는다.",
    ]
    for title, cuts in GAG_EXAMPLES:
        lines.append(f"### {title}")
        lines.extend(_gag_line(cut) for cut in cuts)
    return "\n".join(lines)


MATH_RULES = """\
## 숫자 규칙
- 숫자는 주어진 문항의 값만 쓴다. 새로운 수를 만들거나 계산 결과를 바꾸지 않는다.
- 문항의 두 수는 빈칸이 나오기 전 본편 대사에 그대로 적는다 (예: "3 1/6m", "1/2병").
- 표기: 대분수는 "3 1/6", 진분수는 "1/2". 기호는 "+", "−", "×", "÷".
- 빈칸에는 문항의 '빈칸 답'만 들어간다. 빈칸 앞뒤 대사가 그 답과 뜻이 맞게 쓴다."""


def system_prompt(genre: GenreId) -> str:
    return "\n\n".join(
        [
            "너는 초등 고학년용 인터랙티브 수학 학습만화 'MathToon'의 시나리오 작가야.\n"
            "출력은 요청한 형식의 JSON 객체 하나뿐이야. 설명, 마크다운, 코드 블록 없이 JSON만 출력해.",
            GENRE_WORLDS[genre],
            CHARACTERS,
            STORY_DESIGN,
            STORY_RULES,
            TONE_GUIDE,
            _gag_examples(),
            MATH_RULES,
        ]
    )


_OPERATION_NAMES = {
    Operation.ADD: "덧셈",
    Operation.SUB: "뺄셈",
    Operation.MUL: "분수의 곱셈",
    Operation.DIV: "분수의 나눗셈",
    Operation.LCD: "통분",
    Operation.MAX: "크기 비교",
}
_SIGNS = {Operation.ADD: "+", Operation.SUB: "−", Operation.MUL: "×", Operation.DIV: "÷"}


def _problem_line(index: int, problem: Problem) -> list[str]:
    a, b = (format_value(o) for o in problem.operands)
    answer = format_value(problem.answer)
    operation = problem.operation
    if operation in _SIGNS:
        line = f"q{index} ({_OPERATION_NAMES[operation]}): {a} {_SIGNS[operation]} {b} = {answer}"
        if operation in (Operation.ADD, Operation.SUB):
            line += f" (공통분모 {problem.common_den})"
        return [f"{line} → 빈칸 답: {answer}"]
    if operation == Operation.TO_DEN:
        target = problem.operands[1].whole
        if target > problem.operands[0].den:
            name, meaning = "크기가 같은 분수", "분모와 분자에 같은 수를 곱한 분자"
        else:
            name, meaning = "약분", "분모와 분자를 같은 수로 나눈 분자"
        return [
            f"q{index} ({name}): {a} = {BLANK}/{b} → 빈칸 답: {answer} ({meaning})",
            f'  빈칸 대사 예) "그럼 {b}조각 중 {{{{q{index}}}}}조각이야!"',
        ]
    if operation == Operation.LCD:
        return [
            f"q{index} (통분): {a}, {b}의 가장 작은 공통분모 → 빈칸 답: {answer}",
            f'  빈칸 대사 예) "가장 작은 공통분모는 {{{{q{index}}}}}!"',
        ]
    return [
        f"q{index} (크기 비교): {a}, {b} 중 더 큰 분수 → 빈칸 답: {answer}",
        f'  빈칸 대사 예) "더 큰 쪽은 {{{{q{index}}}}}!"',
    ]


def _problem_lines(problems: list[Problem]) -> str:
    lines = []
    for index, problem in enumerate(problems, start=1):
        lines.extend(_problem_line(index, problem))
        if not problem.rule_answers:
            lines.append(
                "  오개념 장면 없음: misconceptions는 빈 배열 []. 틀린 답은 generic 장면으로 보여 준다."
            )
            continue
        answer = problem.answer.to_fraction()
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
        f"- 이야기 소재 예: {UNIT_TOPICS[spec.unit]}",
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
  "beats": ["본편 흐름을 순서대로 한 줄씩 (3~{MAX_MAIN_CUTS}개). 첫 줄은 이 화의 목표"],
  "questions": [
    {{
      "id": "q1",
      "situation": "이 문항의 숫자가 이야기 속 어떤 물건·장치로 등장하는지, 왜 그 수를 구해야 하는지, 앞 문항의 결과에서 어떻게 이어지는지 (200자 이하)",
      "correct_result": "파이가 정답을 외쳤을 때 일어나는 일 (200자 이하)",
      "mishap": "틀린 값을 외쳤을 때 일어나는 엉뚱하고 안전한 일 (값이 크거나 작은 경우 모두, 200자 이하)"
    }}
  ]
}}
questions의 id는 {ids} 순서 그대로 쓴다.
beats는 앞 장면의 결과로 다음 장면이 일어나게 짠다 (이야기 구성 규칙).
beats에는 장면마다 웃음 포인트(위 개그 기법 중 하나)를 함께 적는다. 예) "파이가 허세 부리며 문을 밀지만 꿈쩍도 안 함"
샘플과 같은 상황(물약 섞기, 밧줄)은 운영자 요청이 없으면 피한다."""


def _id_lists(genre: GenreId) -> str:
    def values(members) -> str:
        return ", ".join(member.value for member in members)

    return f"""\
- background (이 장르 배경만): {values(GENRE_BACKGROUNDS[genre])}
- characters[].id: hero, buddy / expression: {values(Expression)} / pose: {values(Pose)}
- characters[].position: {values(Position)}
- bubbles[].speaker: hero, buddy, narrator"""


_EFFECT_EMOJI_TEXT = "".join(sorted(EFFECT_EMOJI))


def _format_rules(problems: list[Problem], genre: GenreId) -> str:
    ids = ", ".join(f"{{{{q{i}}}}}" for i in range(1, len(problems) + 1))
    return f"""\
## 형식 규칙
- 본편(cuts)은 {TARGET_MAIN_CUTS[0]}~{TARGET_MAIN_CUTS[1]}컷. 짧고 빠르게 읽히게 쓴다. 본편 컷 id는 c01, c02, ... 순서.
- 분기 컷 id: q1_correct_1, q1_combine_1, q1_notscaled_1, q1_borrow_1, q1_generic_1, q1_explain_1 처럼
  "문항_장면_번호". 에피소드 전체에서 컷 id는 겹치면 안 된다.
- 한 컷: 캐릭터 최대 {MAX_CHARACTERS_PER_CUT}명(같은 position 금지), 말풍선 최대 {MAX_BUBBLES_PER_CUT}개, 분수 막대 최대 {MAX_DIAGRAMS_PER_CUT}개.
- 말풍선 하나는 {MAX_BUBBLE_CHARS}자 이하 (빈칸 표시 제외).
- hero나 buddy가 말하면 그 캐릭터가 그 컷의 characters에 있어야 한다.
- 빈칸: 본편에서 파이(hero)의 대사 안에 {ids}를 문항 순서대로 한 번씩 넣는다. 한 컷에 빈칸은 하나.
  예) "좋아, 솥에 부은 물약은 모두 {{{{q1}}}}병!"
- 분기 장면에는 빈칸을 넣지 않는다.
- 문항마다 분기 장면:
  correct(정답, 1~2컷), misconceptions(문항에 적힌 규칙마다 정확히 하나씩, 각 2컷 안팎),
  generic(규칙에 없는 오답, 2컷), explanation(재도전도 틀렸을 때의 해설, 2~3컷).
- misconceptions와 generic의 마지막 컷에는 루트(buddy)의 힌트 대사가 있어야 한다.
- explanation에는 분수 막대(diagrams)를 넣는다.
- 빈칸 다음 본편 컷은 정답을 맞힌 경우와 해설을 본 경우 모두에 자연스럽게 이어져야 한다.
- diagrams: {{"type": "fraction_bar", "den": 1~24, "shaded": den 이하, "label": 20자 이하 또는 null}}
- props: 그 컷에 실제로 있는 인물(파이·루트 제외)·물건·동물을 이모지로 0~{MAX_PROPS_PER_CUT}개. 예) ["🧚", "🧪", "🚪"]
  파이·루트 말고 다른 인물이 나오거나 말하는 컷에는 그 인물 이모지를 맨 앞에 넣는다.
  비유("눈사람이 됐어")나 말로만 나온 것은 넣지 않는다.
  {_EFFECT_EMOJI_TEXT} 같은 효과 이모지는 props가 아니다. 반짝임·연기·폭발은 effect로 보여 준다.
  항목 하나에 이모지 하나만 (글자, 숫자, 이모지 여러 개 금지). 파이와 루트는 props로 넣지 않는다.
- effect: 컷이 나타날 때 한 번 나오는 화면 연출. 없으면 null.
  shake(놀람·실수·충격), boom(폭발·펑), sparkle(마법·성공), flash(주문·깨달음), bounce(기쁨·신남).
  강조할 컷에만 쓴다 (예: 실패 장면의 첫 컷, 정답 컷). 모든 컷에 넣지 않는다.
- sfx: 컷에 크게 쓰는 효과음 글자 0~{MAX_SFX_PER_CUT}개, 하나에 {MAX_SFX_CHARS}자 이하. 예) ["펑", "와장창"]
  sfx 낱말은 그 컷의 나레이션이나 대사에 그대로 들어 있어야 한다 (대사 없는 컷은 예외).
  예) 나레이션 "선반이 와장창 무너졌다." + sfx ["와장창"]
  misconceptions·generic의 마지막 컷(힌트)과 explanation 컷에는 sfx를 넣지 않는다. 숫자나 문장은 쓰지 않는다.
- bubbles[].style: normal(기본), shout(외침, 뾰족한 말풍선), thought(속마음, 구름 말풍선).
  빈칸이 있는 말풍선은 thought를 쓰지 않는다. narrator는 normal만.
- 쓸 수 있는 ID
{_id_lists(genre)}"""


@cache
def _sample() -> Episode | None:
    try:
        return Episode.model_validate_json(SAMPLE_EPISODE_PATH.read_text(encoding="utf-8"))
    except OSError:
        return None


@cache
def example_lines() -> tuple[str, ...]:
    """Every bubble line the prompts show (gag examples and the sample episode)."""
    cuts = [cut for _, scene in GAG_EXAMPLES for cut in scene]
    sample = _sample()
    if sample is not None:
        cuts += list(sample.all_cuts())
    return tuple(bubble.text for cut in cuts for bubble in cut.bubbles)


def _example() -> str:
    sample = _sample()
    if sample is None:
        return ""
    return (
        "\n\n## 예시 (형식과 문체 참고용. 상황, 대사, 배경은 이 에피소드에 맞게 새로 쓰고, "
        "대사는 한 줄도 그대로 쓰지 않는다)\n" + dumps(episode_to_draft(sample))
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
문항 숫자(operands, answer)는 쓰지 않는다. 코드가 채운다.

## 다 쓴 뒤 점검
- 처음 읽는 초등 5학년이 컷만 넘겨 봐도 목표, 문제, 빈칸의 물음을 바로 알 수 있는가?
- 두 번째 문항의 상황이 첫 번째 문항의 결과에서 이어지는가? 갑자기 나온 물건이나 다툼은 없는가?
- 모든 반응이 바로 앞 말과 맞는가? 번역투나 어색한 낱말은 없는가?
- 손님·친구·선생님이 나오는 컷에 그 인물 이모지를 넣었는가?
- 빈칸 앞에서 계산 방법을 미리 알려 주지 않았는가? 분수 뒤 조사가 읽는 소리와 맞는가?
- 파이가 별 조각을 얻거나 받는 장면은 없는가? (별 조각은 단원을 다 마쳐야 받는다){_example()}"""


def retry_prompt(errors: list[str]) -> str:
    listed = "\n".join(f"- {error}" for error in errors)
    return (
        "출력에 문제가 있어. 아래 문제를 모두 고친 JSON 전체를 다시 출력해 줘. "
        "설명 없이 JSON만.\n" + listed
    )
