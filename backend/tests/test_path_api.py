"""Duolingo-style path: GET /path, practice lessons, rewards, progress, spoken answers."""

from datetime import UTC, datetime

import pytest
from mathtoon_engine import Episode
from sqlalchemy import select

from mathtoon_backend.models import PracticeAttempt, PracticeSession

BASE = "/api/v1"


def boxes(value: dict) -> dict:
    return {
        "whole": str(value["whole"]) if value["whole"] else "",
        "num": str(value["num"]) if value["num"] else "",
        "den": str(value["den"]) if value["num"] else "",
    }


def play_story(client, headers, app, episode_id, wrong_first=False):
    play = client.post(f"{BASE}/episodes/{episode_id}/plays", headers=headers["student"])
    assert play.status_code == 201, play.text
    play_id = play.json()["play_id"]
    with app.state.db.transaction() as session:
        from mathtoon_backend.models import EpisodeRow

        episode = Episode.model_validate(session.get(EpisodeRow, episode_id).content)
    for index, question in enumerate(episode.questions):
        url = f"{BASE}/plays/{play_id}/questions/{question.id}/attempts"
        if wrong_first and index == 0:
            wrong = {"whole": "99", "num": "", "den": ""}
            assert (
                client.post(url, headers=headers["student"], json={"input": wrong}).json()["next"]
                == "retry"
            )
        right = boxes(question.answer.model_dump())
        response = client.post(url, headers=headers["student"], json={"input": right})
        assert response.json()["result"] == "correct", response.text
    done = client.post(f"{BASE}/plays/{play_id}/complete", headers=headers["student"])
    assert done.status_code == 200, done.text
    return done.json()


def start_practice(client, headers, lesson_id):
    response = client.post(f"{BASE}/lessons/{lesson_id}/practice", headers=headers["student"])
    return response


def practice_answers(app, practice_id) -> dict[str, dict]:
    with app.state.db.transaction() as session:
        row = session.get(PracticeSession, practice_id)
        return {p["id"]: p["answer"] for p in row.problems}


def submit(client, headers, practice_id, problem_id, raw):
    return client.post(
        f"{BASE}/practice/{practice_id}/problems/{problem_id}/attempts",
        headers=headers["student"],
        json={"input": raw},
    )


def finish_practice(client, headers, app, lesson_id, wrong_first=()):
    started = start_practice(client, headers, lesson_id)
    assert started.status_code == 201, started.text
    practice_id = started.json()["practice_id"]
    answers = practice_answers(app, practice_id)
    for problem_id in wrong_first:
        submit(client, headers, practice_id, problem_id, {"whole": "999"})
    for problem_id, answer in answers.items():
        assert submit(client, headers, practice_id, problem_id, boxes(answer)).status_code == 200
    done = client.post(f"{BASE}/practice/{practice_id}/complete", headers=headers["student"])
    assert done.status_code == 200, done.text
    return done.json()


def get_path(client, headers):
    response = client.get(f"{BASE}/path", headers=headers["student"])
    assert response.status_code == 200, response.text
    return response.json()


def states(path_view) -> dict[str, str]:
    lessons = [lesson for unit in path_view["units"] for lesson in unit["lessons"]]
    return {lesson["id"]: lesson["state"] for lesson in lessons}


# --- path ---------------------------------------------------------------------------


def test_new_student_sees_four_units_with_first_lessons_open(client, headers):
    view = get_path(client, headers)
    assert [unit["id"] for unit in view["units"]] == [
        "g5s1_frac_equiv",
        "g5s1_frac_add_sub",
        "g5s2_frac_mul",
        "g6s1_frac_div",
    ]
    for unit in view["units"]:
        assert [lesson["state"] for lesson in unit["lessons"]] == ["open"] + ["locked"] * 4
        assert unit["star_piece"] is False and unit["label"].endswith(unit["title"])
    story = view["units"][1]["lessons"][0]
    assert story["episode_id"] == "g5s1-dungeon-001" and story["title"].startswith("조각의 미궁")
    assert view["continue_lesson_id"] == "equiv-1"
    assert view["coming_soon"][0] == {"grade": 5, "title": "소수의 곱셈"}
    assert view["progress"] == {
        "xp_total": 0,
        "xp_today": 0,
        "daily_goal_xp": 30,
        "streak_days": 0,
        "star_pieces": 0,
    }


