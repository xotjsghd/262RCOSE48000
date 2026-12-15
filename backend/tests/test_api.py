from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import jwt
import pytest
from fastapi.testclient import TestClient
from mathtoon_engine import CheckReport, GenerationResult
from mathtoon_engine.schema import CheckIssue, LLMUsage
from sqlalchemy import func, select

from mathtoon_backend import jobs
from mathtoon_backend.app import create_app
from mathtoon_backend.auth import issue_token, passwords
from mathtoon_backend.models import Attempt, EpisodeRow, GenerationJob, Play, UsageRow, User
from mathtoon_backend.seed import seed

BASE = "/api/v1"
EID = "g5s1-dungeon-001"
GENERATION = {"unit": "g5s1_frac_add_sub", "genre": "dungeon_adventure"}


def start(client, headers):
    response = client.post(f"{BASE}/episodes/{EID}/plays", headers=headers["student"])
    assert response.status_code == 201, response.text
    return response.json()["play_id"]


def answer(client, headers, play, qid="q1", **raw):
    return client.post(
        f"{BASE}/plays/{play}/questions/{qid}/attempts",
        headers=headers["student"],
        json={"input": raw},
    )


def generate(client, headers):
    response = client.post(
        f"{BASE}/admin/generation-jobs", headers=headers["admin"], json=GENERATION
    )
    assert response.status_code == 202, response.text
    return response.json()


def test_login_permissions_and_errors(client, headers):
    response = client.post(
        f"{BASE}/auth/login",
        json={
            "username": "demo_student",
            "password": "student-test-password",
        },
    )
    assert response.status_code == 200
    auth = {"Authorization": "Bearer " + response.json()["access_token"]}
    assert client.get(f"{BASE}/catalog").status_code == 401
    student_catalog = client.get(f"{BASE}/catalog", headers=auth)
    admin_catalog = client.get(f"{BASE}/catalog", headers=headers["admin"])
    assert student_catalog.status_code == admin_catalog.status_code == 200
    assert student_catalog.json() == admin_catalog.json()
    assert {genre["id"] for genre in admin_catalog.json()["genres"]} == {
        "dungeon_adventure",
        "magic_shop",
        "school_mischief",
    }
    for username in ("demo_student", "missing"):
        response = client.post(
            f"{BASE}/auth/login",
            json={
                "username": username,
                "password": "wrong",
            },
        )
        assert response.status_code == 401
        assert response.json()["error"]["code"] == "unauthorized"
    assert client.get(f"{BASE}/episodes").status_code == 401
    assert client.get(f"{BASE}/episodes", headers=headers["admin"]).status_code == 403
    assert client.get(f"{BASE}/admin/episodes", headers=headers["student"]).status_code == 403
    assert client.get(f"{BASE}/unknown").json()["error"]["code"] == "not_found"
    response = client.post(f"{BASE}/auth/login", json={"password": "private"})
    assert response.status_code == 422
    assert "private" not in response.text
    response = client.post(
        f"{BASE}/auth/login",
        content="{",
        headers={
            "Content-Type": "application/json",
        },
    )
    assert response.status_code == 400


def test_expired_and_forged_tokens(client, settings):
    expired = jwt.encode(
        {
            "sub": "someone",
            "iss": "mathtoon",
            "aud": "mathtoon-api",
            "iat": datetime.now(UTC) - timedelta(hours=2),
            "exp": datetime.now(UTC) - timedelta(hours=1),
        },
        settings.auth_secret,
        algorithm="HS256",
    )
    for token in (expired, "invalid.token", issue_token("missing-user", settings)):
        response = client.get(f"{BASE}/episodes", headers={"Authorization": "Bearer " + token})
        assert response.status_code == 401


def test_student_projection_and_catalog(client, headers):
    response = client.get(f"{BASE}/episodes/{EID}", headers=headers["student"])
    assert response.status_code == 200
    episode = response.json()["episode"]
    assert "meta" not in episode
    for question in episode["questions"]:
        assert "answer" not in question
        assert all("value" not in m for m in question["misconceptions"])
    catalog = client.get(f"{BASE}/catalog", headers=headers["student"]).json()
    assert GENERATION["unit"] in [unit["id"] for unit in catalog["units"]]
    listed = client.get(f"{BASE}/episodes", params=GENERATION, headers=headers["student"]).json()
    sample = next(episode for episode in listed if episode["id"] == EID)
    assert sample["completed"] is False


