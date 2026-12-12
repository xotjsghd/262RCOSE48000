"""Demo episodes in content/episodes/ are loaded as published, so they must be clean."""

import pytest
from conftest import REPO_ROOT

from mathtoon_engine.checks import check_episode
from mathtoon_engine.schema import Episode, GenreId, UnitId, episode_id_prefix

EPISODES_DIR = REPO_ROOT / "content" / "episodes"


def _paths():
    return sorted(EPISODES_DIR.glob("*.json"))


def _load(path) -> Episode:
    return Episode.model_validate_json(path.read_text(encoding="utf-8"))


def test_every_genre_has_a_demo_episode():
    assert {_load(path).genre for path in _paths()} == set(GenreId)


@pytest.mark.parametrize("path", _paths(), ids=lambda path: path.stem)
def test_demo_episode_is_ready_to_publish(path):
    episode = _load(path)
    assert path.stem == episode.id
    assert episode.id.startswith(episode_id_prefix(episode.unit, episode.genre))
    assert check_episode(episode).issues == []


@pytest.mark.parametrize(
    ("unit", "genre", "prefix"),
    [
        (UnitId.G5S1_FRAC_ADD_SUB, GenreId.DUNGEON_ADVENTURE, "g5s1-dungeon-"),
        (UnitId.G5S1_FRAC_ADD_SUB, GenreId.MAGIC_SHOP, "g5s1-shop-"),
        (UnitId.G5S1_FRAC_ADD_SUB, GenreId.SCHOOL_MISCHIEF, "g5s1-school-"),
        (UnitId.G5S1_FRAC_EQUIV, GenreId.MAGIC_SHOP, "g5s1-equiv-"),
        (UnitId.G5S2_FRAC_MUL, GenreId.DUNGEON_ADVENTURE, "g5s2-mul-"),
        (UnitId.G6S1_FRAC_DIV, GenreId.SCHOOL_MISCHIEF, "g6s1-div-"),
    ],
)
def test_episode_id_prefix(unit, genre, prefix):
    assert episode_id_prefix(unit, genre) == prefix