def test_path_needs_a_student(client, headers):
    assert client.get(f"{BASE}/path").status_code == 401
    assert client.get(f"{BASE}/path", headers=headers["admin"]).status_code == 403


# --- story lessons ----------------------------------------------------------------


def test_finishing_a_story_lesson_rewards_xp_and_opens_the_next(client, headers, app):
    done = play_story(client, headers, app, "g5s1-dungeon-001")
    reward = done["reward"]
    assert reward["lesson_id"] == "addsub-1" and reward["perfect"] is True
    assert reward["xp_earned"] == 15 and reward["star_piece"] is False
    assert reward["progress"]["xp_total"] == 15 and reward["progress"]["streak_days"] == 1
    view = get_path(client, headers)
    assert states(view)["addsub-1"] == "done" and states(view)["addsub-2"] == "open"
    assert view["continue_lesson_id"] == "addsub-2"


def test_a_wrong_first_answer_loses_the_bonus(client, headers, app):
    reward = play_story(client, headers, app, "g5s1-dungeon-001", wrong_first=True)["reward"]
    assert reward["perfect"] is False and reward["xp_earned"] == 10


def test_completing_a_play_twice_rewards_once(client, headers, app):
    first = play_story(client, headers, app, "g5s1-dungeon-001")
    with app.state.db.transaction() as session:
        from mathtoon_backend.models import Play

        play_id = session.scalars(select(Play.id)).first()
    again = client.post(f"{BASE}/plays/{play_id}/complete", headers=headers["student"]).json()
    assert again["reward"] == first["reward"]
    assert get_path(client, headers)["progress"]["xp_total"] == 15


def test_a_comic_outside_the_path_gives_no_lesson_reward(client, headers, app):
    assert play_story(client, headers, app, "g5s1-shop-001")["reward"] is None


def test_a_locked_story_lesson_cannot_be_played(client, headers):
    response = client.post(f"{BASE}/episodes/g5s1-dungeon-002/plays", headers=headers["student"])
    assert response.status_code == 409 and response.json()["error"]["code"] == "lesson_locked"


def test_story_lessons_play_once_open_and_replay_when_done(client, headers, app):
    play_story(client, headers, app, "g5s1-dungeon-001")
    finish_practice(client, headers, app, "addsub-2")
    finish_practice(client, headers, app, "addsub-3")
    assert play_story(client, headers, app, "g5s1-dungeon-002")["reward"]["lesson_id"] == "addsub-4"
    assert play_story(client, headers, app, "g5s1-dungeon-001")["reward"]["lesson_id"] == "addsub-1"


# --- practice lessons -------------------------------------------------------------


def practice_rows(app, practice_id):
    with app.state.db.transaction() as session:
        attempts = session.scalars(
            select(PracticeAttempt).where(PracticeAttempt.practice_id == practice_id)
        ).all()
        return session.get(PracticeSession, practice_id), list(attempts)


def test_leaving_a_practice_deletes_it(client, headers, app):
    play_story(client, headers, app, "g5s1-dungeon-001")
    practice_id = start_practice(client, headers, "addsub-2").json()["practice_id"]
    submit(client, headers, practice_id, "p1", {"whole": "999"})
    left = client.delete(f"{BASE}/practice/{practice_id}", headers=headers["student"])
    assert left.status_code == 204
    assert practice_rows(app, practice_id) == (None, [])
    assert submit(client, headers, practice_id, "p1", {"whole": "1"}).status_code == 404
    view = get_path(client, headers)
    assert view["progress"]["xp_total"] == 15 and states(view)["addsub-2"] == "open"


def test_a_finished_practice_stays(client, headers, app):
    play_story(client, headers, app, "g5s1-dungeon-001")
    done = finish_practice(client, headers, app, "addsub-2")
    response = client.delete(f"{BASE}/practice/{done['practice_id']}", headers=headers["student"])
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "practice_completed"
    assert client.delete(f"{BASE}/practice/nope", headers=headers["student"]).status_code == 404
    as_admin = client.delete(f"{BASE}/practice/{done['practice_id']}", headers=headers["admin"])
    assert as_admin.status_code == 403


