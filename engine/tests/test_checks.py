import copy

import pytest

from mathtoon_engine.checks import BANNED_EXPRESSIONS, banned_words, check_episode
from mathtoon_engine.schema import MAX_MAIN_CUTS, CheckSeverity, Episode


def run(data: dict) -> tuple[bool, dict[str, CheckSeverity]]:
    report = check_episode(Episode.model_validate(data))
    return report.passed, {issue.code: issue.severity for issue in report.issues}


def main_cut(data: dict, cut_id: str) -> dict:
    return next(cut for cut in data["cuts"] if cut["id"] == cut_id)


def test_sample_has_no_issues(sample):
    report = check_episode(sample)
    assert report.passed
    assert report.issues == []


# --- errors -------------------------------------------------------------------


def test_answer_mismatch(sample_data):
    sample_data["questions"][0]["answer"] = {"whole": 0, "num": 4, "den": 6}
    passed, codes = run(sample_data)
    assert not passed and codes["answer_mismatch"] == CheckSeverity.ERROR


def test_negative_result(sample_data):
    question = sample_data["questions"][1]
    question["operands"].reverse()
    passed, codes = run(sample_data)
    assert not passed and "negative_result" in codes


def test_rule_value_mismatch(sample_data):
    sample_data["questions"][0]["misconceptions"][0]["value"] = {"whole": 0, "num": 3, "den": 5}
    passed, codes = run(sample_data)
    assert not passed and "rule_value_mismatch" in codes


def test_rule_that_does_not_apply(sample_data):
    branch = copy.deepcopy(sample_data["questions"][0]["misconceptions"][0])
    branch["rule"] = "frac.borrow_as_ten"
    for cut in branch["cuts"]:
        cut["id"] += "_x"
    sample_data["questions"][0]["misconceptions"].append(branch)
    passed, codes = run(sample_data)
    assert not passed and "rule_value_mismatch" in codes


def test_value_collision(sample_data):
    sample_data["questions"][0]["misconceptions"][0]["value"] = {"whole": 0, "num": 10, "den": 12}
    passed, codes = run(sample_data)
    assert not passed and "value_collision" in codes


def test_bubble_too_long(sample_data):
    main_cut(sample_data, "c01")["bubbles"][1]["text"] = "가" * 41
    passed, codes = run(sample_data)
    assert not passed and "bubble_too_long" in codes


def test_bubble_length_ignores_placeholders(sample_data):
    main_cut(sample_data, "c05")["bubbles"][0]["text"] = "가" * 40 + "{{q1}}"
    passed, _ = run(sample_data)
    assert passed


@pytest.mark.parametrize("word", BANNED_EXPRESSIONS[:3])
def test_banned_expression(sample_data, word):
    main_cut(sample_data, "c02")["bubbles"][0]["text"] = f"너 {word}야?"
    passed, codes = run(sample_data)
    assert not passed and "banned_expression" in codes


def test_banned_expression_in_title(sample_data):
    sample_data["title"] = "바보 같은 미궁"
    passed, codes = run(sample_data)
    assert not passed and "banned_expression" in codes


@pytest.mark.parametrize("text", ["반죽을 잘 섞자!", "반죽이 풍선처럼 부풀었다."])
def test_dough_is_not_a_banned_word(sample_data, text):
    main_cut(sample_data, "c02")["bubbles"][0]["text"] = text
    passed, codes = run(sample_data)
    assert passed and "banned_expression" not in codes


def test_banned_word_next_to_dough_is_still_caught(sample_data):
    main_cut(sample_data, "c02")["bubbles"][0]["text"] = "반죽을 망치면 죽을 거야."
    passed, codes = run(sample_data)
    assert not passed and "banned_expression" in codes


def test_banned_words_lists_every_match():
    assert banned_words("바보 같은 반죽을 때려") == ["바보", "때려"]
    assert banned_words("반죽이 부풀었다") == []


def test_banned_expression_in_sfx(sample_data):
    cut = main_cut(sample_data, "c01")
    cut["sfx"] = ["바보"]
    cut["bubbles"] = []  # a silent cut, so only the banned-word check applies
    report = check_episode(Episode.model_validate(sample_data))
    assert not report.passed
    assert [(i.code, i.path) for i in report.issues] == [("banned_expression", "cuts[0].sfx[0]")]


def test_background_outside_genre(sample_data):
    sample_data["questions"][0]["correct"]["cuts"][0]["background"] = "bg_shop_kitchen"
    report = check_episode(Episode.model_validate(sample_data))
    assert not report.passed
    assert [(i.code, i.path) for i in report.issues] == [
        ("background_outside_genre", "questions[0].correct.cuts[0].background")
    ]


def _as_llm(data: dict) -> None:
    data["meta"] = {"author": "llm", "model": "m", "prompt_version": "v"}


def _copied_paths(data: dict) -> set[str]:
    report = check_episode(Episode.model_validate(data))
    assert report.passed
    return {issue.path for issue in report.issues if issue.code == "copied_example_line"}


