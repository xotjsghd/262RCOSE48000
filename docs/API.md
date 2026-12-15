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

Units and genres (labels for screens and the admin generation form). Both student and admin
accounts can access this endpoint. Students reach episodes through `GET /path`.

```json
{
  "units": [
    { "id": "g5s1_frac_equiv", "label": "5-1 약분과 통분" },
    { "id": "g5s1_frac_add_sub", "label": "5-1 분수의 덧셈과 뺄셈" },
    { "id": "g5s2_frac_mul", "label": "5-2 분수의 곱셈" },
    { "id": "g6s1_frac_div", "label": "6-1 분수의 나눗셈" }
  ],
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
Each question also carries `expression` (the formula with its blank, e.g. `"2/3 = □/12"`) and
`instruction` (the task line, e.g. `"□ 안에 알맞은 수를 써넣으세요."`), made by code.
See [`docs/schema/student_episode.schema.json`](schema/student_episode.schema.json).
404 if the episode is not published.

### `POST /episodes/{episode_id}/plays`

Starts a play of the current published version. Call it every time the student (re)starts the episode.

```json
// 201
{ "play_id": "8f3c...", "episode_id": "g5s1-dungeon-001", "episode_version": 1 }
```

409 `lesson_locked` when the episode is a story lesson on the path that is still locked for this
student. Done lessons and comics outside the path can always be played.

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
{ "play_id": "8f3c...", "completed_at": "2026-11-03T10:15:00Z", "reward": { /* Reward */ } }
```

409 `questions_unresolved` if any question has not reached `continue` or `explanation`.
Repeating completion returns the original timestamp and the same reward. Grading uses the episode
snapshot captured when the play started, including when an admin has since edited the episode.

`reward` is set when the episode is a story lesson on the path (else `null`); `perfect` means
every question was right on the first try:

```json
{
  "lesson_id": "addsub-1",
  "xp_earned": 15,                    // lesson_xp, + perfect_bonus_xp when perfect
  "perfect": true,
  "star_piece": false,                // this lesson finished its unit for the first time
  "progress": { /* ProgressSummary, after this lesson */ }
}
```

### `GET /me/progress`

```json
{
  "xp_total": 65,
  "xp_today": 25,
  "daily_goal_xp": 30,
  "streak_days": 3,                   // Korean days (KST) in a row with a finished lesson
  "star_pieces": 1,                   // finished units; 4 make the whole star
  "completed_episodes": [ { "episode_id": "g5s1-dungeon-001", "completed_at": "2026-11-03T10:15:00Z" } ]
}
```

The first five fields are the `ProgressSummary` used in `/path` and in rewards. The streak counts
back from today, or from yesterday when nothing is finished yet today.

## Learning path

The path (units, lessons, XP numbers) is [`content/path.json`](../content/path.json), checked at
startup by the engine (`mathtoon_engine.path`). Rules are in DECISIONS §15.

### `GET /path`

```json
{
  "units": [
    {
      "id": "g5s1_frac_equiv", "grade": 5, "title": "약분과 통분", "label": "5-1 약분과 통분",
      "genre": "magic_shop", "standards": ["6수01-06", "6수01-07"], "star_piece": false,
      "lessons": [
        { "id": "equiv-1", "type": "story", "title": "골렘 손님과 ...", "episode_id": "g5s1-equiv-001",
          "count": null, "state": "done" },
        { "id": "equiv-2", "type": "practice", "title": "크기가 같은 분수와 약분", "episode_id": null,
          "count": 5, "state": "open" }
      ]
    }
  ],
  "coming_soon": [ { "grade": 5, "title": "소수의 곱셈" } ],
  "continue_lesson_id": "equiv-2",
  "progress": { /* ProgressSummary */ }
}
```

- `type`: `story` (a comic; play it with `/episodes/{episode_id}/plays`), `practice`, `challenge`.
- `state`: `done | open | locked`. The first lesson of every unit is open; the next opens when the
  one before is done. A story whose comic is not published stays `locked` (title "준비 중인 만화")
  and does not block the lessons after it.
- `continue_lesson_id`: the next open lesson in the unit played last, else the first open lesson;
  `null` when everything is done.

