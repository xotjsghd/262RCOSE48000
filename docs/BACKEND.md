# Backend development

The backend implements `docs/API.md` using FastAPI, SQLAlchemy, and the editable local
`mathtoon-engine` package. Python 3.13 and `uv` are required. See the root README for commands.

## Configuration

The repo-root `.env` is loaded without replacing existing process variables. The frontend's
`.env.local` is separate. `DATABASE_URL=sqlite:///./mathtoon.db` is relative to the process
working directory, so run the documented commands from `backend/`. Without `DATABASE_URL`,
the default is an absolute path to `mathtoon.db` at the repo root.

| Variable | Purpose |
|---|---|
| `AUTH_SECRET` | Required random signing secret, at least 32 characters. Changing it invalidates tokens. |
| `AUTH_TOKEN_MINUTES` | Positive token lifetime in minutes; default 480. |
| `DATABASE_URL` | SQLite URL. For a consistent location across working directories, use an absolute path. |
| `SEED_STUDENT_PASSWORD` | Password used when first creating `demo_student`. With both set, startup runs the seed. |
| `SEED_ADMIN_PASSWORD` | Password used when first creating `admin`. With both set, startup runs the seed. |
| `LLM_PROVIDER` | Use `fake` for local development; real gateway configuration belongs to the engine. |
| `LLM_BUDGET_USD` | Non-negative cumulative recorded-cost threshold, default 20. Zero disables new jobs. |

Passwords are Argon2 hashes. Tokens use HS256 with issuer, audience, subject, issued-at,
and expiration checks. Role and account existence are checked against the DB on every request.
The demo seed is not an account-management interface: rerunning it preserves existing passwords
and records. Configure initial passwords before the first seed.
The seed registers the sample and valid, engine-checked JSON files under `content/episodes/`
as published, and skips invalid demos. An episode already in the database follows its file
while it is still at version 1 (never edited by the admin); edited episodes and the status the
admin chose are kept, and plays keep their own snapshot.
When both seed passwords are set, server startup runs the seed, so after `git pull` a restart
brings in new and changed demo comics without deleting the database.

## Storage and transactions

`init-db` creates the initial tables if missing; application startup also performs this check.
It is not a migration runner for future schema changes. Introduce a versioned migration before
changing an existing populated schema; do not delete a user's database to update it.

Tables: `users`, `episodes`, `generation_jobs`, `llm_usage`, `plays`, `attempts`,
`practice_sessions`, `practice_attempts`, `lesson_completions`. `init-db` (or startup) adds the
three newer tables to an existing database; no existing table changed.
SQLite foreign keys are enabled. Write operations begin with `BEGIN IMMEDIATE` so duplicate
submissions and edits cannot race between reading state and writing it. Attempts also have a
unique `(play_id, question_id, attempt_no)` constraint and a maximum attempt number of two.

Each play stores an `episode_snapshot` in addition to the published version number. Grading and
completion use that snapshot even if an admin edits or hides the episode later. This avoids
silently changing a student's answers during a play. Public episode retrieval still returns
the current published version, as specified by the API; resuming an old viewer after reloading
is outside the MVP API.

Only valid attempts are stored, including the original input strings. Invalid answers return
HTTP 200 with `result=invalid`, unchanged `attempt_no`, and `next=null`; structurally invalid
request bodies return 422. Completion is idempotent and progress lists each episode once with
the most recent completion timestamp. All timestamps are UTC ISO 8601 strings.

## Learning path

At startup the app loads `content/path.json` through the engine (`load_path`, validated) into
`app.state.path` and logs a warning for every path comic that is not published; such a lesson is
shown locked and skipped. Lesson states, streaks, star pieces, and "이어서 하기" are pure functions
in `progress.py`; `lessons.py` applies them to a student's `lesson_completions`.

A finished play of a path comic or a finished practice run writes one `lesson_completions` row
(`source_id` = play or practice id, unique), so repeating completion never adds XP twice. The row
keeps its XP, whether it was perfect, whether it gave the unit's star piece, and its Korean day
(KST, UTC+9, `app.state.clock` is injectable for tests). Practice runs store their problems with
answers and steps in `practice_sessions.problems`; the student only receives `to_student()`.
Unfinished runs are deleted when the student leaves (`DELETE`) or starts another practice, so
only finished runs stay. Starting a play of a locked path comic is refused (`lesson_locked`).

## Generation jobs

The request creates and commits the episode and job before scheduling the engine call. The
synchronous engine runs in FastAPI's background thread pool without holding a DB transaction.
The result, check report, and usage are committed together. Failed content stays available to
admins for editing when the engine returns an episode. The job is `failed` whenever automatic
checks fail; its episode is `check_failed`.

Run one server process, without multiple workers. This MVP uses no external queue. On startup,
persisted `running` jobs become `failed`, with a restart message. Work is not automatically
replayed, avoiding unexpected duplicate paid requests. Unexpected engine exceptions also produce
a terminal failed job without returning internal exception text.

The cost gate follows the API's recorded-total rule. It sums known `llm_usage.cost_usd` and
rejects new jobs at or above the configured threshold. Unknown prices yield `null` costs and
cannot enforce a monetary limit; configure both engine price variables for paid usage.
In-flight jobs can exceed the threshold, and interrupted calls may incur unrecorded provider
charges. A prepaid reservation system and durable billing reconciliation are outside the MVP.

## Validation

`cd backend && uv run pytest` covers the six project integration scenarios at the API/DB level:
correct answers; misconception then success; generic wrong answers then explanation; invalid
input; publish visibility; and persistent records. It also covers auth, ownership, status
transitions, generation failures, budget limits, concurrent submissions, version snapshots,
restart recovery, seed repeatability, and generated OpenAPI contracts. `test_seed.py` covers
seeding at startup and refreshing unedited demo episodes from their files. `test_progress.py` covers
the path rules (unlocking, streak across KST midnight, star pieces, continue); `test_path_api.py`
covers `/path`, practice, rewards, replays, and `/speech/parse`.

Tests use temporary SQLite databases and the fake provider, never the real gateway. They do
not validate the frontend viewer or a production deployment. The frontend can generate its
types from the running backend's `/openapi.json` with `openapi-typescript`.
