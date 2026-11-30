import copy
import operator

import pytest
from conftest import REPO_ROOT
from pydantic import ValidationError

from mathtoon_engine import export_schema
from mathtoon_engine.schema import (
    GENRE_BACKGROUNDS,
    GENRE_LABELS,
    MAX_BUBBLE_CHARS,
    MAX_MAIN_CUTS,
    MAX_PROPS_PER_CUT,
    MAX_SFX_CHARS,
    MAX_SFX_PER_CUT,
    MIN_MAIN_CUTS,
    BackgroundId,
    BubbleStyle,
    CheckIssue,
    CheckReport,
    Episode,
    GenreId,
    Speaker,
    is_single_emoji,
    strip_placeholders,
)

# --- sample episode -------------------------------------------------------


def test_sample_is_valid(sample):
    assert [q.id for q in sample.questions] == ["q1", "q2"]


def test_sample_meets_layout_limits(sample):
    assert MIN_MAIN_CUTS <= len(sample.cuts) <= MAX_MAIN_CUTS
    for cut in sample.all_cuts():
        for bubble in cut.bubbles:
            text = strip_placeholders(bubble.text)
            assert len(text) <= MAX_BUBBLE_CHARS, f"{cut.id}: {text!r} has {len(text)} chars"


def test_sample_hints_come_from_buddy(sample):
    for question in sample.questions:
        hint_scenes = [m.cuts for m in question.misconceptions] + [question.generic.cuts]
        for cuts in hint_scenes:
            assert any(b.speaker == Speaker.BUDDY for b in cuts[-1].bubbles), cuts[-1].id


def test_sample_math_is_right(sample):
    ops = {"add": operator.add, "sub": operator.sub}
    for question in sample.questions:
        left, right = (o.to_fraction() for o in question.operands)
        answer = question.answer.to_fraction()
        assert ops[question.operation](left, right) == answer, question.id

        values = [answer] + [m.value.to_fraction() for m in question.misconceptions]
        assert len(values) == len(set(values)), f"{question.id}: answer values collide"


# --- student view ---------------------------------------------------------


def test_student_view_hides_answers(sample):
    student = sample.to_student().model_dump(mode="json")
    assert "meta" not in student
    for question in student["questions"]:
        assert "answer" not in question
        for branch in question["misconceptions"]:
            assert set(branch) == {"rule", "cuts"}


def test_student_view_keeps_every_scene(sample):
    student = sample.to_student()
    assert student.cuts == sample.cuts  # emoji props included
    for full, stripped in zip(sample.questions, student.questions, strict=True):
        assert [m.rule for m in stripped.misconceptions] == [m.rule for m in full.misconceptions]
        assert stripped.explanation == full.explanation


# --- emoji props ----------------------------------------------------------


@pytest.mark.parametrize(
    "emoji",
    ["🧪", "✨", "❤️", "❤", "👍🏽", "👨‍👩‍👧", "🇰🇷", "1️⃣", "🏴󠁧󠁢󠁳󠁣󠁴󠁿", "🫩"],
)
def test_accepts_any_single_emoji(emoji):
    assert is_single_emoji(emoji)


@pytest.mark.parametrize("text", ["", "물약", "a", "1", "🧪🪢", " 🧪", "🧪‍", "🇰"])
def test_rejects_text_or_several_emoji(text):
    assert not is_single_emoji(text)


def test_props_are_optional(sample_data):
    for cut in sample_data["cuts"]:
        cut.pop("props", None)
    Episode.model_validate(sample_data)


# --- effects, sound effects, bubble styles --------------------------------


def test_effect_sfx_and_style_are_optional(sample_data):
    for cut in sample_data["cuts"]:
        cut.pop("effect", None)
        cut.pop("sfx", None)
        for bubble in cut["bubbles"]:
            bubble.pop("style", None)
    cut = Episode.model_validate(sample_data).cuts[0]
    assert cut.effect is None
    assert cut.sfx == []
    assert all(bubble.style == BubbleStyle.NORMAL for bubble in cut.bubbles)


def test_sample_shows_every_new_cut_field(sample):
    cuts = list(sample.all_cuts())
    assert any(cut.effect for cut in cuts)
    assert any(cut.sfx for cut in cuts)
    styles = {bubble.style for cut in cuts for bubble in cut.bubbles}
    assert {BubbleStyle.SHOUT, BubbleStyle.THOUGHT} <= styles


@pytest.mark.parametrize("effect", ["shake", "boom", "sparkle", "flash", "bounce", None])
def test_accepts_each_effect(sample_data, effect):
    sample_data["cuts"][0]["effect"] = effect
    assert Episode.model_validate(sample_data).cuts[0].effect == effect


def test_rejects_unknown_effect(sample_data):
    sample_data["cuts"][0]["effect"] = "explode"
    _expect_invalid(sample_data, "effect")


def test_accepts_sfx_at_the_limits(sample_data):
    sample_data["cuts"][0]["sfx"] = ["가" * MAX_SFX_CHARS] * MAX_SFX_PER_CUT
    Episode.model_validate(sample_data)


def test_rejects_too_many_sfx(sample_data):
    sample_data["cuts"][0]["sfx"] = ["펑"] * (MAX_SFX_PER_CUT + 1)
    _expect_invalid(sample_data, f"at most {MAX_SFX_PER_CUT} items")


@pytest.mark.parametrize("word", ["", "가" * (MAX_SFX_CHARS + 1)])
def test_rejects_sfx_of_wrong_length(sample_data, word):
    sample_data["cuts"][0]["sfx"] = [word]
    _expect_invalid(sample_data, "sfx")


