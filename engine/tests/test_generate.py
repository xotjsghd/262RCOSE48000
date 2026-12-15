import json
import random

import pytest

from mathtoon_engine import llm, prompts
from mathtoon_engine.checks import banned_words, check_episode
from mathtoon_engine.draft import (
    EpisodeDraft,
    Outline,
    assemble_episode,
    episode_to_draft,
    extract_json,
)
from mathtoon_engine.fake_llm import FakeLLM
from mathtoon_engine.generate import MAX_RETRIES, generate_episode
from mathtoon_engine.llm import (
    KLLMClient,
    LLMConfigError,
    LLMRequest,
    LLMResponse,
    LLMSettings,
    UsageMeter,
    create_client,
)
from mathtoon_engine.rules import UNIT_PLANS, generate_problems, make_problem
from mathtoon_engine.schema import (
    EFFECT_EMOJI,
    GENRE_BACKGROUNDS,
    MAX_BUBBLE_CHARS,
    MAX_MAIN_CUTS,
    BackgroundId,
    BubbleStyle,
    Effect,
    GenerationSpec,
    GenreId,
    UnitId,
)


def spec(
    count: int = 2,
    seed: int | None = 1,
    notes: str | None = None,
    genre: GenreId = GenreId.DUNGEON_ADVENTURE,
) -> GenerationSpec:
    return GenerationSpec(
        episode_id="test-001",
        unit=UnitId.G5S1_FRAC_ADD_SUB,
        genre=genre,
        question_count=count,
        notes=notes,
        seed=seed,
    )


class ScriptedLLM:
    """Plays back replies in order; a callable reply gets the request."""

    model = "scripted"

    def __init__(self, replies: list) -> None:
        self.replies = list(replies)
        self.requests: list[LLMRequest] = []

    def complete(self, request: LLMRequest) -> LLMResponse:
        self.requests.append(request)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        text = reply(request) if callable(reply) else reply
        return LLMResponse(text=text, input_tokens=100, output_tokens=50)


def fake(request: LLMRequest) -> str:
    return FakeLLM().complete(request).text


def edited_draft(edit):
    """A fake draft changed by `edit(data)`."""

    def reply(request: LLMRequest) -> str:
        data = json.loads(fake(request))
        edit(data)
        return json.dumps(data, ensure_ascii=False)

    return reply


def too_long_bubble(data: dict) -> None:
    data["cuts"][0]["bubbles"][0]["text"] = "가" * 41


# --- fake provider end to end ---------------------------------------------------


@pytest.mark.parametrize("genre", list(GenreId))
@pytest.mark.parametrize("count", [1, 2, 3])
@pytest.mark.parametrize("seed", range(10))
def test_fake_generation_passes_checks(genre, count, seed):
    result = generate_episode(spec(count, seed, genre=genre), client=FakeLLM())
    assert result.episode is not None
    assert result.report.passed, result.report.issues
    assert result.report.issues == []
    assert len(result.episode.questions) == count
    assert result.usage.calls == 2


@pytest.mark.parametrize("genre", list(GenreId))
def test_fake_generation_stays_in_its_genre(genre):
    episode = generate_episode(spec(3, genre=genre), client=FakeLLM()).episode
    assert episode.genre == genre
    used = {cut.background for cut in episode.all_cuts()}
    assert used == set(GENRE_BACKGROUNDS[genre])


@pytest.mark.parametrize("genre", list(GenreId))
def test_fake_generation_uses_effects_sfx_and_styles(genre):
    cuts = list(generate_episode(spec(genre=genre), client=FakeLLM()).episode.all_cuts())
    assert {cut.effect for cut in cuts} >= {Effect.BOOM, Effect.SPARKLE, Effect.SHAKE}
    assert any(cut.sfx for cut in cuts)
    styles = {bubble.style for cut in cuts for bubble in cut.bubbles}
    assert {BubbleStyle.SHOUT, BubbleStyle.THOUGHT} <= styles


def test_generated_episode_uses_code_numbers():
    result = generate_episode(spec(3, seed=7), client=FakeLLM())
    problems = generate_problems(UnitId.G5S1_FRAC_ADD_SUB, 3, random.Random(7))
    for question, problem in zip(result.episode.questions, problems, strict=True):
        assert tuple(question.operands) == problem.operands
        assert question.answer == problem.answer
        assert {m.rule: m.value for m in question.misconceptions} == problem.rule_answers


def test_generated_episode_records_meta():
    episode = generate_episode(spec(), client=FakeLLM()).episode
    assert episode.id == "test-001"
    assert episode.meta.author == "llm"
    assert episode.meta.model == "fake"
    assert episode.meta.prompt_version == prompts.PROMPT_VERSION


