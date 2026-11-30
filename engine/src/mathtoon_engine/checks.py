"""Automatic checks run before human review (DECISIONS.md §10).

Errors block publishing; warnings are shown to the reviewer only.
"""

from __future__ import annotations

from collections.abc import Iterator

from mathtoon_engine.fraction import format_value
from mathtoon_engine.prompts import example_lines
from mathtoon_engine.rules import (
    MAX_COMMON_DEN,
    applicable_rules,
    common_den,
    correct_value,
    rule_answer,
)
from mathtoon_engine.schema import (
    GENRE_BACKGROUNDS,
    MAX_BUBBLE_CHARS,
    MAX_MAIN_CUTS,
    MIN_MAIN_CUTS,
    CheckIssue,
    CheckReport,
    CheckSeverity,
    Cut,
    Episode,
    Question,
    Speaker,
    strip_placeholders,
)

# Substrings that must never appear in content for children. Extend as reviewers find more.
BANNED_EXPRESSIONS: tuple[str, ...] = (
    "바보",
    "멍청",
    "한심",
    "닥쳐",
    "꺼져",
    "미친",
    "병신",
    "젠장",
    "빌어먹을",
    "죽어",
    "죽여",
    "죽을",
    "죽었",
    "죽이",
    "살인",
    "시체",
    "피투성이",
    "때려",
)
# Ordinary words that contain a banned substring (반죽이 → 죽이). They are removed before matching.
SAFE_WORDS: tuple[str, ...] = ("반죽",)
# Lines this short ("가 보자고!") are common phrases, not copies of the prompt examples.
MIN_COPY_CHARS = 5

ERROR = CheckSeverity.ERROR
WARNING = CheckSeverity.WARNING


def check_episode(episode: Episode) -> CheckReport:
    issues: list[CheckIssue] = []
    issues += _check_main_story(episode)
    issues += _check_backgrounds(episode)
    issues += _check_text(episode)
    issues += _check_copies(episode)
    for index, question in enumerate(episode.questions):
        issues += _check_math(question, f"questions[{index}]")
        issues += _check_scenes(episode, question, f"questions[{index}]")
    return CheckReport(issues=issues)


def _issue(code: str, severity: CheckSeverity, message: str, path: str | None) -> CheckIssue:
    return CheckIssue(code=code, severity=severity, message=message, path=path)


def _cuts_with_paths(episode: Episode) -> Iterator[tuple[str, Cut]]:
    for i, cut in enumerate(episode.cuts):
        yield f"cuts[{i}]", cut
    for qi, question in enumerate(episode.questions):
        base = f"questions[{qi}]"
        for mi, branch in enumerate(question.misconceptions):
            for ci, cut in enumerate(branch.cuts):
                yield f"{base}.misconceptions[{mi}].cuts[{ci}]", cut
        for scene in ("correct", "generic", "explanation"):
            for ci, cut in enumerate(getattr(question, scene).cuts):
                yield f"{base}.{scene}.cuts[{ci}]", cut


def _check_main_story(episode: Episode) -> list[CheckIssue]:
    count = len(episode.cuts)
    if MIN_MAIN_CUTS <= count <= MAX_MAIN_CUTS:
        return []
    return [
        _issue(
            "main_cut_count",
            ERROR,
            f"main story has {count} cuts; it needs {MIN_MAIN_CUTS}-{MAX_MAIN_CUTS}",
            "cuts",
        )
    ]


def _check_backgrounds(episode: Episode) -> list[CheckIssue]:
    allowed = GENRE_BACKGROUNDS[episode.genre]
    return [
        _issue(
            "background_outside_genre",
            ERROR,
            f"{cut.id}: {cut.background.value} is not a {episode.genre.value} background",
            f"{path}.background",
        )
        for path, cut in _cuts_with_paths(episode)
        if cut.background not in allowed
    ]


def _check_text(episode: Episode) -> list[CheckIssue]:
    issues = []
    texts = [("title", episode.title), ("summary", episode.summary)]
    for path, cut in _cuts_with_paths(episode):
        for bi, bubble in enumerate(cut.bubbles):
            bubble_path = f"{path}.bubbles[{bi}]"
            texts.append((bubble_path, bubble.text))
            length = len(strip_placeholders(bubble.text))
            if length > MAX_BUBBLE_CHARS:
                issues.append(
                    _issue(
                        "bubble_too_long",
                        ERROR,
                        f"{cut.id}: {length} characters (max {MAX_BUBBLE_CHARS}): {bubble.text}",
                        bubble_path,
                    )
                )
        for di, diagram in enumerate(cut.diagrams):
            if diagram.label:
                texts.append((f"{path}.diagrams[{di}].label", diagram.label))
        for si, word in enumerate(cut.sfx):
            texts.append((f"{path}.sfx[{si}]", word))

    for path, text in texts:
        for word in banned_words(text):
            issues.append(_issue("banned_expression", ERROR, f"'{word}' in: {text}", path))
    return issues


def _letters(text: str) -> str:
    return "".join(ch for ch in text if ch.isalnum())