### `POST /lessons/{lesson_id}/practice`

Starts a practice or challenge lesson with new numbers every time. One run at a time: the
student's unfinished runs (e.g. a closed tab) are deleted first.

```json
// 201
{
  "practice_id": "c41a...",
  "lesson_id": "equiv-2",
  "type": "practice",
  "title": "크기가 같은 분수와 약분",
  "problems": [
    { "id": "p1", "kind": "equiv_up", "operation": "to_den",
      "operands": [ { "whole": 0, "num": 2, "den": 3 }, { "whole": 12, "num": 0, "den": 1 } ],
      "input_type": "integer", "instruction": "□ 안에 알맞은 수를 써넣으세요.", "expression": "2/3 = □/12" }
  ]
}
```

| HTTP | `code` | When |
|---|---|---|
| 404 | `not_found` | unknown lesson |
| 409 | `not_a_practice` | a story lesson |
| 409 | `lesson_locked` | the lesson is locked for this student |

### `POST /practice/{practice_id}/problems/{problem_id}/attempts`

Same request body as play attempts. A problem gets at most two counted tries.

```json
// 200, first try wrong: the answer and steps now, the problem is asked again at the end
{
  "result": "generic", "rule": null, "invalid_reason": null, "attempt_no": 1,
  "next": "retry_later",              // continue | retry_later | null (invalid)
  "answer": { "whole": 8, "num": 0, "den": 1 },
  "steps": [ { "text": "분모를 보면 3 × 4 = 12", "diagrams": [] } ]
}
```

`next` is `continue` after a right answer or a second wrong one; `answer` and `steps` come with
every counted try. Invalid input returns `next: null` and is not stored.

| HTTP | `code` | When |
|---|---|---|
| 404 | `not_found` | unknown problem |
| 409 | `problem_already_resolved` | the problem already got `continue` |
| 409 | `practice_completed` | the practice is completed |

### `DELETE /practice/{practice_id}`

The student leaves before the end: the run and its attempts are deleted (nothing is saved).
204 with no body. 409 `practice_completed` for a finished run; 404 / 403 as for attempts.

### `POST /practice/{practice_id}/complete`

```json
// 200
{ "practice_id": "c41a...", "completed_at": "...", "correct_first": 4, "total": 5, "reward": { /* Reward */ } }
```

409 `problems_unresolved` until every problem got `continue`. Repeating returns the same reward.

### `POST /speech/parse`

Reads what the browser's speech recognizer heard as answer boxes (student or admin).

```json
// request: recognizer alternatives, best first (1–10, each ≤ 200 characters)
{ "texts": ["삼분의 이", "3분의 2"], "input_type": "fraction" }
// 200
{ "heard": "삼분의 이", "answer": { "whole": "", "num": "2", "den": "3" } }
```

`answer` is `null` when no alternative reads as a number; `heard` is then the first alternative.
The client fills the boxes; the student still presses 확인.

## Admin

### `POST /admin/generation-jobs`

```json
// request
{ "unit": "g5s2_frac_mul", "genre": "school_mischief", "question_count": 2, "notes": "운동회 상황",
  "kinds": ["mul_proper_nat", "mul_mixed_nat"] }
// 202
{ "job_id": "j_01...", "episode_id": "g5s1-dungeon-002", "status": "running" }
```

`question_count` (1–3, default 2), `notes` (≤ 600 characters) and `kinds` are optional. `kinds` gives one problem kind
per question (each must belong to the unit, see CURRICULUM.md); without it the unit's default plan
is used. 422 `validation_error` if a kind is from another unit or the count does not match.
The backend assigns `episode_id`, creates the episode with status `generating`, and runs
`generate_episode` in the background. IDs come from `schema.episode_id_prefix` plus a unique
suffix: `g5s1-equiv-`, `g5s2-mul-`, `g6s1-div-`; 덧셈과 뺄셈 keeps `g5s1-dungeon-`, `g5s1-shop-`,
`g5s1-school-` by genre.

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

`error` when `failed`: "Generation failed automatic checks; inspect the check report" when a comic
came out but failed the checks, otherwise why no comic came out (e.g. "LLM call failed: ...").
The admin screen shows it in Korean.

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