def test_same_seed_same_episode():
    first = generate_episode(spec(seed=3), client=FakeLLM()).episode
    second = generate_episode(spec(seed=3), client=FakeLLM()).episode
    assert first == second


def test_generation_from_env_settings():
    settings = LLMSettings.from_env({"LLM_PROVIDER": "fake"})
    result = generate_episode(spec(), settings=settings)
    assert result.report.passed
    assert result.usage.model == "fake"
    assert result.usage.cost_usd == 0.0
    assert result.usage.input_tokens > 0


# --- retries and failures -------------------------------------------------------


def test_reply_in_code_fence_is_accepted():
    client = ScriptedLLM([lambda r: f"```json\n{fake(r)}\n```", lambda r: f"여기:\n{fake(r)}"])
    result = generate_episode(spec(), client=client)
    assert result.report.passed and result.usage.calls == 2


def test_invalid_json_is_retried_with_feedback():
    client = ScriptedLLM(["죄송하지만 못 하겠어요.", fake, "{not json", fake])
    result = generate_episode(spec(), client=client)
    assert result.report.passed
    assert result.usage.calls == 4
    retry = client.requests[1].messages
    assert [m.role for m in retry] == ["user", "assistant", "user"]
    assert retry[1].content == "죄송하지만 못 하겠어요."
    assert "JSON" in retry[2].content


def test_outline_with_wrong_questions_is_retried():
    def one_question(request):
        data = json.loads(fake(request))
        data["questions"] = data["questions"][:1]
        return json.dumps(data, ensure_ascii=False)

    client = ScriptedLLM([one_question, fake, fake])
    result = generate_episode(spec(2), client=client)
    assert result.report.passed and result.usage.calls == 3
    assert "['q1', 'q2']" in client.requests[1].messages[-1].content


def test_check_errors_are_sent_back():
    client = ScriptedLLM([fake, edited_draft(too_long_bubble), fake])
    result = generate_episode(spec(), client=client)
    assert result.report.passed and result.usage.calls == 3
    feedback = client.requests[2].messages[-1].content
    assert "[bubble_too_long] cuts[0].bubbles[0]" in feedback


def test_wrong_misconception_set_is_retried():
    def drop_scene(data):
        data["questions"][0]["misconceptions"].pop()

    client = ScriptedLLM([fake, edited_draft(drop_scene), fake])
    result = generate_episode(spec(), client=client)
    assert result.report.passed
    assert "exactly one misconception scene" in client.requests[2].messages[-1].content


def test_draft_numbers_cannot_override_code():
    def add_numbers(data):
        data["questions"][0]["answer"] = {"whole": 9, "num": 0, "den": 1}

    client = ScriptedLLM([fake, edited_draft(add_numbers), fake])
    result = generate_episode(spec(), client=client)
    assert result.report.passed and result.usage.calls == 3  # extra fields are rejected


def test_exhausted_retries_return_the_last_episode_with_its_report():
    client = ScriptedLLM([fake] + [edited_draft(too_long_bubble)] * (1 + MAX_RETRIES))
    result = generate_episode(spec(), client=client)
    assert result.episode is not None
    assert not result.report.passed
    assert [i.code for i in result.report.issues] == ["bubble_too_long"]
    assert result.usage.calls == 2 + MAX_RETRIES


def test_outline_never_valid_fails_cleanly():
    client = ScriptedLLM(["no"] * (1 + MAX_RETRIES))
    result = generate_episode(spec(), client=client)
    assert result.episode is None
    (issue,) = result.report.issues
    assert issue.code == "generation_failed" and "outline" in issue.message
    assert result.usage.calls == 1 + MAX_RETRIES


def test_provider_error_fails_cleanly():
    client = ScriptedLLM([fake, TimeoutError("gateway timed out")])
    result = generate_episode(spec(), client=client)
    assert result.episode is None
    (issue,) = result.report.issues
    assert issue.code == "generation_failed"
    assert "TimeoutError: gateway timed out" in issue.message
    assert result.usage.calls == 1


def test_missing_settings_fail_cleanly(monkeypatch):
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    result = generate_episode(spec())
    assert result.episode is None
    (issue,) = result.report.issues
    assert issue.code == "generation_failed" and "LLM settings" in issue.message


def test_unreachable_gateway_fails_cleanly(monkeypatch):
    monkeypatch.setattr(llm, "RETRY_DELAYS", (0.0, 0.0))
    settings = LLMSettings(provider="kllm", model="m", base_url="http://127.0.0.1:1", api_key="k")
    result = generate_episode(spec(), settings=settings)
    assert result.episode is None
    assert "LLMError: cannot reach the gateway" in result.report.issues[0].message
    assert result.usage.model == "m" and result.usage.calls == 0


