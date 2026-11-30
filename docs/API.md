# MathToon API

Base path: `/api/v1`. JSON everywhere. Field types for episodes come from
[`schema.py`](../engine/src/mathtoon_engine/schema.py); the backend's OpenAPI (`/docs`) is the
generated reference. Behavior rules are in [DECISIONS.md](DECISIONS.md) §8–§10.
Local startup and runtime details are in [BACKEND.md](BACKEND.md).

## Conventions

**Auth.** `Authorization: Bearer <token>` on every endpoint except login.
Student endpoints need role `student`; `/admin/*` needs role `admin`.

**Errors.** Every non-2xx response has this body (including FastAPI validation errors):

```json
{ "error": { "code": "question_already_resolved", "message": "q1 is already resolved in this play" } }
```

| HTTP | `code` | When |
|---|---|---|
| 400 | `bad_request` | malformed request |
| 401 | `unauthorized` | missing or invalid token |
| 403 | `forbidden` | wrong role, or a play that belongs to another student |
| 404 | `not_found` | unknown or unpublished episode, unknown play or question |
| 409 | see each endpoint | state conflict |
| 422 | `validation_error` | body does not match the schema; `message` lists the fields |

**Fraction values** are `{ "whole": 1, "num": 1, "den": 2 }`. Integers use `num: 0, den: 1`.

## Auth

### `POST /auth/login`

```json
// request
{ "username": "demo_student", "password": "..." }
// 200
{ "access_token": "...", "token_type": "bearer", "role": "student" }
```

401 `unauthorized` on a wrong username or password. The MVP "demo" button logs in as the seeded student.

## Student

### `GET /catalog`

Units and genres for the selection screens. Both student and admin accounts can access this endpoint.

```json
{
  "units":  [ { "id": "g5s1_frac_add_sub", "label": "5-1 분수의 덧셈과 뺄셈" } ],
  "genres": [
    { "id": "dungeon_adventure", "label": "던전 어드벤처" },
    { "id": "magic_shop", "label": "신비한 가게" },
    { "id": "school_mischief", "label": "학교 대소동" }
  ]
}
```

Labels come from `UNIT_LABELS` and `GENRE_LABELS` in `schema.py`.

### `GET /episodes?unit=&genre=`

Published episodes only. Both filters optional.

```json
[
  {
    "id": "g5s1-dungeon-001",
    "unit": "g5s1_frac_add_sub",
    "genre": "dungeon_adventure",
    "title": "조각의 미궁 1화: 빛의 물약과 마법 밧줄",
    "summary": "파이와 루트가 ...",
    "version": 1,
    "completed": false
  }
]
```

`completed` is true if the current student has finished any play of this episode.

### `GET /episodes/{episode_id}`

```json
{ "version": 1, "episode": { /* StudentEpisode */ } }
```

`episode` is `Episode.to_student()`: no `meta`, no `answer`, no misconception `value`.
See [`docs/schema/student_episode.schema.json`](schema/student_episode.schema.json).
404 if the episode is not published.

### `POST /episodes/{episode_id}/plays`

Starts a play of the current published version. Call it every time the student (re)starts the episode.

```json
// 201
{ "play_id": "8f3c...", "episode_id": "g5s1-dungeon-001", "episode_version": 1 }
```

### `POST /plays/{play_id}/questions/{question_id}/attempts`

```json
// request: the boxes exactly as typed
{ "input": { "whole": "", "num": "2", "den": "5" } }
```

```json
// 200
{
  "result": "misconception",          // correct | misconception | generic | invalid
  "rule": "frac.combine_num_den",     // only when result = misconception
  "invalid_reason": null,             // empty | incomplete | not_a_number | zero_denominator
  "attempt_no": 1,                    // attempts counted so far; invalid input does not count
  "next": "retry",                    // continue | retry | explanation | null (invalid)
  "answer": null                      // the answer, only when next = continue | explanation
}
```

```json
// 200, second wrong attempt
{ "result": "generic", "rule": null, "invalid_reason": null, "attempt_no": 2,
  "next": "explanation", "answer": { "whole": 1, "num": 1, "den": 2 } }
```

| HTTP | `code` | When |
|---|---|---|
| 409 | `question_already_resolved` | the question already got `continue` or `explanation` in this play |
| 409 | `play_completed` | the play is completed |

Every non-invalid attempt is stored with the raw input, result, rule, and attempt number.

### `POST /plays/{play_id}/complete`

```json
// 200
{ "play_id": "8f3c...", "completed_at": "2026-11-03T10:15:00Z" }
```

409 `questions_unresolved` if any question has not reached `continue` or `explanation`.
Repeating completion returns the original timestamp. Grading uses the episode snapshot captured
when the play started, including when an admin has since edited the episode.

### `GET /me/progress`

```json
{
  "completed_episodes": [ { "episode_id": "g5s1-dungeon-001", "completed_at": "2026-11-03T10:15:00Z" } ]
}
```

## Admin

### `POST /admin/generation-jobs`

```json
// request
{ "unit": "g5s1_frac_add_sub", "genre": "dungeon_adventure", "question_count": 2, "notes": "물약 섞기 상황" }
// 202
{ "job_id": "j_01...", "episode_id": "g5s1-dungeon-002", "status": "running" }
```

`question_count` (1–3, default 2) and `notes` are optional. The backend assigns `episode_id`,
creates the episode with status `generating`, and runs `generate_episode` in the background.
Generated IDs use `g5s1-dungeon-` for dungeon adventure, `g5s1-shop-` for magical shop,
and `g5s1-school-` for school mischief, followed by a unique suffix.

409 `budget_exceeded` when total LLM cost has reached `LLM_BUDGET_USD`.

### `GET /admin/generation-jobs/{job_id}`

Poll every 2 seconds until `status` is not `running`.

```json
{
  "job_id": "j_01...",
  "status": "succeeded",              // running | succeeded | failed
  "episode_id": "g5s1-dungeon-002",
  "episode_status": "in_review",
  "error": null,
  "usage": { "model": "...", "calls": 2, "input_tokens": 5100, "output_tokens": 7900, "cost_usd": 0.21 }
}
```

### `GET /admin/episodes?status=`

```json
[
  { "id": "g5s1-dungeon-002", "title": "...", "unit": "g5s1_frac_add_sub", "genre": "dungeon_adventure",
    "status": "in_review", "version": 1, "check_passed": true, "updated_at": "2026-11-03T09:00:00Z" }
]
```

`status` filter: `generating | check_failed | in_review | published | rejected`.

### `GET /admin/episodes/{episode_id}`

```json
{
  "id": "g5s1-dungeon-002",
  "status": "in_review",
  "version": 1,
  "episode": { /* full Episode, or null while generating or if generation failed */ },
  "check_report": { "passed": true, "issues": [] }
}
```

`check_report` in the detail response is `null` until generation produces a report.

### `PUT /admin/episodes/{episode_id}`

```json
// request
{ "episode": { /* full Episode */ } }
// 200: same shape as GET, after re-running the checks
```

- 422 `validation_error` if the JSON does not match the schema (nothing is saved).
- The `id` inside `episode` must equal the path id, else 400 `bad_request`.
- 409 `episode_generating` while generation is running.
- On success: `version` + 1, status becomes `in_review` (checks pass) or `check_failed`.

### `POST /admin/episodes/{episode_id}/publish`

200 with the GET shape. 409 `not_publishable` unless status is `in_review` and the report passed.

### `POST /admin/episodes/{episode_id}/reject`

200 with the GET shape. 409 `not_rejectable` unless status is `in_review` or `check_failed`.
