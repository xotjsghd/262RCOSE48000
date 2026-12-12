"""Command line for the engine.

uv run python -m mathtoon_engine generate [--questions 2] [--notes "..."] [--seed 1]
uv run python -m mathtoon_engine compare --models claude-opus-5-5,gpt-6.1-sol --seeds 5
uv run python -m mathtoon_engine check ../content/sample_episode.json
uv run python -m mathtoon_engine grade ../content/sample_episode.json q1 --num 2 --den 5
uv run python -m mathtoon_engine problems --questions 3 --seed 1
uv run python -m mathtoon_engine export-schema
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import random
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

from pydantic import ValidationError

from mathtoon_engine import export_schema
from mathtoon_engine.checks import check_episode
from mathtoon_engine.expressions import expression
from mathtoon_engine.fraction import format_value
from mathtoon_engine.generate import generate_episode
from mathtoon_engine.grade import grade
from mathtoon_engine.llm import LLMConfigError, LLMSettings
from mathtoon_engine.rules import generate_problems
from mathtoon_engine.schema import (
    CheckReport,
    CheckSeverity,
    Episode,
    GenerationResult,
    GenerationSpec,
    GenreId,
    ProblemKind,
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


def _write_result(
    result: GenerationResult, out_dir: Path, episode_id: str
) -> tuple[Path | None, Path]:
    """Write `<id>.result.json` and, when there is one, the episode as `<id>.json`."""
    out_dir.mkdir(parents=True, exist_ok=True)
    result_path = out_dir / f"{episode_id}.result.json"
    result_path.write_text(
        json.dumps(result.model_dump(mode="json"), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    if result.episode is None:
        return None, result_path
    episode_path = out_dir / f"{episode_id}.json"
    episode_path.write_text(result.episode.model_dump_json(indent=2) + "\n", encoding="utf-8")
    return episode_path, result_path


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
        kinds=args.kinds,
    )
    result = generate_episode(spec)
    episode_path, result_path = _write_result(result, args.out, episode_id)
    if episode_path is not None:
        print(f"episode: {episode_path}")
    print(f"result:  {result_path}")
    usage = result.usage
    print(
        f"usage: {usage.model}, {usage.calls} calls, "
        f"{usage.input_tokens} in / {usage.output_tokens} out tokens, cost {usage.cost_usd}"
    )
    _print_report(result.report)
    return 0 if result.episode is not None and result.report.passed else 1


def _compare_one(settings: LLMSettings, spec: GenerationSpec, out_dir: Path) -> dict:
    started = time.monotonic()
    result = generate_episode(spec, settings=settings)
    seconds = time.monotonic() - started
    _write_result(result, out_dir, spec.episode_id)
    usage = result.usage
    return {
        "model": settings.model,
        "seed": spec.seed,
        "episode": result.episode is not None,
        "passed": result.episode is not None and result.report.passed,
        "first_try": result.report.passed and usage.calls == 2,
        "calls": usage.calls,
        "input_tokens": usage.input_tokens,
        "output_tokens": usage.output_tokens,
        "cost_usd": usage.cost_usd,
        "warnings": sum(i.severity == CheckSeverity.WARNING for i in result.report.issues),
        "seconds": round(seconds),
        "error": next(
            (i.message for i in result.report.issues if i.code == "generation_failed"), None
        ),
    }


def _summary_table(rows: list[dict], models: list[str]) -> str:
    lines = [
        "| model | passed | first try | avg calls | avg in / out tokens | avg cost | warnings "
        "| avg sec |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for model in models:
        mine = [r for r in rows if r["model"] == model]
        n = len(mine)
        costs = [r["cost_usd"] for r in mine if r["cost_usd"] is not None]

        def avg(key: str, runs: list[dict] = mine) -> float:
            return sum(r[key] for r in runs) / max(len(runs), 1)

        cost = f"{sum(costs) / len(costs):.4f}" if costs else "-"
        lines.append(
            f"| {model} | {sum(r['passed'] for r in mine)}/{n} | "
            f"{sum(r['first_try'] for r in mine)}/{n} | {avg('calls'):.1f} | "
            f"{avg('input_tokens'):.0f} / {avg('output_tokens'):.0f} | {cost} | "
            f"{sum(r['warnings'] for r in mine)} | {avg('seconds'):.0f} |"
        )
    errors = [f"- {r['model']} seed {r['seed']}: {r['error']}" for r in rows if r["error"]]
    if errors:
        lines += ["", "Failures:", *errors]
    return "\n".join(lines) + "\n"


def cmd_compare(args: argparse.Namespace) -> int:
    from dotenv import load_dotenv

    load_dotenv(REPO_ROOT / ".env")
    try:
        base = LLMSettings.from_env()
    except LLMConfigError as error:
        print(f"LLM settings: {error}")
        return 1
    if base.provider != "kllm":
        print("compare needs LLM_PROVIDER=kllm in .env")
        return 1

    models = [m.strip() for m in args.models.split(",") if m.strip()]
    out_dir: Path = args.out / f"compare-{datetime.now():%Y%m%d-%H%M%S}"
    jobs = []
    for model in models:
        settings = dataclasses.replace(base, model=model)
        for seed in range(1, args.seeds + 1):
            spec = GenerationSpec(
                episode_id=f"{model}-s{seed}",
                unit=args.unit,
                genre=args.genre,
                question_count=args.questions,
                notes=args.notes,
                seed=seed,
            )
            jobs.append((settings, spec))

    print(f"{len(jobs)} episodes ({len(models)} models x {args.seeds} seeds) → {out_dir}")
    rows = []
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        futures = [pool.submit(_compare_one, s, spec, out_dir) for s, spec in jobs]
        for future in as_completed(futures):
            row = future.result()
            rows.append(row)
            status = "passed" if row["passed"] else "FAILED"
            print(
                f"  {row['model']} seed {row['seed']}: {status}, {row['calls']} calls, "
                f"{row['seconds']}s"
            )

    rows.sort(key=lambda r: (models.index(r["model"]), r["seed"]))
    table = _summary_table(rows, models)
    (out_dir / "summary.md").write_text(table, encoding="utf-8")
    (out_dir / "summary.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print()
    print(table)
    return 0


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
    problems = generate_problems(args.unit, args.questions, rng, kinds=args.kinds)
    for index, problem in enumerate(problems, start=1):
        shown = expression(problem.operation, problem.operands)
        print(f"q{index} [{problem.kind}] {shown} → {format_value(problem.answer)}")
        for rule, wrong in problem.rule_answers.items():
            print(f"    {rule.value}: {format_value(wrong)}")
    return 0


def _kinds(text: str) -> list[ProblemKind]:
    return [ProblemKind(part.strip()) for part in text.split(",") if part.strip()]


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
        p.add_argument(
            "--kinds", type=_kinds, default=None, help="kind per question, e.g. mul_proper_nat,…"
        )

    p = sub.add_parser("generate", help="generate an episode with the configured LLM")
    add_unit_options(p)
    p.add_argument("--genre", type=GenreId, default=GenreId.DUNGEON_ADVENTURE)
    p.add_argument("--notes", default=None, help="free-text request, e.g. '보물 나누기 상황'")
    p.add_argument("--id", default=None, help="episode id (default: draft-<timestamp>)")
    p.add_argument("--out", type=Path, default=DEFAULT_OUTPUT_DIR)
    p.set_defaults(func=cmd_generate)

    p = sub.add_parser("compare", help="generate the same seeds with several KLLM models")
    p.add_argument("--models", required=True, help="comma-separated model IDs")
    p.add_argument("--seeds", type=int, default=5, help="seeds 1..N per model")
    p.add_argument("--unit", type=UnitId, default=UnitId.G5S1_FRAC_ADD_SUB)
    p.add_argument("--questions", type=int, default=2, choices=[1, 2, 3])
    p.add_argument("--genre", type=GenreId, default=GenreId.DUNGEON_ADVENTURE)
    p.add_argument("--notes", default=None)
    p.add_argument("--jobs", type=int, default=3, help="episodes generated at the same time")
    p.add_argument("--out", type=Path, default=DEFAULT_OUTPUT_DIR)
    p.set_defaults(func=cmd_compare)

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