def test_unplanned_question_count_fails_cleanly(monkeypatch):
    monkeypatch.delitem(UNIT_PLANS[UnitId.G5S1_FRAC_ADD_SUB], 3)
    result = generate_episode(spec(3), client=FakeLLM())
    assert result.episode is None
    assert "problem generation" in result.report.issues[0].message


# --- settings and usage -----------------------------------------------------------


def test_settings_for_kllm():
    settings = LLMSettings.from_env(
        {
            "LLM_PROVIDER": "kllm",
            "LLM_BASE_URL": "https://kllm.example/v1",
            "LLM_API_KEY": "secret",
            "LLM_MODEL": "some-model",
            "LLM_PRICE_INPUT_PER_MTOK": "1.5",
            "LLM_PRICE_OUTPUT_PER_MTOK": "",
        }
    )
    assert settings.model == "some-model"
    assert settings.price_input_per_mtok == 1.5
    assert settings.price_output_per_mtok is None
    assert isinstance(create_client(settings), KLLMClient)


@pytest.mark.parametrize(
    ("env", "message"),
    [
        ({}, "LLM_PROVIDER must be"),
        ({"LLM_PROVIDER": "openai"}, "LLM_PROVIDER must be"),
        ({"LLM_PROVIDER": "kllm", "LLM_MODEL": "m"}, "LLM_BASE_URL, LLM_API_KEY"),
        (
            {
                "LLM_PROVIDER": "kllm",
                "LLM_BASE_URL": "u",
                "LLM_API_KEY": "k",
                "LLM_MODEL": "m",
                "LLM_PRICE_INPUT_PER_MTOK": "cheap",
            },
            "must be a number",
        ),
    ],
)
def test_settings_errors(env, message):
    with pytest.raises(LLMConfigError, match=message):
        LLMSettings.from_env(env)


def test_usage_cost():
    settings = LLMSettings(
        provider="kllm", model="m", price_input_per_mtok=2.0, price_output_per_mtok=10.0
    )
    meter = UsageMeter("m", settings)
    meter.add(LLMResponse(text="", input_tokens=300_000, output_tokens=20_000))
    meter.add(LLMResponse(text="", input_tokens=200_000, output_tokens=30_000))
    usage = meter.to_usage()
    assert (usage.calls, usage.input_tokens, usage.output_tokens) == (2, 500_000, 50_000)
    assert usage.cost_usd == pytest.approx(1.5)


def test_usage_cost_unknown_without_prices():
    meter = UsageMeter("m", LLMSettings(provider="kllm", model="m", price_input_per_mtok=1.0))
    meter.add(LLMResponse(text="", input_tokens=10, output_tokens=10))
    assert meter.to_usage().cost_usd is None


# --- prompts ----------------------------------------------------------------------


def test_prompts_carry_the_problem_numbers():
    problems = generate_problems(UnitId.G5S1_FRAC_ADD_SUB, 2, random.Random(5))
    text = prompts.outline_prompt(spec(notes="보물 나누기"), problems)
    assert "보물 나누기" in text
    for problem in problems:
        for rule in problem.rule_answers:
            assert rule.value in text


def test_episode_prompt_example_is_the_sample(sample):
    problems = generate_problems(UnitId.G5S1_FRAC_ADD_SUB, 2, random.Random(5))
    outline_request = LLMRequest(
        task="outline", system="", messages=(), json_schema={}, context={"problems": problems}
    )
    outline = Outline.model_validate_json(fake(outline_request))
    text = prompts.episode_prompt(spec(), problems, outline)
    assert sample.title in text
    assert "{{q1}}" in text


@pytest.mark.parametrize("genre", list(GenreId))
def test_prompts_offer_only_the_genre_backgrounds(genre):
    problems = generate_problems(UnitId.G5S1_FRAC_ADD_SUB, 2, random.Random(5))
    outline_request = LLMRequest(
        task="outline", system="", messages=(), json_schema={}, context={"problems": problems}
    )
    outline = Outline.model_validate_json(fake(outline_request))
    system = prompts.system_prompt(genre)
    episode_text = prompts.episode_prompt(spec(genre=genre), problems, outline)
    format_rules = episode_text.split("## 형식 규칙")[1].split("## 출력 형식")[0]
    for background in BackgroundId:
        mine = background in GENRE_BACKGROUNDS[genre]
        assert (background.value in system) == mine, background
        assert (background.value in format_rules) == mine, background


def test_episode_prompt_explains_the_new_cut_fields():
    problems = generate_problems(UnitId.G5S1_FRAC_ADD_SUB, 2, random.Random(5))
    outline_request = LLMRequest(
        task="outline", system="", messages=(), json_schema={}, context={"problems": problems}
    )
    outline = Outline.model_validate_json(fake(outline_request))
    text = prompts.episode_prompt(spec(), problems, outline)
    for value in [*Effect, *BubbleStyle, "sfx"]:
        assert value in text, value
    low, high = prompts.TARGET_MAIN_CUTS
    assert f"{low}~{high}컷" in text


