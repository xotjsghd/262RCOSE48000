import json
from pathlib import Path

import pytest

from mathtoon_engine.schema import Episode

REPO_ROOT = Path(__file__).resolve().parents[2]
SAMPLE_PATH = REPO_ROOT / "content" / "sample_episode.json"


@pytest.fixture
def sample_data() -> dict:
    return json.loads(SAMPLE_PATH.read_text(encoding="utf-8"))


@pytest.fixture
def sample(sample_data) -> Episode:
    return Episode.model_validate(sample_data)
