"""Write generated contract files.

- docs/schema/*.schema.json: JSON Schema for the episode, so the frontend can generate
  TypeScript types before the backend's OpenAPI is available.
- content/sample_episode.student.json: the sample episode as students receive it.

    uv run python -m mathtoon_engine.export_schema
"""

import json
from pathlib import Path

from pydantic import BaseModel

from mathtoon_engine.path import LearningPath
from mathtoon_engine.schema import Episode, StudentEpisode

REPO_ROOT = Path(__file__).resolve().parents[3]
SAMPLE_PATH = REPO_ROOT / "content" / "sample_episode.json"

SCHEMAS: dict[str, type[BaseModel]] = {
    "docs/schema/episode.schema.json": Episode,
    "docs/schema/student_episode.schema.json": StudentEpisode,
    "docs/schema/path.schema.json": LearningPath,
}
STUDENT_SAMPLE = "content/sample_episode.student.json"


def _to_json(data: object) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def render() -> dict[str, str]:
    """Generated files keyed by path relative to the repo root."""
    files = {path: _to_json(model.model_json_schema()) for path, model in SCHEMAS.items()}
    sample = Episode.model_validate_json(SAMPLE_PATH.read_text(encoding="utf-8"))
    files[STUDENT_SAMPLE] = _to_json(sample.to_student().model_dump(mode="json"))
    return files


def main() -> None:
    for relative, text in render().items():
        path = REPO_ROOT / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
        print(f"wrote {relative}")


if __name__ == "__main__":
    main()
