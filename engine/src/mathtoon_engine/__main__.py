"""Command line for the engine.

uv run python -m mathtoon_engine generate [--questions 2] [--notes "..."] [--seed 1]
uv run python -m mathtoon_engine check ../content/sample_episode.json
uv run python -m mathtoon_engine grade ../content/sample_episode.json q1 --num 2 --den 5
uv run python -m mathtoon_engine problems --questions 3 --seed 1
uv run python -m mathtoon_engine export-schema
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from datetime import datetime
from pathlib import Path

from pydantic import ValidationError

from mathtoon_engine import export_schema
from mathtoon_engine.checks import check_episode
from mathtoon_engine.fraction import format_value
from mathtoon_engine.generate import generate_episode
from mathtoon_engine.grade import grade
from mathtoon_engine.rules import generate_problems
from mathtoon_engine.schema import (
    CheckReport,
    Episode,
    GenerationSpec,
    GenreId,
    Operation,
    RawAnswer,
    UnitId,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_OUTPUT_DIR = REPO_ROOT / "engine" / "output"


def _print_report(report: CheckReport) -> None:
    if not report.issues:
        print("checks: passed, no issues")
        return
    print(f"checks: {'passed' if report.passed else 'FAILED'}")
    for issue in report.issues:
        print(f"  [{issue.severity.value}] {issue.code} at {issue.path}: {issue.message}")


def _load_episode(path: Path) -> Episode:
    return Episode.model_validate_json(path.read_text(encoding="utf-8"))


def cmd_generate(args: argparse.Namespace) -> int:
    from dotenv import load_dotenv

    load_dotenv(REPO_ROOT / ".env")
    episode_id = args.id or f"draft-{datetime.now():%Y%m%d-%H%M%S}"
    spec = GenerationSpec(
        episode_id=episode_id,
        unit=args.unit,
        genre=args.genre,
        question_count=args.questions,
        notes=args.notes,
        seed=args.seed,
    )
    result = generate_episode(spec)

    out_dir: Path = args.out
    out_dir.mkdir(parents=True, exist_ok=True)
    result_path = out_dir / f"{episode_id}.result.json"
    result_path.write_text(
        json.dumps(result.model_dump(mode="json"), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    if result.episode is not None:
        episode_path = out_dir / f"{episode_id}.json"
        episode_path.write_text(result.episode.model_dump_json(indent=2) + "\n", encoding="utf-8")
        print(f"episode: {episode_path}")
    print(f"result:  {result_path}")
    usage = result.usage
    print(
        f"usage: {usage.model}, {usage.calls} calls, "
        f"{usage.input_tokens} in / {usage.output_tokens} out tokens, cost {usage.cost_usd}"
    )
    _print_report(result.report)
    return 0 if result.episode is not None and result.report.passed else 1


def cmd_check(args: argparse.Namespace) -> int:
    try:
        episode = _load_episode(args.file)
    except ValidationError as error:
        print(f"schema: FAILED\n{error}")
        return 1
    print("schema: passed")
    report = check_episode(episode)
    _print_report(report)
    return 0 if report.passed else 1


def cmd_grade(args: argparse.Namespace) -> int:
    question = _load_episode(args.file).question(args.question)
    raw = RawAnswer(whole=args.whole, num=args.num, den=args.den)
    print(grade(question, raw).model_dump_json(exclude_none=True))
    return 0


def cmd_problems(args: argparse.Namespace) -> int:
    rng = random.Random(args.seed)
    for index, problem in enumerate(generate_problems(args.unit, args.questions, rng), start=1):
        a, b = (format_value(o) for o in problem.operands)
        sign = "+" if problem.operation == Operation.ADD else "−"
        print(f"q{index} [{problem.kind}] {a} {sign} {b} = {format_value(problem.answer)}")
        for rule, wrong in problem.rule_answers.items():
            print(f"    {rule.value}: {format_value(wrong)}")
    return 0


def cmd_export_schema(args: argparse.Namespace) -> int:
    export_schema.main()
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m mathtoon_engine")
    sub = parser.add_subparsers(dest="command", required=True)

    def add_unit_options(p: argparse.ArgumentParser) -> None:
        p.add_argument("--unit", type=UnitId, default=UnitId.G5S1_FRAC_ADD_SUB)
        p.add_argument("--questions", type=int, default=2, choices=[1, 2, 3])
        p.add_argument("--seed", type=int, default=None)

    p = sub.add_parser("generate", help="generate an episode with the configured LLM")
    add_unit_options(p)
    p.add_argument("--genre", type=GenreId, default=GenreId.DUNGEON_ADVENTURE)
    p.add_argument("--notes", default=None, help="free-text request, e.g. '보물 나누기 상황'")
    p.add_argument("--id", default=None, help="episode id (default: draft-<timestamp>)")
    p.add_argument("--out", type=Path, default=DEFAULT_OUTPUT_DIR)
    p.set_defaults(func=cmd_generate)

    p = sub.add_parser("check", help="validate an episode JSON and run the checks")
    p.add_argument("file", type=Path)
    p.set_defaults(func=cmd_check)

    p = sub.add_parser("grade", help="grade one input against a question")
    p.add_argument("file", type=Path)
    p.add_argument("question")
    p.add_argument("--whole", default="")
    p.add_argument("--num", default="")
    p.add_argument("--den", default="")
    p.set_defaults(func=cmd_grade)

    p = sub.add_parser("problems", help="preview generated problems and wrong answers")
    add_unit_options(p)
    p.set_defaults(func=cmd_problems)

    p = sub.add_parser("export-schema", help="rebuild docs/schema and the student sample")
    p.set_defaults(func=cmd_export_schema)
    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