def test_rejects_unknown_bubble_style(sample_data):
    _main_bubble(sample_data, "c01", 1)["style"] = "whisper"
    _expect_invalid(sample_data, "style")


def test_accepts_shouted_blank(sample_data):
    _main_bubble(sample_data, "c05")["style"] = "shout"
    Episode.model_validate(sample_data)


def test_rejects_thought_bubble_with_blank(sample_data):
    _main_bubble(sample_data, "c05")["style"] = "thought"
    _expect_invalid(sample_data, "a thought bubble cannot hold a blank")


@pytest.mark.parametrize("style", ["shout", "thought"])
def test_rejects_styled_narrator(sample_data, style):
    _main_bubble(sample_data, "c01", 0)["style"] = style
    _expect_invalid(sample_data, "narrator captions use the normal style")


# --- rejected episodes ----------------------------------------------------


def _main_bubble(data: dict, cut_id: str, index: int = 0) -> dict:
    cut = next(c for c in data["cuts"] if c["id"] == cut_id)
    return cut["bubbles"][index]


def _expect_invalid(data: dict, message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        Episode.model_validate(data)


def test_rejects_unknown_field(sample_data):
    sample_data["cuts"][0]["mood"] = "dark"
    _expect_invalid(sample_data, "Extra inputs are not permitted")


def test_rejects_unknown_asset_id(sample_data):
    sample_data["cuts"][0]["background"] = "bg_castle"
    _expect_invalid(sample_data, "background")


def test_rejects_blank_in_buddy_bubble(sample_data):
    _main_bubble(sample_data, "c04")["text"] = "답은 {{q1}}이야"
    _expect_invalid(sample_data, "only the hero's bubble may hold a blank")


def test_rejects_malformed_placeholder(sample_data):
    _main_bubble(sample_data, "c05")["text"] = "모두 {{q 1}}병!"
    _expect_invalid(sample_data, "malformed placeholder")


def test_rejects_missing_blank(sample_data):
    _main_bubble(sample_data, "c09")["text"] = "기둥에 묶고 남은 밧줄은 얼마지?"
    _expect_invalid(sample_data, "exactly one blank")


def test_rejects_blanks_out_of_order(sample_data):
    sample_data["questions"].reverse()
    _expect_invalid(sample_data, "in list order")


def test_rejects_blank_in_branch(sample_data):
    branch_cut = sample_data["questions"][0]["correct"]["cuts"][0]
    branch_cut["bubbles"] = [{"speaker": "hero", "text": "{{q1}}"}]
    branch_cut["characters"] = [
        {"id": "hero", "expression": "happy", "pose": "stand", "position": "left"}
    ]
    _expect_invalid(sample_data, "must not hold a blank")


def test_rejects_duplicate_cut_id(sample_data):
    sample_data["cuts"][1]["id"] = "c01"
    _expect_invalid(sample_data, "duplicate cut ids")


def test_rejects_speaker_not_in_cut(sample_data):
    _main_bubble(sample_data, "c01")["speaker"] = "buddy"
    _expect_invalid(sample_data, "is not among the characters")


def test_rejects_shared_position(sample_data):
    sample_data["cuts"][1]["characters"][1]["position"] = "left"
    _expect_invalid(sample_data, "share a position")


def test_rejects_overfull_bar(sample_data):
    cut = next(c for c in sample_data["cuts"] if c["id"] == "c04")
    cut["diagrams"][0]["shaded"] = 3
    _expect_invalid(sample_data, "shaded must not exceed den")


def test_rejects_text_prop(sample_data):
    sample_data["cuts"][0]["props"] = ["물약"]
    _expect_invalid(sample_data, "must be a single emoji")


def test_rejects_too_many_props(sample_data):
    sample_data["cuts"][0]["props"] = ["🧪"] * (MAX_PROPS_PER_CUT + 1)
    _expect_invalid(sample_data, f"at most {MAX_PROPS_PER_CUT} items")


def test_rejects_duplicate_rule(sample_data):
    question = sample_data["questions"][0]
    question["misconceptions"].append(copy.deepcopy(question["misconceptions"][0]))
    for cut in question["misconceptions"][-1]["cuts"]:
        cut["id"] += "_copy"
    _expect_invalid(sample_data, "listed twice")


def test_rejects_llm_episode_without_versions(sample_data):
    sample_data["meta"] = {"author": "llm"}
    _expect_invalid(sample_data, "must record model and prompt_version")


# --- other contracts ------------------------------------------------------


def test_genres_have_labels_and_backgrounds():
    assert {genre.value for genre in GenreId} == {
        "dungeon_adventure",
        "magic_shop",
        "school_mischief",
    }
    assert set(GENRE_LABELS) == set(GenreId)
    assert set(GENRE_BACKGROUNDS) == set(GenreId)
    assert all(len(backgrounds) == 3 for backgrounds in GENRE_BACKGROUNDS.values())


def test_each_background_belongs_to_one_genre():
    owned = [bg for backgrounds in GENRE_BACKGROUNDS.values() for bg in backgrounds]
    assert sorted(owned) == sorted(BackgroundId)


def test_check_report_passed_ignores_warnings():
    warning = CheckIssue(code="long_text", severity="warning", message="m")
    error = CheckIssue(code="answer_mismatch", severity="error", message="m")
    assert CheckReport(issues=[warning]).passed
    assert not CheckReport(issues=[warning, error]).passed
    assert CheckReport().model_dump()["passed"] is True


def test_generated_files_are_up_to_date():
    for relative, text in export_schema.render().items():
        path = REPO_ROOT / relative
        assert path.exists(), f"run export_schema to create {relative}"
        assert path.read_text(encoding="utf-8") == text, f"{relative} is stale; rerun export_schema"
