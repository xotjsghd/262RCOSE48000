"""Automatic checks run before human review (DECISIONS.md §10).

Errors block publishing; warnings are shown to the reviewer only.
"""

from __future__ import annotations

import re
from collections.abc import Iterator

from mathtoon_engine.fraction import format_value
from mathtoon_engine.prompts import example_lines
from mathtoon_engine.rules import (
    MAX_COMMON_DEN,
    RULE_OPERATIONS,
    applicable_rules,
    common_den,
    correct_value,
    input_type_for,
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
    FractionValue,
    Operation,
    Question,
    Speaker,
    is_effect_emoji,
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
# A fraction a/b is read "b분의 a", so a particle right after it follows the last sound of a.
FRACTION_WORD = re.compile(r"(\d+)/(\d+)([가-힣]+)")
VOWEL_END_DIGITS = frozenset("2459")  # 이, 사, 오, 구
RIEUL_END_DIGITS = frozenset("178")  # 일, 칠, 팔 (로, not 으로)
PARTICLE_PAIRS = (("은", "는"), ("이", "가"), ("을", "를"), ("과", "와"))
# The app gives a star piece when all lessons of a unit are done (§15), so a comic stops before
# Pi gets one: a star piece next to a getting verb in the same sentence is flagged.
_GOT = r"(획득|받았|받는다|건넸|건네|잡았|얻었|얻는다|손에 넣|찾았)"
STAR_PIECE_CLAIM = re.compile(rf"별 ?조각[^.!?]*{_GOT}|{_GOT}[^.?]{{0,14}}별 ?조각(!|$|이다|이야)")

ERROR = CheckSeverity.ERROR
WARNING = CheckSeverity.WARNING


def check_episode(episode: Episode) -> CheckReport:
    issues: list[CheckIssue] = []
    issues += _check_main_story(episode)
    issues += _check_backgrounds(episode)
    issues += _check_text(episode)
    issues += _check_copies(episode)
    issues += _check_staging(episode)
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

        for bi, bubble in enumerate(cut.bubbles):
            for written, fixed in fraction_particle_errors(bubble.text):
                issues.append(
                    _issue(
                        "fraction_particle",
                        WARNING,
                        f"{cut.id}: '{written}' should be '{fixed}' "
                        f"(a/b is read 'b분의 a'; the particle follows a): {bubble.text}",
                        f"{path}.bubbles[{bi}]",
                    )
                )

    for path, text in texts:
        for word in banned_words(text):
            issues.append(_issue("banned_expression", ERROR, f"'{word}' in: {text}", path))
        if STAR_PIECE_CLAIM.search(text) and (path == "summary" or ".bubbles[" in path):
            issues.append(
                _issue(
                    "star_piece_claim",
                    WARNING,
                    f"a star piece is earned by finishing the unit, not inside a comic: {text}",
                    path,
                )
            )
    return issues


def fraction_particle_errors(text: str) -> list[tuple[str, str]]:
    """(written, corrected) for each particle after a fraction that does not match how it is read.

    A unit right after the fraction (1/2m를) decides the particle itself, so those are not checked.
    """
    errors = []
    for match in FRACTION_WORD.finditer(text):
        numerator, word = match.group(1), match.group(3)
        fixed = _fix_particle(numerator[-1], word)
        if fixed != word:
            fraction = f"{numerator}/{match.group(2)}"
            errors.append((fraction + word, fraction + fixed))
    return errors


def _fix_particle(last_digit: str, word: str) -> str:
    vowel = last_digit in VOWEL_END_DIGITS
    if word.startswith(("이에요", "예요")):
        return ("예요" if vowel else "이에요") + word.removeprefix("이에요").removeprefix("예요")
    if word.startswith("이") and len(word) > 1:  # copula: 이야, 이니까, 이고, 이라서 ...
        return word[1:] if vowel else word
    if word.startswith(("야", "니까")):
        return word if vowel else "이" + word
    if word.startswith("으로"):
        return word if not vowel and last_digit not in RIEUL_END_DIGITS else word[1:]
    if word.startswith("로"):
        return word if vowel or last_digit in RIEUL_END_DIGITS else "으" + word
    for after_consonant, after_vowel in PARTICLE_PAIRS:
        if word.startswith((after_consonant, after_vowel)):
            return (after_vowel if vowel else after_consonant) + word[1:]
    return word


def _calm_cut_paths(episode: Episode) -> set[str]:
    """Hint cuts (the last cut of each misconception and generic scene) and explanation cuts."""
    paths = set()
    for qi, question in enumerate(episode.questions):
        base = f"questions[{qi}]"
        for mi, branch in enumerate(question.misconceptions):
            paths.add(f"{base}.misconceptions[{mi}].cuts[{len(branch.cuts) - 1}]")
        paths.add(f"{base}.generic.cuts[{len(question.generic.cuts) - 1}]")
        explanation = range(len(question.explanation.cuts))
        paths.update(f"{base}.explanation.cuts[{ci}]" for ci in explanation)
    return paths


def _check_staging(episode: Episode) -> list[CheckIssue]:
    """Sound effects must have a visible source, and props must be things in the scene."""
    issues = []
    calm = _calm_cut_paths(episode)
    for path, cut in _cuts_with_paths(episode):
        text = " ".join(bubble.text for bubble in cut.bubbles)
        for si, word in enumerate(cut.sfx):
            sfx_path = f"{path}.sfx[{si}]"
            if cut.bubbles and word not in text:
                issues.append(
                    _issue(
                        "sfx_not_in_text",
                        ERROR,
                        f"{cut.id}: sound effect '{word}' is not in the cut's narration or lines; "
                        "write who or what makes it (e.g. narration '문이 쿵 닫혔다') or remove it",
                        sfx_path,
                    )
                )
            if path in calm:
                issues.append(
                    _issue(
                        "sfx_in_calm_scene",
                        ERROR,
                        f"{cut.id}: no sound effects on hint or explanation cuts ('{word}')",
                        sfx_path,
                    )
                )
        for pi, prop in enumerate(cut.props):
            if is_effect_emoji(prop):
                issues.append(
                    _issue(
                        "effect_emoji_prop",
                        ERROR,
                        f"{cut.id}: '{prop}' is an effect, not a thing in the scene; "
                        "use the cut's effect instead",
                        f"{path}.props[{pi}]",
                    )
                )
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


def _bar_den(operation: Operation, a: FractionValue, b: FractionValue) -> int:
    """The finest pieces a fraction bar needs to show this problem's working."""
    if operation == Operation.MUL:
        return a.den * b.den
    if operation == Operation.DIV:
        return a.den * b.whole if b.num == 0 else common_den(a, b)
    if operation == Operation.TO_DEN:
        return max(a.den, b.whole)
    return common_den(a, b)


def _check_math(question: Question, path: str) -> list[CheckIssue]:
    a, b = question.operands
    if question.operation == Operation.DIV and b.to_fraction() == 0:
        return [_issue("division_by_zero", ERROR, f"{question.id}: divides by zero", path)]
    expected = correct_value(question.operation, a, b)
    if expected < 0:
        return [_issue("negative_result", ERROR, f"{question.id}: the result is negative", path)]

    issues = []
    wanted_input = input_type_for(question.operation)
    if question.input_type != wanted_input:
        issues.append(
            _issue(
                "input_type_mismatch",
                ERROR,
                f"{question.id}: {question.operation.value} needs {wanted_input.value} input, "
                f"not {question.input_type.value}",
                f"{path}.input_type",
            )
        )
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
    if not question.misconceptions and question.operation in RULE_OPERATIONS:
        issues.append(
            _issue("no_misconception", WARNING, f"{question.id}: no misconception scenes", path)
        )

    pieces = _bar_den(question.operation, a, b)
    if pieces > MAX_COMMON_DEN:
        issues.append(
            _issue(
                "denominator_too_large",
                WARNING,
                f"{question.id}: the working needs {pieces} pieces, more than the fraction bar "
                f"limit {MAX_COMMON_DEN}",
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