def _check_copies(episode: Episode) -> list[CheckIssue]:
    """LLM episodes should write their own lines, not reuse the ones the prompts show."""
    if episode.meta.author != "llm":
        return []
    shown = {_letters(line) for line in example_lines()}
    issues = []
    for path, cut in _cuts_with_paths(episode):
        for bi, bubble in enumerate(cut.bubbles):
            letters = _letters(bubble.text)
            if len(letters) >= MIN_COPY_CHARS and letters in shown:
                issues.append(
                    _issue(
                        "copied_example_line",
                        WARNING,
                        f"{cut.id}: same line as a prompt example: {bubble.text}",
                        f"{path}.bubbles[{bi}]",
                    )
                )
    return issues


def banned_words(text: str) -> list[str]:
    """The banned expressions found in `text`, ignoring the ordinary words in SAFE_WORDS."""
    for safe in SAFE_WORDS:
        text = text.replace(safe, " ")
    return [word for word in BANNED_EXPRESSIONS if word in text]


def _check_math(question: Question, path: str) -> list[CheckIssue]:
    a, b = question.operands
    expected = correct_value(question.operation, a, b)
    if expected < 0:
        return [_issue("negative_result", ERROR, f"{question.id}: the result is negative", path)]

    issues = []
    if question.answer.to_fraction() != expected:
        issues.append(
            _issue(
                "answer_mismatch",
                ERROR,
                f"{question.id}: answer {format_value(question.answer)}, "
                f"but the operands give {format_value(expected)}",
                f"{path}.answer",
            )
        )

    for mi, branch in enumerate(question.misconceptions):
        expected_wrong = rule_answer(branch.rule, question.operation, a, b)
        branch_path = f"{path}.misconceptions[{mi}]"
        if expected_wrong is None:
            message = f"{question.id}: rule {branch.rule.value} does not apply to this problem"
        elif branch.value.to_fraction() != expected_wrong.to_fraction():
            message = (
                f"{question.id}: {branch.rule.value} gives {format_value(expected_wrong)}, "
                f"not {format_value(branch.value)}"
            )
        else:
            continue
        issues.append(_issue("rule_value_mismatch", ERROR, message, branch_path))

    values = [("answer", question.answer.to_fraction())] + [
        (branch.rule.value, branch.value.to_fraction()) for branch in question.misconceptions
    ]
    for i, (name_i, value_i) in enumerate(values):
        for name_j, value_j in values[i + 1 :]:
            if value_i == value_j:
                issues.append(
                    _issue(
                        "value_collision",
                        ERROR,
                        f"{question.id}: {name_i} and {name_j} are both {format_value(value_i)}",
                        path,
                    )
                )

    covered = {branch.rule for branch in question.misconceptions}
    for rule in applicable_rules(question.operation, a, b):
        if rule not in covered:
            issues.append(
                _issue(
                    "missing_applicable_rule",
                    WARNING,
                    f"{question.id}: {rule.value} applies but has no scene; its answers get "
                    "the generic hint",
                    f"{path}.misconceptions",
                )
            )
    if not question.misconceptions:
        issues.append(
            _issue("no_misconception", WARNING, f"{question.id}: no misconception scenes", path)
        )

    big_l = common_den(a, b)
    if big_l > MAX_COMMON_DEN:
        issues.append(
            _issue(
                "denominator_too_large",
                WARNING,
                f"{question.id}: common denominator {big_l} exceeds the fraction bar limit "
                f"{MAX_COMMON_DEN}",
                f"{path}.operands",
            )
        )
    return issues


def _blank_cut_index(episode: Episode, question_id: str) -> int:
    for index, cut in enumerate(episode.cuts):
        if question_id in cut.question_ids():
            return index
    raise ValueError(f"no blank for {question_id}")  # unreachable: the schema guarantees one


def _check_scenes(episode: Episode, question: Question, path: str) -> list[CheckIssue]:
    issues = []

    hint_scenes = [
        (f"{path}.misconceptions[{mi}]", branch.cuts)
        for mi, branch in enumerate(question.misconceptions)
    ] + [(f"{path}.generic", question.generic.cuts)]
    for scene_path, cuts in hint_scenes:
        if not any(bubble.speaker == Speaker.BUDDY for bubble in cuts[-1].bubbles):
            issues.append(
                _issue(
                    "hint_missing",
                    ERROR,
                    f"{question.id}: the last cut ({cuts[-1].id}) needs a hint from buddy",
                    scene_path,
                )
            )

    if not any(cut.diagrams for cut in question.explanation.cuts):
        issues.append(
            _issue(
                "explanation_without_diagram",
                WARNING,
                f"{question.id}: the explanation has no fraction bar",
                f"{path}.explanation",
            )
        )

    lead_in = episode.cuts[: _blank_cut_index(episode, question.id) + 1]
    story = " ".join(bubble.text for cut in lead_in for bubble in cut.bubbles)
    for operand in question.operands:
        written = format_value(operand)
        if written not in story:
            issues.append(
                _issue(
                    "operands_not_mentioned",
                    WARNING,
                    f"{question.id}: '{written}' does not appear in the story before the blank",
                    f"{path}.operands",
                )
            )
    return issues