def test_outline_may_have_a_beat_per_main_cut():
    beats = [f"장면 {i}" for i in range(1, MAX_MAIN_CUTS + 1)]
    question = {"id": "q1", "situation": "s", "correct_result": "c", "mishap": "m"}
    Outline.model_validate({"title": "t", "summary": "s", "beats": beats, "questions": [question]})


def test_outline_asks_for_a_laugh_in_the_beats():
    problems = generate_problems(UnitId.G5S1_FRAC_ADD_SUB, 2, random.Random(5))
    assert "웃음 포인트" in prompts.outline_prompt(spec(), problems)


# --- gag tone ---------------------------------------------------------------------


def _gag_cuts():
    return [cut for _, cuts in prompts.GAG_EXAMPLES for cut in cuts]


@pytest.mark.parametrize("genre", list(GenreId))
def test_system_prompt_teaches_the_gag_tone(genre):
    system = prompts.system_prompt(genre)
    assert prompts.TONE_GUIDE in system
    for title, cuts in prompts.GAG_EXAMPLES:
        assert title in system
        for cut in cuts:
            for text in [bubble.text for bubble in cut.bubbles] + cut.sfx:
                assert text in system, text


def test_prompts_ask_for_new_lines_and_a_few_techniques():
    system = prompts.system_prompt(GenreId.DUNGEON_ADVENTURE)
    assert "한 줄도 그대로 쓰지 않는다" in system
    assert "2~4개만" in system


def test_gag_examples_cover_the_techniques():
    cuts = _gag_cuts()
    assert len(prompts.GAG_EXAMPLES) >= 5
    assert {cut.effect for cut in cuts} >= set(Effect)
    assert {bubble.style for cut in cuts for bubble in cut.bubbles} == set(BubbleStyle)
    assert any(not cut.bubbles for cut in cuts)  # a silent sound-effect cut
    assert sum(bool(cut.sfx) for cut in cuts) >= len(cuts) // 2


def test_gag_examples_follow_the_content_rules():
    for cut in _gag_cuts():
        assert not cut.question_ids(), cut.id
        for bubble in cut.bubbles:
            assert len(bubble.text) <= MAX_BUBBLE_CHARS, bubble.text
        for text in [bubble.text for bubble in cut.bubbles] + cut.sfx:
            assert banned_words(text) == [], text
            # Numbers come from the problem only, so the examples show none to copy.
            assert not any(ch.isdigit() for ch in text), text


def test_gag_examples_say_every_sound_effect():
    for cut in _gag_cuts():
        text = " ".join(bubble.text for bubble in cut.bubbles)
        for word in cut.sfx:
            assert not cut.bubbles or word in text, (cut.id, word)


def test_gag_hint_cut_has_no_sound_effect():
    mishap = [cuts for title, cuts in prompts.GAG_EXAMPLES if title.startswith("실패 장면")]
    assert mishap and mishap[0][-1].sfx == []


def test_episode_prompt_states_the_staging_rules():
    problems = generate_problems(UnitId.G5S1_FRAC_ADD_SUB, 2, random.Random(5))
    outline_request = LLMRequest(
        task="outline", system="", messages=(), json_schema={}, context={"problems": problems}
    )
    outline = Outline.model_validate_json(fake(outline_request))
    text = prompts.episode_prompt(spec(), problems, outline)
    rules = text.split("## 형식 규칙")[1].split("## 출력 형식")[0]
    assert all(emoji in rules for emoji in EFFECT_EMOJI)  # listed as "not props"
    assert "나레이션이나 대사" in rules
    assert "힌트" in rules.split("- sfx:")[1]
    assert prompts.PROMPT_VERSION == "gen-v10"


def test_sample_draft_reassembles(sample):
    problems = [make_problem(q.operation, *q.operands) for q in sample.questions]
    draft = EpisodeDraft.model_validate(episode_to_draft(sample))
    episode = assemble_episode(spec(), problems, draft, model="m", prompt_version="v")
    # Labelled as LLM output, every sample line now counts as a copy of the prompt example.
    issues = check_episode(episode).issues
    assert {issue.code for issue in issues} == {"copied_example_line"}
    assert sorted(c.id for c in episode.all_cuts()) == sorted(c.id for c in sample.all_cuts())


def test_extract_json_errors():
    with pytest.raises(ValueError):
        extract_json("no braces here")
    assert extract_json('pre {"a": {"b": 1}} post') == '{"a": {"b": 1}}'


def test_retry_prompt_lists_errors():
    text = prompts.retry_prompt(["first", "second"])
    assert "- first\n- second" in text