def test_starting_a_practice_clears_unfinished_ones(client, headers, app):
    play_story(client, headers, app, "g5s1-dungeon-001")
    finish_practice(client, headers, app, "addsub-2")  # finished runs are kept
    old = start_practice(client, headers, "addsub-2").json()["practice_id"]
    submit(client, headers, old, "p1", {"whole": "999"})
    new = start_practice(client, headers, "addsub-3").json()["practice_id"]
    assert practice_rows(app, old) == (None, [])
    assert practice_rows(app, new)[0] is not None
    with app.state.db.transaction() as session:
        kept = session.scalars(select(PracticeSession)).all()
        assert len(kept) == 2 and sum(row.completed_at is not None for row in kept) == 1


def test_locked_practice_cannot_start(client, headers):
    response = start_practice(client, headers, "addsub-2")
    assert response.status_code == 409 and response.json()["error"]["code"] == "lesson_locked"
    assert start_practice(client, headers, "addsub-1").status_code == 409  # a story lesson
    assert start_practice(client, headers, "nope-9").status_code == 404


def test_practice_problems_hide_answers(client, headers, app):
    play_story(client, headers, app, "g5s1-dungeon-001")
    started = start_practice(client, headers, "addsub-2").json()
    assert started["lesson_id"] == "addsub-2" and len(started["problems"]) == 5
    first = started["problems"][0]
    assert first["expression"].endswith("= □") and first["instruction"] == "계산해 보세요."
    assert "answer" not in first and "steps" not in first


def test_practice_wrong_answer_shows_steps_and_comes_back(client, headers, app):
    play_story(client, headers, app, "g5s1-dungeon-001")
    practice_id = start_practice(client, headers, "addsub-2").json()["practice_id"]
    answers = practice_answers(app, practice_id)

    wrong = submit(client, headers, practice_id, "p1", {"whole": "999"}).json()
    assert wrong["result"] == "generic" and wrong["next"] == "retry_later"
    assert wrong["answer"] == answers["p1"] and wrong["steps"][-1]["text"].startswith(
        ("답은", "정리하면")
    )
    invalid = submit(client, headers, practice_id, "p1", {"num": "1"}).json()
    assert invalid["result"] == "invalid" and invalid["next"] is None

    early = client.post(f"{BASE}/practice/{practice_id}/complete", headers=headers["student"])
    assert early.status_code == 409 and early.json()["error"]["code"] == "problems_unresolved"

    for problem_id, answer in answers.items():
        result = submit(client, headers, practice_id, problem_id, boxes(answer)).json()
        assert result["result"] == "correct" and result["next"] == "continue"
    again = submit(client, headers, practice_id, "p1", boxes(answers["p1"]))
    assert again.status_code == 409

    done = client.post(f"{BASE}/practice/{practice_id}/complete", headers=headers["student"]).json()
    assert done["correct_first"] == 4 and done["total"] == 5
    assert done["reward"]["xp_earned"] == 10 and done["reward"]["perfect"] is False
    assert states(get_path(client, headers))["addsub-3"] == "open"


def test_second_wrong_answer_moves_on(client, headers, app):
    play_story(client, headers, app, "g5s1-dungeon-001")
    practice_id = start_practice(client, headers, "addsub-2").json()["practice_id"]
    submit(client, headers, practice_id, "p2", {"whole": "999"})
    second = submit(client, headers, practice_id, "p2", {"whole": "998"}).json()
    assert second["attempt_no"] == 2 and second["next"] == "continue"
    assert submit(client, headers, practice_id, "p2", {"whole": "1"}).status_code == 409


def test_finishing_a_unit_earns_a_star_piece(client, headers, app):
    play_story(client, headers, app, "g5s1-dungeon-001")
    finish_practice(client, headers, app, "addsub-2")
    finish_practice(client, headers, app, "addsub-3")
    play_story(client, headers, app, "g5s1-dungeon-002")
    challenge = start_practice(client, headers, "addsub-5")
    assert len(challenge.json()["problems"]) == 10
    done = finish_practice(client, headers, app, "addsub-5")
    assert done["reward"]["star_piece"] is True
    assert done["reward"]["progress"]["star_pieces"] == 1
    assert done["reward"]["progress"]["xp_total"] == 5 * 15
    view = get_path(client, headers)
    assert view["units"][1]["star_piece"] is True
    # replaying a finished lesson still gives XP, but no second star piece
    again = finish_practice(client, headers, app, "addsub-5")
    assert again["reward"]["star_piece"] is False
    assert again["reward"]["progress"]["star_pieces"] == 1