def test_llm_episode_reusing_a_sample_line_is_a_warning(sample_data):
    _as_llm(sample_data)
    assert "cuts[0].bubbles[1]" in _copied_paths(sample_data)


def test_copied_example_line_ignores_spacing_and_punctuation(sample_data):
    _as_llm(sample_data)
    main_cut(sample_data, "c02")["bubbles"][0]["text"] = "또  시작이네..."  # example: 또 시작이네…
    assert "cuts[1].bubbles[0]" in _copied_paths(sample_data)


def test_short_common_lines_are_not_copies(sample_data):
    _as_llm(sample_data)
    main_cut(sample_data, "c02")["bubbles"][0]["text"] = "가 보자고!"
    assert "cuts[1].bubbles[0]" not in _copied_paths(sample_data)


def test_human_episodes_may_reuse_lines(sample_data):
    main_cut(sample_data, "c02")["bubbles"][0]["text"] = "또 시작이네…"
    assert _copied_paths(sample_data) == set()


def _pad_main_story(data: dict, total: int) -> None:
    extra = main_cut(data, "c12")
    for index in range(len(data["cuts"]) + 1, total + 1):
        data["cuts"].append({**copy.deepcopy(extra), "id": f"c{index:02d}"})


def test_main_story_may_reach_the_cut_limit(sample_data):
    _pad_main_story(sample_data, MAX_MAIN_CUTS)
    passed, codes = run(sample_data)
    assert passed and "main_cut_count" not in codes


def test_main_cut_count(sample_data):
    _pad_main_story(sample_data, MAX_MAIN_CUTS + 1)
    passed, codes = run(sample_data)
    assert not passed and "main_cut_count" in codes


def test_hint_missing(sample_data):
    last = sample_data["questions"][0]["generic"]["cuts"][-1]
    last["bubbles"] = [{"speaker": "narrator", "text": "조용해졌다."}]
    passed, codes = run(sample_data)
    assert not passed and "hint_missing" in codes


# --- sound effects and props --------------------------------------------------


def test_sfx_missing_from_the_cut_text(sample_data):
    main_cut(sample_data, "c01")["sfx"] = ["와장창"]
    passed, codes = run(sample_data)
    assert not passed and codes["sfx_not_in_text"] == CheckSeverity.ERROR


def test_sfx_named_in_the_narration(sample_data):
    cut = main_cut(sample_data, "c01")
    cut["sfx"] = ["와장창"]
    cut["bubbles"] = [{"speaker": "narrator", "text": "선반의 상자가 와장창 무너졌다."}]
    _, codes = run(sample_data)
    assert "sfx_not_in_text" not in codes


def test_sfx_on_a_silent_cut(sample_data):
    cut = main_cut(sample_data, "c01")
    cut["sfx"] = ["슬금슬금"]
    cut["bubbles"] = []
    _, codes = run(sample_data)
    assert "sfx_not_in_text" not in codes


def test_sfx_in_the_explanation(sample_data):
    cut = sample_data["questions"][0]["explanation"]["cuts"][0]
    cut["bubbles"][0]["text"] = "흠흠, 막대를 봐."
    cut["sfx"] = ["흠흠"]
    passed, codes = run(sample_data)
    assert not passed and codes["sfx_in_calm_scene"] == CheckSeverity.ERROR


def test_sfx_on_the_hint_cut(sample_data):
    cut = sample_data["questions"][0]["generic"]["cuts"][-1]
    cut["bubbles"] = [{"speaker": "buddy", "text": "흠흠, 조각 크기부터 맞춰 봐."}]
    cut["sfx"] = ["흠흠"]
    passed, codes = run(sample_data)
    assert not passed and codes["sfx_in_calm_scene"] == CheckSeverity.ERROR


def test_sfx_on_the_first_mishap_cut(sample_data):
    cuts = sample_data["questions"][0]["misconceptions"][0]["cuts"]
    assert len(cuts) > 1
    cuts[0]["bubbles"] = [{"speaker": "narrator", "text": "솥이 펑 하고 터졌다."}]
    cuts[0]["sfx"] = ["펑"]
    _, codes = run(sample_data)
    assert "sfx_in_calm_scene" not in codes and "sfx_not_in_text" not in codes


@pytest.mark.parametrize("emoji", ["✨", "💫", "💨", "💦", "💤", "🌀", "🎵", "🎶", "♨️", "💥"])
def test_effect_emoji_as_a_prop(sample_data, emoji):
    main_cut(sample_data, "c01")["props"] = [emoji]
    passed, codes = run(sample_data)
    assert not passed and codes["effect_emoji_prop"] == CheckSeverity.ERROR


# --- warnings -----------------------------------------------------------------


def test_missing_applicable_rule_is_a_warning(sample_data):
    sample_data["questions"][1]["misconceptions"].pop()
    passed, codes = run(sample_data)
    assert passed and codes == {"missing_applicable_rule": CheckSeverity.WARNING}