def test_correct_complete_progress_and_persistence(client, headers, app, settings):
    play = start(client, headers)
    response = client.post(f"{BASE}/plays/{play}/complete", headers=headers["student"])
    assert response.json()["error"]["code"] == "questions_unresolved"
    response = answer(client, headers, play, num="10", den="12")
    assert response.status_code == 200
    assert response.json()["next"] == "continue"
    assert response.json()["answer"] == {"whole": 0, "num": 5, "den": 6}
    assert answer(client, headers, play).json()["error"]["code"] == "question_already_resolved"
    assert (
        answer(client, headers, play, "q2", whole=" 1 ", num="1", den="2").json()["next"]
        == "continue"
    )
    completed = client.post(f"{BASE}/plays/{play}/complete", headers=headers["student"])
    assert completed.status_code == 200
    assert client.post(f"{BASE}/plays/{play}/complete", headers=headers["student"]).json() == (
        completed.json()
    )
    assert answer(client, headers, play).json()["error"]["code"] == "play_completed"
    with app.state.db.transaction() as session:
        saved = list(session.scalars(select(Attempt).order_by(Attempt.created_at)))
        assert len(saved) == 2
        assert saved[1].raw_input["whole"] == " 1 "
        assert session.get(Play, play).completed_at
    # A new application/connection reads the on-disk records, not an in-memory fake.
    with TestClient(create_app(settings)) as restarted:
        progress = restarted.get(f"{BASE}/me/progress", headers=headers["student"]).json()
        assert progress["completed_episodes"][0]["episode_id"] == EID
        assert restarted.get(f"{BASE}/episodes", headers=headers["student"]).json()[0]["completed"]


def test_misconception_retry_and_restart(client, headers):
    play = start(client, headers)
    wrong = answer(client, headers, play, num="2", den="5").json()
    assert wrong == {
        "result": "misconception",
        "rule": "frac.combine_num_den",
        "invalid_reason": None,
        "attempt_no": 1,
        "next": "retry",
        "answer": None,
    }
    correct = answer(client, headers, play, num="5", den="6").json()
    assert correct["attempt_no"] == 2
    assert correct["next"] == "continue"
    new_play = start(client, headers)
    assert new_play != play
    assert answer(client, headers, new_play, num="5", den="6").json()["attempt_no"] == 1


def test_generic_twice_explanation(client, headers):
    play = start(client, headers)
    first = answer(client, headers, play, whole="99").json()
    second = answer(client, headers, play, whole="99").json()
    assert first["result"] == second["result"] == "generic"
    assert first["next"] == "retry"
    assert second["next"] == "explanation"
    assert second["answer"]["num"] == 5
    assert answer(client, headers, play, num="5", den="6").status_code == 409


@pytest.mark.parametrize(
    "raw,reason",
    [
        ({}, "empty"),
        ({"num": "1"}, "incomplete"),
        ({"num": "1", "den": "0"}, "zero_denominator"),
        ({"whole": "abc"}, "not_a_number"),
    ],
)
def test_invalid_not_counted_or_stored(client, headers, app, raw, reason):
    play = start(client, headers)
    assert answer(client, headers, play, whole="99").json()["attempt_no"] == 1
    invalid = answer(client, headers, play, **raw).json()
    assert invalid["result"] == "invalid"
    assert invalid["invalid_reason"] == reason
    assert invalid["attempt_no"] == 1 and invalid["next"] is None
    with app.state.db.transaction() as session:
        assert session.scalar(select(func.count()).select_from(Attempt)) == 1
    assert answer(client, headers, play, num="5", den="6").json()["next"] == "continue"


def test_play_ownership_and_unknown_resources(client, headers, app, settings):
    play = start(client, headers)
    with app.state.db.transaction(write=True) as session:
        other = User(username="other", role="student", password_hash=passwords.hash("test"))
        session.add(other)
        session.flush()
        other_headers = {"student": {"Authorization": "Bearer " + issue_token(other.id, settings)}}
    assert answer(client, other_headers, play, num="5", den="6").status_code == 403
    assert (
        client.post(f"{BASE}/plays/{play}/complete", headers=other_headers["student"]).status_code
        == 403
    )
    assert answer(client, headers, "missing").status_code == 404
    assert answer(client, headers, play, "missing").status_code == 404
    assert client.get(f"{BASE}/episodes/missing", headers=headers["student"]).status_code == 404