def test_streak_and_daily_xp_follow_korean_days(client, headers, app):
    moments = iter(
        [
            datetime(2026, 12, 6, 14, 0, tzinfo=UTC),  # 12-06 23:00 KST
            datetime(2026, 12, 6, 16, 0, tzinfo=UTC),  # 12-07 01:00 KST
        ]
    )
    app.state.clock = lambda: current[0]
    current = [next(moments)]
    play_story(client, headers, app, "g5s1-dungeon-001")
    current[0] = next(moments)
    finish_practice(client, headers, app, "addsub-2")
    progress = client.get(f"{BASE}/me/progress", headers=headers["student"]).json()
    assert progress["streak_days"] == 2 and progress["xp_today"] == 15
    assert progress["xp_total"] == 30 and progress["daily_goal_xp"] == 30
    assert progress["completed_episodes"][0]["episode_id"] == "g5s1-dungeon-001"


# --- speech -----------------------------------------------------------------------


@pytest.mark.parametrize("role", ["student", "admin"])
def test_speech_parse(client, headers, role):
    response = client.post(
        f"{BASE}/speech/parse",
        headers=headers[role],
        json={"texts": ["음 일과 육분의 일이요", "1과 6분의 1"], "input_type": "fraction"},
    )
    assert response.status_code == 200, response.text
    assert response.json() == {
        "heard": "음 일과 육분의 일이요",
        "answer": {"whole": "1", "num": "1", "den": "6"},
    }


def test_speech_parse_without_a_number(client, headers):
    response = client.post(
        f"{BASE}/speech/parse",
        headers=headers["student"],
        json={"texts": ["모르겠어요"], "input_type": "integer"},
    )
    assert response.json() == {"heard": "모르겠어요", "answer": None}
    too_many = {"texts": ["1"] * 11, "input_type": "integer"}
    response = client.post(f"{BASE}/speech/parse", headers=headers["student"], json=too_many)
    assert response.status_code == 422


# --- admin generation for new units --------------------------------------------------


@pytest.mark.parametrize(
    ("unit", "genre", "kinds", "prefix"),
    [
        ("g5s1_frac_equiv", "magic_shop", ["common_den", "compare"], "g5s1-equiv-"),
        ("g5s2_frac_mul", "school_mischief", None, "g5s2-mul-"),
        ("g6s1_frac_div", "dungeon_adventure", ["div_nat_nat", "div_mixed_nat"], "g6s1-div-"),
        ("g5s1_frac_add_sub", "magic_shop", None, "g5s1-shop-"),
    ],
)
def test_generation_for_each_unit(client, headers, unit, genre, kinds, prefix):
    body = {"unit": unit, "genre": genre, "question_count": 2, "kinds": kinds}
    response = client.post(f"{BASE}/admin/generation-jobs", headers=headers["admin"], json=body)
    assert response.status_code == 202, response.text
    episode_id = response.json()["episode_id"]
    assert episode_id.startswith(prefix)
    detail = client.get(f"{BASE}/admin/episodes/{episode_id}", headers=headers["admin"]).json()
    assert detail["status"] == "in_review", detail
    if kinds:
        operations = [q["operation"] for q in detail["episode"]["questions"]]
        assert len(operations) == 2


def test_generation_kinds_must_fit_the_unit(client, headers):
    body = {"unit": "g5s2_frac_mul", "genre": "school_mischief", "kinds": ["add_proper", "compare"]}
    response = client.post(f"{BASE}/admin/generation-jobs", headers=headers["admin"], json=body)
    assert response.status_code == 422
    body = {"unit": "g5s2_frac_mul", "genre": "school_mischief", "kinds": ["mul_proper_nat"]}
    response = client.post(f"{BASE}/admin/generation-jobs", headers=headers["admin"], json=body)
    assert response.status_code == 422
