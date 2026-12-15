"""Episodes for the new units (equivalent fractions, multiplication, division)."""

import random

import pytest
from pydantic import ValidationError

from mathtoon_engine import prompts
from mathtoon_engine.checks import check_episode
from mathtoon_engine.fake_llm import FakeLLM
from mathtoon_engine.generate import generate_episode
from mathtoon_engine.rules import UNIT_KINDS, generate_problems, input_type_for
from mathtoon_engine.schema import (
    GenerationSpec,
    GenreId,
    InputType,
    Operation,
    ProblemKind,
    UnitId,
)

K = ProblemKind
NEW_UNITS = [UnitId.G5S1_FRAC_EQUIV, UnitId.G5S2_FRAC_MUL, UnitId.G6S1_FRAC_DIV]


def spec(unit, count=2, seed=1, genre=GenreId.DUNGEON_ADVENTURE, kinds=None) -> GenerationSpec:
    return GenerationSpec(
        episode_id="test-001",
        unit=unit,
        genre=genre,
        question_count=count,
        seed=seed,
        kinds=kinds,
    )


@pytest.mark.parametrize("unit", NEW_UNITS)
@pytest.mark.parametrize("genre", list(GenreId))
@pytest.mark.parametrize("count", [1, 2, 3])
def test_fake_generation_passes_checks_for_new_units(unit, genre, count):
    for seed in range(4):
        result = generate_episode(spec(unit, count, seed, genre), client=FakeLLM())
        assert result.episode is not None, result.report.issues
        assert result.report.issues == [], result.report.issues
        for question in result.episode.questions:
            assert question.input_type == input_type_for(question.operation)
            assert question.misconceptions == []


@pytest.mark.parametrize("unit", NEW_UNITS)
def test_fake_generation_covers_every_kind(unit):
    for kind in UNIT_KINDS[unit]:
        result = generate_episode(spec(unit, 1, 2, kinds=[kind]), client=FakeLLM())
        assert result.report.issues == [], (kind, result.report.issues)


def test_generation_follows_chosen_kinds():
    chosen = [K.MUL_PROPER_PROPER, K.MUL_MIXED_MIXED]
    episode = generate_episode(spec(UnitId.G5S2_FRAC_MUL, kinds=chosen), client=FakeLLM()).episode
    assert all(q.operands[1].num for q in episode.questions)  # both multiply by a fraction


def test_spec_kinds_must_match_the_question_count():
    with pytest.raises(ValidationError):
        spec(UnitId.G5S2_FRAC_MUL, count=2, kinds=[K.MUL_PROPER_NAT])


def test_student_view_carries_the_expression_and_task():
    chosen = [K.EQUIV_UP]
    episode = generate_episode(
        spec(UnitId.G5S1_FRAC_EQUIV, 1, kinds=chosen), client=FakeLLM()
    ).episode
    question = episode.to_student().questions[0]
    a, b = question.operands
    assert question.expression == f"{a.num}/{a.den} = □/{b.whole}"
    assert question.instruction == "□ 안에 알맞은 수를 써넣으세요."
    assert question.input_type == InputType.INTEGER


def test_wrong_input_type_is_an_error():
    episode = generate_episode(spec(UnitId.G5S2_FRAC_MUL, 1), client=FakeLLM()).episode
    data = episode.model_dump(mode="json")
    data["questions"][0]["operation"] = Operation.LCD.value
    data["questions"][0]["answer"] = {"whole": 6, "num": 0, "den": 1}
    report = check_episode(type(episode).model_validate(data))
    assert "input_type_mismatch" in [issue.code for issue in report.issues]


def test_no_misconception_warning_only_where_rules_exist():
    episode = generate_episode(spec(UnitId.G6S1_FRAC_DIV, 2), client=FakeLLM()).episode
    codes = [issue.code for issue in check_episode(episode).issues]
    assert "no_misconception" not in codes


def test_product_denominator_over_the_bar_limit_is_flagged():
    episode = generate_episode(spec(UnitId.G5S2_FRAC_MUL, 1), client=FakeLLM()).episode
    data = episode.model_dump(mode="json")
    question = data["questions"][0]
    question["operands"] = [{"whole": 0, "num": 5, "den": 8}, {"whole": 0, "num": 3, "den": 5}]
    question["answer"] = {"whole": 0, "num": 3, "den": 8}
    report = check_episode(type(episode).model_validate(data))
    assert "denominator_too_large" in [issue.code for issue in report.issues]


# --- prompts --------------------------------------------------------------------


def test_prompt_version():
    assert prompts.PROMPT_VERSION == "gen-v10"


@pytest.mark.parametrize(
    ("kind", "words"),
    [
        (K.EQUIV_UP, ["크기가 같은 분수", "= □/"]),
        (K.EQUIV_DOWN, ["약분", "= □/"]),
        (K.COMMON_DEN, ["가장 작은 공통분모"]),
        (K.COMPARE, ["더 큰 분수"]),
        (K.MUL_PROPER_NAT, ["분수의 곱셈", "×"]),
        (K.DIV_PROPER_NAT, ["분수의 나눗셈", "÷"]),
    ],
)
def test_problem_lines_explain_each_kind(kind, words):
    unit = next(u for u, kinds in UNIT_KINDS.items() if kind in kinds)
    problems = generate_problems(unit, 1, random.Random(1), kinds=[kind])
    text = prompts.episode_prompt(
        spec(unit, 1, kinds=[kind]),
        problems,
        prompts_outline(problems),
    )
    for word in words:
        assert word in text
    assert "misconceptions는 빈 배열" in text
    assert "빈칸 답" in text


def test_add_sub_problems_still_ask_for_misconception_scenes():
    problems = generate_problems(UnitId.G5S1_FRAC_ADD_SUB, 1, random.Random(1))
    text = prompts.outline_prompt(spec(UnitId.G5S1_FRAC_ADD_SUB, 1), problems)
    assert "오개념 장면이 필요한 규칙" in text and "빈 배열" not in text


def test_main_story_is_ten_to_twelve_cuts():
    problems = generate_problems(UnitId.G5S2_FRAC_MUL, 2, random.Random(1))
    text = prompts.episode_prompt(spec(UnitId.G5S2_FRAC_MUL), problems, prompts_outline(problems))
    assert "본편(cuts)은 10~12컷" in text


@pytest.mark.parametrize("unit", list(UnitId))
def test_outline_prompt_suggests_unit_topics(unit):
    problems = generate_problems(unit, 1, random.Random(1))
    text = prompts.outline_prompt(spec(unit, 1), problems)
    assert prompts.UNIT_TOPICS[unit] in text


def prompts_outline(problems):
    from mathtoon_engine.draft import Outline

    return Outline(
        title="t",
        summary="s",
        beats=["a", "b", "c"],
        questions=[
            {"id": f"q{i}", "situation": "x", "correct_result": "y", "mishap": "z"}
            for i in range(1, len(problems) + 1)
        ],
    )