@pytest.mark.parametrize(
    ("genre", "prefix"),
    [
        ("dungeon_adventure", "g5s1-dungeon-"),
        ("magic_shop", "g5s1-shop-"),
        ("school_mischief", "g5s1-school-"),
    ],
)
def test_generated_id_matches_genre(client, headers, genre, prefix):
    response = client.post(
        f"{BASE}/admin/generation-jobs",
        headers=headers["admin"],
        json={**GENERATION, "genre": genre},
    )
    assert response.status_code == 202, response.text
    assert response.json()["episode_id"].startswith(prefix)


def test_generation_review_publish_and_edit(client, headers):
    job = generate(client, headers)
    eid = job["episode_id"]
    admin_url = f"{BASE}/admin/episodes/{eid}"
    polled = client.get(f"{BASE}/admin/generation-jobs/{job['job_id']}", headers=headers["admin"])
    assert polled.status_code == 200, polled.text
    assert polled.json()["status"] == "succeeded"
    assert polled.json()["usage"]["calls"] == 2
    assert client.get(f"{BASE}/episodes/{eid}", headers=headers["student"]).status_code == 404
    detail = client.get(admin_url, headers=headers["admin"])
    assert detail.status_code == 200, detail.text
    assert detail.json()["check_report"]["passed"]
    assert detail.json()["status"] == "in_review"
    published = client.post(admin_url + "/publish", headers=headers["admin"])
    assert published.status_code == 200, published.text
    assert client.get(f"{BASE}/episodes/{eid}", headers=headers["student"]).status_code == 200
    assert any(
        row["id"] == eid
        for row in client.get(f"{BASE}/episodes", headers=headers["student"]).json()
    )
    assert client.post(admin_url + "/publish", headers=headers["admin"]).status_code == 409
    assert client.post(admin_url + "/reject", headers=headers["admin"]).status_code == 409
    edited = client.put(
        admin_url, headers=headers["admin"], json={"episode": detail.json()["episode"]}
    )
    assert edited.status_code == 200, edited.text
    assert edited.json()["version"] == 2
    assert edited.json()["status"] == "in_review"
    assert client.get(f"{BASE}/episodes/{eid}", headers=headers["student"]).status_code == 404
    assert (
        client.post(admin_url + "/reject", headers=headers["admin"]).json()["status"] == "rejected"
    )
    assert client.post(admin_url + "/reject", headers=headers["admin"]).status_code == 409


def test_edit_checks_and_snapshot_grading(client, headers):
    play = start(client, headers)
    url = f"{BASE}/admin/episodes/{EID}"
    episode = client.get(url, headers=headers["admin"]).json()["episode"]
    episode["questions"][0]["answer"]["num"] = 4
    updated = client.put(url, headers=headers["admin"], json={"episode": episode})
    assert updated.status_code == 200, updated.text
    assert updated.json()["status"] == "check_failed"
    assert client.post(url + "/publish", headers=headers["admin"]).status_code == 409
    # Existing plays retain the original published answer, even while the episode is hidden.
    assert answer(client, headers, play, num="5", den="6").json()["result"] == "correct"
    episode["id"] = "different"
    assert client.put(url, headers=headers["admin"], json={"episode": episode}).status_code == 400
    episode.pop("id")
    assert client.put(url, headers=headers["admin"], json={"episode": episode}).status_code == 422
    assert client.get(url, headers=headers["admin"]).json()["version"] == 2


def test_generation_failure_and_usage(client, headers, monkeypatch):
    monkeypatch.setattr(
        jobs,
        "generate_episode",
        lambda spec: GenerationResult(
            episode=None,
            report=CheckReport(
                issues=[
                    CheckIssue(
                        code="generation_failed",
                        severity="error",
                        message="Simulated provider failure",
                    )
                ]
            ),
            usage=LLMUsage(model="test", calls=2, input_tokens=100, cost_usd=0.1),
        ),
    )
    job = generate(client, headers)
    result = client.get(
        f"{BASE}/admin/generation-jobs/{job['job_id']}", headers=headers["admin"]
    ).json()
    assert result["status"] == "failed"
    assert result["episode_status"] == "check_failed"
    assert result["usage"]["cost_usd"] == 0.1
    # No comic came out, so the admin sees the cause (e.g. the LLM could not be reached).
    assert result["error"] == "Simulated provider failure"


