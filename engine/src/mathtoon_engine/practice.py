"""Practice lessons: short sets of code-made problems with no story (no LLM involved)."""

from __future__ import annotations

import random
from collections.abc import Sequence

from mathtoon_engine.expressions import expression, instruction
from mathtoon_engine.rules import Problem, generate_problem, input_type_for
from mathtoon_engine.schema import PracticeProblem, ProblemKind
from mathtoon_engine.steps import solution_steps

MAX_REDRAWS = 200


def practice_problems(
    kinds: Sequence[ProblemKind], count: int, rng: random.Random
) -> list[Problem]:
    """`count` problems cycling through `kinds` in order, no two alike."""
    if not kinds or count < 1:
        raise ValueError("a practice set needs at least one kind and one problem")
    problems: list[Problem] = []
    seen: set[tuple[object, ...]] = set()
    for index in range(count):
        kind = kinds[index % len(kinds)]
        for _ in range(MAX_REDRAWS):
            problem = generate_problem(kind, rng)
            key = (problem.operation, *((v.whole, v.num, v.den) for v in problem.operands))
            if key not in seen:
                break
        else:
            raise RuntimeError(f"ran out of distinct {kind} problems")
        seen.add(key)
        problems.append(problem)
    return problems


def make_practice(
    kinds: Sequence[ProblemKind], count: int, rng: random.Random
) -> list[PracticeProblem]:
    """A practice set ready to store: ids p1..pN, task text, answer and worked steps."""
    return [
        PracticeProblem(
            id=f"p{index}",
            kind=problem.kind,
            operation=problem.operation,
            operands=list(problem.operands),
            input_type=input_type_for(problem.operation),
            instruction=instruction(problem.operation),
            expression=expression(problem.operation, problem.operands),
            answer=problem.answer,
            steps=solution_steps(problem.operation, problem.operands),
        )
        for index, problem in enumerate(practice_problems(kinds, count, rng), start=1)
    ]
