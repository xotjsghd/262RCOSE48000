"""MathToon contract shared by engine, backend, and frontend.

Everything that crosses a part boundary (episode JSON, ID lists, grading and
check results, the generation interface) is defined here. Change this file
only through a PR, update docs/ in the same PR, and re-run
`uv run python -m mathtoon_engine.export_schema`.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterator
from enum import StrEnum
from fractions import Fraction
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, computed_field, model_validator

SCHEMA_VERSION = "1.0"

ID_PATTERN = r"^[a-z0-9][a-z0-9_-]*$"
QUESTION_ID_PATTERN = r"^q[1-9][0-9]*$"

# Layout limits. The renderer depends on the per-cut limits (characters through sfx), so the
# schema enforces them. The rest are content rules enforced by checks.py.
MAX_CHARACTERS_PER_CUT = 3
MAX_BUBBLES_PER_CUT = 2
MAX_DIAGRAMS_PER_CUT = 3
MAX_PROPS_PER_CUT = 3
MAX_SFX_PER_CUT = 2
MAX_SFX_CHARS = 6
MAX_BUBBLE_CHARS = 40  # counted with {{q}} placeholders removed
MIN_MAIN_CUTS = 8
MAX_STEP_CHARS = 60  # one line of a worked solution
MAX_MAIN_CUTS = 20

PLACEHOLDER_RE = re.compile(r"\{\{(q[1-9][0-9]*)\}\}")
_STRAY_BRACES_RE = re.compile(r"\{\{|\}\}")


# ---------------------------------------------------------------------------
# ID lists
# ---------------------------------------------------------------------------


class UnitId(StrEnum):
    """Units in path order (2022 curriculum, grades 5-6 fractions)."""

    G5S1_FRAC_EQUIV = "g5s1_frac_equiv"  # 약분과 통분, [6수01-06] [6수01-07]
    G5S1_FRAC_ADD_SUB = "g5s1_frac_add_sub"  # 분수의 덧셈과 뺄셈, [6수01-08]
    G5S2_FRAC_MUL = "g5s2_frac_mul"  # 분수의 곱셈, [6수01-09]
    G6S1_FRAC_DIV = "g6s1_frac_div"  # 분수의 나눗셈 (÷ 자연수), [6수01-10] [6수01-11]


class GenreId(StrEnum):
    DUNGEON_ADVENTURE = "dungeon_adventure"
    MAGIC_SHOP = "magic_shop"
    SCHOOL_MISCHIEF = "school_mischief"


UNIT_LABELS: dict[UnitId, str] = {
    UnitId.G5S1_FRAC_EQUIV: "5-1 약분과 통분",
    UnitId.G5S1_FRAC_ADD_SUB: "5-1 분수의 덧셈과 뺄셈",
    UnitId.G5S2_FRAC_MUL: "5-2 분수의 곱셈",
    UnitId.G6S1_FRAC_DIV: "6-1 분수의 나눗셈",
}
GENRE_LABELS: dict[GenreId, str] = {
    GenreId.DUNGEON_ADVENTURE: "던전 어드벤처",
    GenreId.MAGIC_SHOP: "신비한 가게",
    GenreId.SCHOOL_MISCHIEF: "학교 대소동",
}

# Episode ids start with these. 덧셈과 뺄셈 keeps its first, genre-based form.
_GENRE_ID_PARTS = {
    GenreId.DUNGEON_ADVENTURE: "dungeon",
    GenreId.MAGIC_SHOP: "shop",
    GenreId.SCHOOL_MISCHIEF: "school",
}
_UNIT_ID_PREFIXES = {
    UnitId.G5S1_FRAC_EQUIV: "g5s1-equiv-",
    UnitId.G5S2_FRAC_MUL: "g5s2-mul-",
    UnitId.G6S1_FRAC_DIV: "g6s1-div-",
}


def episode_id_prefix(unit: UnitId, genre: GenreId) -> str:
    """g5s1-dungeon- for 덧셈과 뺄셈 episodes; g5s1-equiv-, g5s2-mul-, g6s1-div- for the rest."""
    return _UNIT_ID_PREFIXES.get(unit, f"g5s1-{_GENRE_ID_PARTS[genre]}-")


class CharacterId(StrEnum):
    HERO = "hero"  # 파이 (Pi)
    BUDDY = "buddy"  # 루트 (Root)


class Speaker(StrEnum):
    HERO = "hero"
    BUDDY = "buddy"
    NARRATOR = "narrator"  # caption box, no speech tail


class Expression(StrEnum):
    NEUTRAL = "neutral"
    HAPPY = "happy"
    SURPRISED = "surprised"
    CONFUSED = "confused"


class Pose(StrEnum):
    STAND = "stand"
    POINT = "point"


class Position(StrEnum):
    LEFT = "left"
    CENTER = "center"
    RIGHT = "right"


class BackgroundId(StrEnum):
    DUNGEON_GATE = "bg_dungeon_gate"
    DUNGEON_HALL = "bg_dungeon_hall"
    POTION_ROOM = "bg_potion_room"
    SHOP_FRONT = "bg_shop_front"
    SHOP_KITCHEN = "bg_shop_kitchen"
    SHOP_STORAGE = "bg_shop_storage"
    SCHOOL_CLASSROOM = "bg_school_classroom"
    SCHOOL_CAFETERIA = "bg_school_cafeteria"
    SCHOOL_PLAYGROUND = "bg_school_playground"


# The backgrounds each genre's stories are told in. Generation prompts offer only these.
GENRE_BACKGROUNDS: dict[GenreId, tuple[BackgroundId, ...]] = {
    GenreId.DUNGEON_ADVENTURE: (
        BackgroundId.DUNGEON_GATE,
        BackgroundId.DUNGEON_HALL,
        BackgroundId.POTION_ROOM,
    ),
    GenreId.MAGIC_SHOP: (
        BackgroundId.SHOP_FRONT,
        BackgroundId.SHOP_KITCHEN,
        BackgroundId.SHOP_STORAGE,
    ),
    GenreId.SCHOOL_MISCHIEF: (
        BackgroundId.SCHOOL_CLASSROOM,
        BackgroundId.SCHOOL_CAFETERIA,
        BackgroundId.SCHOOL_PLAYGROUND,
    ),
}


class Effect(StrEnum):
    """A short animation played once when the cut appears."""

    SHAKE = "shake"  # surprise, mistake, impact
    BOOM = "boom"  # explosion, pop
    SPARKLE = "sparkle"  # magic, success
    FLASH = "flash"  # spell, realization
    BOUNCE = "bounce"  # joy, excitement


class BubbleStyle(StrEnum):
    NORMAL = "normal"
    SHOUT = "shout"  # spiky bubble
    THOUGHT = "thought"  # cloud-shaped inner thought


class MisconceptionRuleId(StrEnum):
    COMBINE_NUM_DEN = "frac.combine_num_den"
    NUM_NOT_SCALED = "frac.num_not_scaled"
    BORROW_AS_TEN = "frac.borrow_as_ten"


class Operation(StrEnum):
    """What a question asks for, with operands (a, b)."""

    ADD = "add"  # a + b
    SUB = "sub"  # a - b
    MUL = "mul"  # a × b
    DIV = "div"  # a ÷ b (b is a natural number)
    TO_DEN = "to_den"  # a = □/b, b a natural number: the numerator a × b
    LCD = "lcd"  # the smallest common denominator of a and b
    MAX = "max"  # the larger of a and b


class ProblemKind(StrEnum):
    """Problem shapes made by rules.generate_problem; each belongs to one unit (UNIT_KINDS)."""

    EQUIV_UP = "equiv_up"  # 2/3 = □/12
    EQUIV_DOWN = "equiv_down"  # 약분: 8/12 = □/3
    COMMON_DEN = "common_den"  # 가장 작은 공통분모
    COMPARE = "compare"  # 더 큰 분수
    ADD_PROPER = "add_proper"  # 진분수 + 진분수
    SUB_PROPER = "sub_proper"  # 진분수 - 진분수
    ADD_MIXED = "add_mixed"  # 대분수 + 대분수
    SUB_MIXED_BORROW = "sub_mixed_borrow"  # 받아내림이 있는 대분수 - 대분수
    MUL_PROPER_NAT = "mul_proper_nat"  # 진분수 × 자연수
    MUL_MIXED_NAT = "mul_mixed_nat"  # 대분수 × 자연수
    MUL_PROPER_PROPER = "mul_proper_proper"  # 진분수 × 진분수
    MUL_MIXED_MIXED = "mul_mixed_mixed"  # 대분수 × 대분수
    DIV_NAT_NAT = "div_nat_nat"  # 자연수 ÷ 자연수 = 분수
    DIV_PROPER_NAT = "div_proper_nat"  # 진분수 ÷ 자연수
    DIV_MIXED_NAT = "div_mixed_nat"  # 대분수 ÷ 자연수


class InputType(StrEnum):
    INTEGER = "integer"
    FRACTION = "fraction"


class GradeResultType(StrEnum):
    CORRECT = "correct"
    MISCONCEPTION = "misconception"
    GENERIC = "generic"
    INVALID = "invalid"


class InvalidReason(StrEnum):
    EMPTY = "empty"  # every box is empty
    INCOMPLETE = "incomplete"  # only one of numerator / denominator filled
    NOT_A_NUMBER = "not_a_number"  # a box holds something other than digits
    ZERO_DENOMINATOR = "zero_denominator"


class CheckSeverity(StrEnum):
    ERROR = "error"  # blocks publishing
    WARNING = "warning"  # shown to the reviewer only


# ---------------------------------------------------------------------------
# Episode
# ---------------------------------------------------------------------------


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


class FractionValue(_Model):
    """A non-negative number written as whole + num/den. Integers use num=0, den=1."""

    whole: int = Field(default=0, ge=0)
    num: int = Field(default=0, ge=0)
    den: int = Field(default=1, ge=1)

    def to_fraction(self) -> Fraction:
        return self.whole + Fraction(self.num, self.den)


class FractionBar(_Model):
    """A bar split into `den` equal pieces with `shaded` of them filled."""

    type: Literal["fraction_bar"]
    den: int = Field(ge=1, le=24)
    shaded: int = Field(ge=0)
    label: str | None = Field(default=None, max_length=20)

    @model_validator(mode="after")
    def _shaded_fits(self) -> FractionBar:
        if self.shaded > self.den:
            raise ValueError("shaded must not exceed den")
        return self


# Becomes a discriminated union on `type` when number_line is added.
Diagram = FractionBar


class SolutionStep(_Model):
    """One line of a worked solution, made by code (steps.py), with optional fraction bars."""

    text: str = Field(min_length=1, max_length=MAX_STEP_CHARS)
    diagrams: list[Diagram] = Field(default_factory=list, max_length=MAX_DIAGRAMS_PER_CUT)


class CharacterPlacement(_Model):
    id: CharacterId
    expression: Expression
    pose: Pose
    position: Position


class Bubble(_Model):
    speaker: Speaker
    text: str = Field(min_length=1)
    style: BubbleStyle = BubbleStyle.NORMAL


def find_placeholders(text: str) -> list[str]:
    """Question ids referenced as {{qN}} in a bubble text, in order."""
    return PLACEHOLDER_RE.findall(text)


def strip_placeholders(text: str) -> str:
    return PLACEHOLDER_RE.sub("", text)


# Emoji that draw an effect, not a thing in the scene. checks.py rejects them as props
# (the cut's `effect` draws sparkles, smoke and so on). Compared without U+FE0F.
EFFECT_EMOJI: frozenset[str] = frozenset("✨💫💨💦💤🌀🎵🎶♨💥")


def is_effect_emoji(emoji: str) -> bool:
    return emoji.replace("️", "") in EFFECT_EMOJI


# Emoji props. Any emoji is allowed; the check only keeps text out and one emoji per item.
_MAX_EMOJI_CODEPOINTS = 16  # the longest standard sequences (families, flags) are about 10
_ZWJ = 0x200D
_KEYCAP_BASES = set("0123456789#*")
# Emoji whose code point is not in the "So" (other symbol) category, e.g. ‼ ℹ ↔ ◼ 〰.
_EMOJI_OUTSIDE_SO = {
    0x203C, 0x2049, 0x2139, 0x2194, 0x25FB, 0x25FC, 0x25FD, 0x25FE, 0x2934, 0x2935, 0x3030, 0x303D,
}  # fmt: skip


def _is_regional_indicator(cp: int) -> bool:
    return 0x1F1E6 <= cp <= 0x1F1FF


def _is_pictograph(cp: int) -> bool:
    category = unicodedata.category(chr(cp))
    # Emoji newer than Python's Unicode tables show up as unassigned (Cn).
    return (
        category == "So"
        or cp in _EMOJI_OUTSIDE_SO
        or 0x1F3FB <= cp <= 0x1F3FF  # a skin tone on its own is a color swatch
        or (category == "Cn" and 0x1F000 <= cp <= 0x1FAFF)
    )


def _is_emoji_modifier(cp: int) -> bool:
    return (
        cp in (0xFE0E, 0xFE0F, 0x20E3)  # text/emoji style, keycap
        or 0x1F3FB <= cp <= 0x1F3FF  # skin tones
        or 0xE0020 <= cp <= 0xE007F  # tags (subdivision flags)
    )


def is_single_emoji(text: str) -> bool:
    """True when `text` is exactly one emoji, including ZWJ sequences, flags, and keycaps."""
    cps = [ord(ch) for ch in text]
    if not cps or len(cps) > _MAX_EMOJI_CODEPOINTS:
        return False
    i, n = 0, len(cps)
    while True:
        if _is_regional_indicator(cps[i]):  # flags are a pair of regional indicators
            if i + 1 == n or not _is_regional_indicator(cps[i + 1]):
                return False
            i += 2
        elif text[i] in _KEYCAP_BASES:  # 1️⃣ = digit + optional FE0F + 20E3
            i += 1
            if i < n and cps[i] == 0xFE0F:
                i += 1
            if i == n or cps[i] != 0x20E3:
                return False
            i += 1
        elif _is_pictograph(cps[i]):
            i += 1
        else:
            return False
        while i < n and _is_emoji_modifier(cps[i]):
            i += 1
        if i == n:
            return True
        if cps[i] != _ZWJ or i + 1 == n:
            return False
        i += 1


SoundEffect = Annotated[str, Field(min_length=1, max_length=MAX_SFX_CHARS)]


class Cut(_Model):
    id: str = Field(pattern=ID_PATTERN)
    background: BackgroundId
    effect: Effect | None = None
    sfx: list[SoundEffect] = Field(default_factory=list, max_length=MAX_SFX_PER_CUT)  # e.g. 펑
    props: list[str] = Field(default_factory=list, max_length=MAX_PROPS_PER_CUT)  # emoji
    characters: list[CharacterPlacement] = Field(
        default_factory=list, max_length=MAX_CHARACTERS_PER_CUT
    )
    bubbles: list[Bubble] = Field(default_factory=list, max_length=MAX_BUBBLES_PER_CUT)
    diagrams: list[Diagram] = Field(default_factory=list, max_length=MAX_DIAGRAMS_PER_CUT)

    @model_validator(mode="after")
    def _check_cut(self) -> Cut:
        for prop in self.props:
            if not is_single_emoji(prop):
                raise ValueError(f"cut {self.id}: prop '{prop}' must be a single emoji")

        ids = [c.id for c in self.characters]
        if len(ids) != len(set(ids)):
            raise ValueError(f"cut {self.id}: a character appears twice")
        positions = [c.position for c in self.characters]
        if len(positions) != len(set(positions)):
            raise ValueError(f"cut {self.id}: two characters share a position")

        present = {c.value for c in ids}
        for bubble in self.bubbles:
            if bubble.speaker != Speaker.NARRATOR and bubble.speaker.value not in present:
                raise ValueError(
                    f"cut {self.id}: speaker '{bubble.speaker.value}' is not among the characters"
                )
            if _STRAY_BRACES_RE.search(strip_placeholders(bubble.text)):
                raise ValueError(f"cut {self.id}: malformed placeholder in '{bubble.text}'")
            if find_placeholders(bubble.text) and bubble.speaker != Speaker.HERO:
                raise ValueError(f"cut {self.id}: only the hero's bubble may hold a blank")
            if find_placeholders(bubble.text) and bubble.style == BubbleStyle.THOUGHT:
                raise ValueError(f"cut {self.id}: a thought bubble cannot hold a blank")
            if bubble.speaker == Speaker.NARRATOR and bubble.style != BubbleStyle.NORMAL:
                raise ValueError(f"cut {self.id}: narrator captions use the normal style")

        if len(self.question_ids()) > 1:
            raise ValueError(f"cut {self.id}: at most one blank per cut")
        return self

    def question_ids(self) -> list[str]:
        return [qid for b in self.bubbles for qid in find_placeholders(b.text)]


class Scene(_Model):
    cuts: list[Cut] = Field(min_length=1)


class MisconceptionBranch(_Model):
    rule: MisconceptionRuleId
    value: FractionValue  # the answer a student following this rule would give
    cuts: list[Cut] = Field(min_length=1)


class Question(_Model):
    id: str = Field(pattern=QUESTION_ID_PATTERN)
    input_type: InputType
    operation: Operation
    operands: list[FractionValue] = Field(min_length=2, max_length=2)
    answer: FractionValue
    misconceptions: list[MisconceptionBranch] = Field(default_factory=list)
    correct: Scene
    generic: Scene
    explanation: Scene

    @model_validator(mode="after")
    def _check_question(self) -> Question:
        rules = [m.rule for m in self.misconceptions]
        if len(rules) != len(set(rules)):
            raise ValueError(f"question {self.id}: a misconception rule is listed twice")
        if self.input_type == InputType.INTEGER and self.answer.num != 0:
            raise ValueError(f"question {self.id}: integer input needs an integer answer")
        for cut in self.branch_cuts():
            if cut.question_ids():
                raise ValueError(f"question {self.id}: branch cut {cut.id} must not hold a blank")
        return self

    def branch_cuts(self) -> Iterator[Cut]:
        for branch in self.misconceptions:
            yield from branch.cuts
        yield from self.correct.cuts
        yield from self.generic.cuts
        yield from self.explanation.cuts


class EpisodeMeta(_Model):
    author: Literal["human", "llm"]
    model: str | None = None
    prompt_version: str | None = None

    @model_validator(mode="after")
    def _llm_needs_versions(self) -> EpisodeMeta:
        if self.author == "llm" and not (self.model and self.prompt_version):
            raise ValueError("LLM-generated episodes must record model and prompt_version")
        return self


class Episode(_Model):
    schema_version: Literal["1.0"]
    id: str = Field(pattern=ID_PATTERN)
    unit: UnitId
    genre: GenreId
    title: str = Field(min_length=1, max_length=40)
    summary: str = Field(min_length=1, max_length=100)
    meta: EpisodeMeta
    cuts: list[Cut] = Field(min_length=1)  # main story, in reading order
    questions: list[Question] = Field(min_length=1)  # in the order their blanks appear

    @model_validator(mode="after")
    def _check_links(self) -> Episode:
        cut_ids = [c.id for c in self.all_cuts()]
        duplicates = sorted({cid for cid in cut_ids if cut_ids.count(cid) > 1})
        if duplicates:
            raise ValueError(f"duplicate cut ids: {duplicates}")

        question_ids = [q.id for q in self.questions]
        if len(question_ids) != len(set(question_ids)):
            raise ValueError("duplicate question ids")

        placed = [qid for cut in self.cuts for qid in cut.question_ids()]
        if placed != question_ids:
            raise ValueError(
                "each question must have exactly one blank in the main story, "
                f"in list order: blanks {placed} vs questions {question_ids}"
            )
        return self

    def all_cuts(self) -> Iterator[Cut]:
        yield from self.cuts
        for question in self.questions:
            yield from question.branch_cuts()

    def question(self, question_id: str) -> Question:
        for question in self.questions:
            if question.id == question_id:
                return question
        raise KeyError(question_id)

    def to_student(self) -> StudentEpisode:
        """The episode as sent to students: no meta, answers, or misconception values.

        Each question gains its code-made formula and task line (expressions.py).
        """
        from mathtoon_engine.expressions import expression, instruction  # imports this module

        hidden_in_question = {"answer": True, "misconceptions": {"__all__": {"value"}}}
        data = self.model_dump(exclude={"meta": True, "questions": {"__all__": hidden_in_question}})
        for question, shown in zip(self.questions, data["questions"], strict=True):
            shown["expression"] = expression(question.operation, question.operands)
            shown["instruction"] = instruction(question.operation)
        return StudentEpisode.model_validate(data)


class StudentMisconceptionBranch(_Model):
    rule: MisconceptionRuleId
    cuts: list[Cut]


class StudentQuestion(_Model):
    id: str
    input_type: InputType
    operation: Operation
    operands: list[FractionValue]
    expression: str  # the formula with its blank, e.g. "2/3 = □/12"
    instruction: str  # textbook-style task line, e.g. "□ 안에 알맞은 수를 써넣으세요."
    misconceptions: list[StudentMisconceptionBranch]
    correct: Scene
    generic: Scene
    explanation: Scene


class StudentEpisode(_Model):
    schema_version: Literal["1.0"]
    id: str
    unit: UnitId
    genre: GenreId
    title: str
    summary: str
    cuts: list[Cut]
    questions: list[StudentQuestion]


class StudentPracticeProblem(_Model):
    id: str
    kind: ProblemKind
    operation: Operation
    operands: list[FractionValue]
    input_type: InputType
    instruction: str  # textbook-style task line, e.g. "계산해 보세요."
    expression: str  # the formula with its blank, e.g. "2/5 × 3 = □"


class PracticeProblem(StudentPracticeProblem):
    """A code-made practice problem (no story). Students get it without answer and steps."""

    id: str = Field(pattern=r"^p[1-9][0-9]*$")
    operands: list[FractionValue] = Field(min_length=2, max_length=2)
    answer: FractionValue
    steps: list[SolutionStep] = Field(min_length=1)

    def to_student(self) -> StudentPracticeProblem:
        return StudentPracticeProblem.model_validate(self.model_dump(exclude={"answer", "steps"}))


# ---------------------------------------------------------------------------
# Grading, checks, generation (engine <-> backend interface)
# ---------------------------------------------------------------------------


class RawAnswer(_Model):
    """What the student typed, box by box, exactly as entered.

    Integer questions use `whole` only. Fraction questions may leave `num` and
    `den` empty to answer with a whole number.
    """

    whole: str = Field(default="", max_length=6)
    num: str = Field(default="", max_length=6)
    den: str = Field(default="", max_length=6)


class SpokenAnswer(_Model):
    """What the speech recognizer heard, and the answer boxes it reads as (None if no number)."""

    heard: str
    answer: RawAnswer | None


class GradeResult(_Model):
    result: GradeResultType
    rule: MisconceptionRuleId | None = None  # set only when result == misconception
    invalid_reason: InvalidReason | None = None  # set only when result == invalid


class CheckIssue(_Model):
    code: str  # stable snake_case id, e.g. "answer_mismatch"
    severity: CheckSeverity
    message: str
    path: str | None = None  # e.g. "questions[0].misconceptions[1]"


class CheckReport(_Model):
    issues: list[CheckIssue] = Field(default_factory=list)

    @computed_field
    @property
    def passed(self) -> bool:
        return not any(issue.severity == CheckSeverity.ERROR for issue in self.issues)


class GenerationSpec(_Model):
    episode_id: str = Field(pattern=ID_PATTERN)  # assigned by the backend
    unit: UnitId
    genre: GenreId
    question_count: int = Field(default=2, ge=1, le=3)
    notes: str | None = Field(default=None, max_length=600)  # free-text request from the admin
    seed: int | None = None  # fixes the generated numbers when set
    kinds: list[ProblemKind] | None = None  # problem kind per question; None = the unit's plan

    @model_validator(mode="after")
    def _kinds_fit(self) -> GenerationSpec:
        if self.kinds is not None and len(self.kinds) != self.question_count:
            raise ValueError(f"{len(self.kinds)} kinds given for {self.question_count} questions")
        return self


class LLMUsage(_Model):
    model: str
    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float | None = None  # None when no price is configured


class GenerationResult(_Model):
    episode: Episode | None  # None when generation failed before a valid episode existed
    report: CheckReport
    usage: LLMUsage