def test_unexpected_failure_is_terminal(client, headers, monkeypatch):
    def fail(spec):
        raise RuntimeError("private-provider-detail")

    monkeypatch.setattr(jobs, "generate_episode", fail)
    job = generate(client, headers)
    result = client.get(f"{BASE}/admin/generation-jobs/{job['job_id']}", headers=headers["admin"])
    assert result.json()["status"] == "failed"
    assert "private-provider-detail" not in result.text


def test_budget_refuses_before_creating_job(client, headers, app):
    job = generate(client, headers)
    with app.state.db.transaction(write=True) as session:
        session.get(UsageRow, job["job_id"]).cost_usd = Decimal("20")
    response = client.post(
        f"{BASE}/admin/generation-jobs", headers=headers["admin"], json=GENERATION
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "budget_exceeded"
    with app.state.db.transaction() as session:
        assert session.scalar(select(func.count()).select_from(GenerationJob)) == 1


def test_running_edit_rejected_and_restart_recovers(app, headers, settings):
    with TestClient(app) as client:
        with app.state.db.transaction(write=True) as session:
            session.get(EpisodeRow, EID).status = "generating"
            session.add(GenerationJob(id="interrupted", episode_id=EID, status="running"))
        detail = client.get(f"{BASE}/admin/episodes/{EID}", headers=headers["admin"]).json()
        response = client.put(
            f"{BASE}/admin/episodes/{EID}",
            headers=headers["admin"],
            json={
                "episode": detail["episode"],
            },
        )
        assert response.json()["error"]["code"] == "episode_generating"
    with TestClient(create_app(settings)) as client:
        job = client.get(
            f"{BASE}/admin/generation-jobs/interrupted", headers=headers["admin"]
        ).json()
        assert job["status"] == "failed" and job["episode_status"] == "check_failed"


def test_concurrent_correct_submission_only_counts_once(client, headers, app):
    play = start(client, headers)
    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(
            executor.map(lambda _: answer(client, headers, play, num="5", den="6"), range(2))
        )
    assert sorted(r.status_code for r in results) == [200, 409]
    with app.state.db.transaction() as session:
        assert session.scalar(select(func.count()).select_from(Attempt)) == 1


def test_seed_is_idempotent_preserves_accounts_and_edits(client, app, headers):
    with app.state.db.transaction(write=True) as session:
        session.get(EpisodeRow, EID).status = "rejected"
    seed(app.state.db, "new-password", "new-password")
    with app.state.db.transaction() as session:
        assert session.scalar(select(func.count()).select_from(User)) == 2
        assert session.get(EpisodeRow, EID).status == "rejected"
        demos = session.scalars(select(EpisodeRow).where(EpisodeRow.id != EID)).all()
        assert {demo.id for demo in demos} == {
            "g5s1-dungeon-002",
            "g5s1-shop-001",
            "g5s1-school-001",
            "g5s1-equiv-001",
            "g5s1-equiv-002",
            "g5s2-mul-001",
            "g5s2-mul-002",
            "g6s1-div-001",
            "g6s1-div-002",
        }
        assert all(demo.status == "published" and demo.check_report["passed"] for demo in demos)
    assert (
        client.post(
            f"{BASE}/auth/login",
            json={
                "username": "demo_student",
                "password": "student-test-password",
            },
        ).status_code
        == 200
    )


def test_openapi_describes_student_and_error_contracts(client):
    schema = client.get("/openapi.json").json()
    assert sum(len(operations) for operations in schema["paths"].values()) == 21
    assert "answer" not in schema["components"]["schemas"]["StudentQuestion"]["properties"]
    operation = schema["paths"][f"{BASE}/episodes"]["get"]
    assert operation["security"] == [{"HTTPBearer": []}]
    assert operation["responses"]["422"]["content"]["application/json"]["schema"]["$ref"].endswith(
        "/ErrorResponse"
    )