def test_no_misconception_is_a_warning(sample_data):
    sample_data["questions"][0]["misconceptions"] = []
    passed, codes = run(sample_data)
    assert passed and codes["no_misconception"] == CheckSeverity.WARNING


def test_explanation_without_diagram_is_a_warning(sample_data):
    for cut in sample_data["questions"][0]["explanation"]["cuts"]:
        cut["diagrams"] = []
    passed, codes = run(sample_data)
    assert passed and codes == {"explanation_without_diagram": CheckSeverity.WARNING}


def test_operands_not_mentioned_is_a_warning(sample_data):
    main_cut(sample_data, "c08")["bubbles"][0]["text"] = "마법 밧줄을 기둥에 묶어야 해."
    main_cut(sample_data, "c09")["bubbles"][0]["text"] = "남은 밧줄은 {{q2}}m야!"
    passed, codes = run(sample_data)
    assert passed and codes == {"operands_not_mentioned": CheckSeverity.WARNING}


def test_fraction_particle_must_follow_how_the_fraction_is_read(sample_data):
    # 1/2 is read 이분의 일 (ends in a consonant), 3/2 is read 이분의 삼 (consonant).
    main_cut(sample_data, "c06")["bubbles"][0]["text"] = "1 1/2를 가분수로 바꾸면 3/2야."
    passed, codes = run(sample_data)
    assert passed and codes == {"fraction_particle": CheckSeverity.WARNING}


def test_fraction_particle_message_names_the_fix(sample_data):
    main_cut(sample_data, "c06")["bubbles"][0]["text"] = "그래서 5/8이야."
    report = check_episode(Episode.model_validate(sample_data))
    (issue,) = report.issues
    assert "5/8이야" in issue.message and "5/8야" in issue.message
    assert issue.path == "cuts[5].bubbles[0]"


@pytest.mark.parametrize(
    "text",
    [
        "1/2을 6/12으로 바꿔.",  # 일 → 을, 육 (ㄱ) → 으로
        "2/3를 4/6로 바꿨어.",
        "3/4이야. 10/16은 5/8와 같아.",
        "3 1/6을 2 7/6로 바꿔.",  # 칠 ends in ㄹ: 로
        "8/12이야. 20/24은 커.",
        "1/2m를 묶고 2/3L와 3/4컵을 더해.",  # a unit decides the particle
        "1/3씩 나누고 2/5만큼 남아.",  # not particles
    ],
)
def test_fraction_particle_accepts_correct_text(sample_data, text):
    main_cut(sample_data, "c06")["bubbles"][0]["text"] = text
    passed, codes = run(sample_data)
    assert passed and codes == {}


def test_issue_paths_point_at_the_problem(sample_data):
    sample_data["questions"][1]["misconceptions"][0]["cuts"][1]["bubbles"][0]["text"] = "가" * 41
    report = check_episode(Episode.model_validate(sample_data))
    (issue,) = report.issues
    assert issue.path == "questions[1].misconceptions[0].cuts[1].bubbles[0]"


# The app gives a star piece when a unit's lessons are all done, so a comic must not hand one out.
@pytest.mark.parametrize(
    "text",
    [
        "짠! 별 조각 획득!",
        "짠! 보수로 별 조각 받았다!",
        "요정들이 별 조각을 건넸다.",
        "별 조각, 잡았다!",
        "드디어 별 조각을 얻었어!",
        "짠! 받았다, 별 조각!",
        "짠! 찾았다, 별 조각!",
        "찾았다! 미궁의 첫 번째 별 조각!",
    ],
)
def test_comic_giving_a_star_piece_is_a_warning(sample_data, text):
    main_cut(sample_data, "c06")["bubbles"][0]["text"] = text
    passed, codes = run(sample_data)
    assert passed and codes == {"star_piece_claim": CheckSeverity.WARNING}


def test_summary_giving_a_star_piece_is_a_warning(sample_data):
    sample_data["summary"] = "파이가 손님의 주문을 해결하고 별 조각을 받는다."
    passed, codes = run(sample_data)
    assert passed and codes == {"star_piece_claim": CheckSeverity.WARNING}


@pytest.mark.parametrize(
    "text",
    [
        "별 조각을 다 모아서 온전한 별을 되살릴 거야!",
        "주문을 끝까지 다 해내면 별 조각을 준대.",
        "별 조각은 이 문 너머에 있어!",
        "가방 속 별 지도가 반짝여!",
        "선물을 받았다!",
        "별 조각을 찾아 나서자!",
        "지도를 찾았어! 별 조각은 저쪽이야!",
    ],
)
def test_comic_heading_for_a_star_piece_is_fine(sample_data, text):
    main_cut(sample_data, "c06")["bubbles"][0]["text"] = text
    passed, codes = run(sample_data)
    assert passed and codes == {}
