# MathToon Design Decisions

This is the single source of truth for decisions made after the project plan.
The episode contract itself lives in code: [`engine/src/mathtoon_engine/schema.py`](../engine/src/mathtoon_engine/schema.py).
API details are in [API.md](API.md).

**Rule:** anything passed between parts (episode JSON fields, IDs, API requests and responses)
follows this document and `schema.py`. Anything used only inside your own part is your call.
If you need a new shared value, update this document in the same commit, then post a one-line
note in the group chat.

---

## 1. Principles

- Built from scratch. The ReCall code is not reused.
- No LLM calls while students learn. Admin generates in advance → auto-check → human review → publish.
- Numbers, answers, wrong-answer values, and fraction diagrams come from code.
  The LLM writes only story, dialogue, and panel layout.
- No per-episode image generation. Panels combine pre-made character and background images by ID.
  Placeholder images for the MVP.

## 2. MVP scope

- Unit: Grade 5-1 "Adding & Subtracting Fractions" (`g5s1_frac_add_sub`)
- Genre: dungeon fantasy adventure (`dungeon_adventure`)
- 1 episode with 2 questions
- Done when all 6 integration scenarios in §12 pass
- Out of scope: rewards (XP, trophies), more genres, deployment

After the MVP (v1.4): two more genres (§4), cut effects, sound effects, and bubble styles (§5),
and up to 20 main-story cuts. v1.5: a gag-tone prompt and one demo episode per genre (§10).
v1.6 (contest plan A): four fraction units for grades 5–6 on a learning path with code-made
practice lessons, XP, streaks, star pieces, and spoken answers (§15). Rewards are now in scope.

## 3. Repository and conventions

```
frontend/   Next.js + TypeScript + Tailwind          owner: Can
backend/    FastAPI + SQLAlchemy                      owner: Sangho
engine/     Python package `mathtoon_engine`          owner: Taesun
content/    sample_episode.json, episodes/<id>.json (demo episodes)
docs/       DECISIONS.md, API.md, CURRICULUM.md, schema/*.json
```

| Item | Decision |
|---|---|
| Python | 3.13, managed with `uv`. Each Python project has `.python-version` = `3.13` and `requires-python = ">=3.13"`; uv downloads it automatically. (3.12 on Windows fails to start a venv when the repo path contains Korean characters, e.g. `바탕 화면`) |
| Node | 22 LTS, `pnpm` |
| Ports | backend `8000`, frontend `3000` |
| API prefix | `/api/v1` |
| Frontend → backend | the browser calls `/api/*` on Next.js; Next `rewrites` forward to `BACKEND_URL` |
| Backend → engine | `backend/pyproject.toml` depends on the engine by path: `[tool.uv.sources] mathtoon-engine = { path = "../engine", editable = true }` |
| Env files | Python side (engine + backend) reads the repo-root `.env`. Frontend reads `frontend/.env.local`. Never commit either; keep `.env.example` current |
| Branches | Everyone pushes to `main` directly. Run `git pull` before every push. Each person works only in their own folder (`engine/`, `backend/`, `frontend/`) |
| Language | code, commits, issues, docs in English. Comic content in Korean |
| Line endings | LF (enforced by `.gitattributes`) |

## 4. World and characters

**World: The Fragment Labyrinth (조각의 미궁).** An ancient archmage broke the Whole Star (온전한 별)
into fragments and hid them in an underground labyrinth. Doors, traps, potions, and treasure
all work by the rules of fragments (fractions). Magic objects react to the number you shout:
the right number opens the way, a wrong one causes a harmless mishap. The long-term goal is to
collect fragments and complete the Whole Star (= 1). One episode = getting through one room.

Fraction situations: mixing potions, bridge or rope length, torch fuel time, splitting treasure, lock dials.

Other genres (v1.4). Same Pi and Root, same "shout the number" rule. Each genre has its own
three backgrounds (§6). A star piece is earned in the app when all lessons of a unit are done (§15),
so a comic ends one step short of it (starlight, a star map, a piece locked until the last test);
Pi never gets one inside a comic (v1.10).

| Genre | Setting | Fraction situations |
|---|---|---|
| `magic_shop` 신비한 가게 | Pi works part-time at a magic shop inside the labyrinth. Odd customers (fairies, golems, a talking cat) bring odd orders; the shop's tools move by the number Pi shouts. One episode = one order; the customer thanks Pi. | recipe measuring, cutting cakes, ribbon length |
| `school_mischief` 학교 대소동 | Pi visits a human elementary school on a field trip and hides Root, a spirit, in a bag. Pi's ruler staff moves by the shouted number; classmates think it is a magic show. One episode = one school event. | school lunch, pizza party, sports day |

People other than Pi and Root (customers, classmates, teachers) have no images. They appear only
in narration or in Pi's and Root's lines.

| | Pi (파이) — `hero` | Root (루트, √) — `buddy` |
|---|---|---|
| Who | Apprentice adventurer, the readers' age | Small lantern spirit living in the labyrinth map; floats beside Pi |
| Personality | Curious, bold, sharp. Jumps right in | Careful, knows a lot, easily scared. Nags Pi |
| Speech | Casual Korean (반말), webtoon/anime protagonist: "좋아, 가 보자고!", "잠깐, 이거 뭔가 수상한데?" | Casual Korean, worried: "파이, 또 그냥 막 하려고?", "잠깐! 조각 크기부터 맞춰야지!" |
| Look | Cape, big backpack, goggles on the forehead, staff with tick marks | Palm-sized lantern with a round-eyed flame inside |
| Role | Says the answer in the blank. The student answers for Pi | Explains situations, gives hints, delivers explanations |

**Storytelling rules** (for prompts and human review)

- A wrong answer is shown as Pi rushing and making a mistake; Pi figures it out on the retry.
- Failure scenes are funny and safe: a puff of smoke, a splash into slime, a door to the wrong room.
  No injuries, nothing scary, never mock the student.
- A misconception scene shows what actually happens if you calculate with that misconception.
- Hints are spoken by Root in the **last cut** of every misconception and generic scene.
- Explanations: Root walks through the calculation with fraction bars.

## 5. Episode contract

Defined in `schema.py`; JSON Schema copies are in `docs/schema/` (regenerate with
`uv run python -m mathtoon_engine.export_schema`). Example: [`content/sample_episode.json`](../content/sample_episode.json).

```
Episode
├─ schema_version "1.0", id, unit, genre, title (≤40), summary (≤100)
├─ meta            author: human | llm, model, prompt_version   (never sent to students)
├─ cuts[]          main story in reading order
└─ questions[]     in the order their blanks appear
   ├─ id "q1", input_type, operation, operands[2], answer          (answer never sent to students)
   │  └─ student view adds expression ("2/3 = □/12") and instruction (task line), made by code
   ├─ misconceptions[]  rule, value (never sent to students), cuts[]
   └─ correct / generic / explanation   { cuts[] }

Cut
├─ id               unique across the whole episode, e.g. c01, q1_combine_1
├─ background       background ID (one of the episode genre's backgrounds)
├─ effect           shake | boom | sparkle | flash | bounce | null   (optional, default null)
├─ sfx[≤2]          sound-effect words, each 1–6 chars, e.g. ["펑", "와장창"]   (optional)
├─ props[≤3]        emoji objects in the scene, one emoji per item (e.g. 🧪, ✨)
├─ characters[≤3]   id, expression, pose, position  (no duplicate id or position)
├─ bubbles[≤2]      speaker: hero | buddy | narrator, text,
│                   style: normal | shout | thought   (optional, default normal)
└─ diagrams[≤3]     fraction_bar { den 1–24, shaded ≤ den, label ≤20 chars }
```

Effects, sound effects, bubble styles (v1.4)

| `effect` | Animation, played once when the cut appears (under 1 s) | Use for |
|---|---|---|
| `shake` | screen shake | surprise, mistake, impact |
| `boom` | 💥 burst + short shake | explosion, pop |
| `sparkle` | glitter | magic, success |
| `flash` | screen flash | spell, realization |
| `bounce` | characters and emoji bounce | joy, excitement |

- `sfx` words are drawn large, bold, tilted, and outlined, without covering bubbles or blanks.
- `shout` is a spiky bubble, `thought` a cloud-shaped inner-thought bubble.
- A bubble with a blank cannot be `thought`. A `narrator` caption is always `normal`.

Blanks and placeholders

- A blank is `{{qN}}` inside **Pi's** bubble text in the main story. The frontend renders an input box there.
- Each question has exactly one blank, and blanks appear in the same order as `questions[]`.
- At most one blank per cut. Branch scenes never contain blanks.
- A `narrator` bubble is a caption box with no tail. Any other speaker must be in the cut's `characters`.

Operations (v1.6). Operands are always two `FractionValue`s; a natural number is `whole = n, num = 0, den = 1`.

| `operation` | Meaning | `input_type` | `expression` |
|---|---|---|---|
| `add`, `sub` | a ± b | fraction | `1/2 + 1/3 = □` |
| `mul`, `div` | a × b, a ÷ b | fraction | `2/5 × 3 = □`, `3 ÷ 4 = □` |
| `to_den` | a = □/b → a × b (크기가 같은 분수, 약분) | integer | `2/3 = □/12` |
| `lcd` | smallest common denominator of a, b | integer | `1/4, 1/6` (+ instruction) |
| `max` | the larger of a, b | fraction | `3/4, 5/6` (+ instruction) |

Check `input_type_mismatch` (error) keeps `input_type` equal to the operation's.

Layout limits

| Limit | Enforced by |
|---|---|
| ≤2 bubbles, ≤3 characters, ≤3 diagrams, ≤3 props, ≤2 sfx (≤6 chars each) per cut | schema |
| ≤40 characters per bubble (placeholders not counted) | checks |
| 8–20 main-story cuts (the prompt asks for 10–12 since `gen-v7`) | checks |

## 6. Assets

| Kind | IDs |
|---|---|
| Characters | `hero` (Pi), `buddy` (Root) |
| Expressions | `neutral`, `happy`, `surprised`, `confused` |
| Poses | `stand`, `point` (Root may reuse one floating image for both) |
| Positions | `left`, `center`, `right` |
| Backgrounds: `dungeon_adventure` | `bg_dungeon_gate` (labyrinth entrance), `bg_dungeon_hall` (corridor), `bg_potion_room` (potion room) |
| Backgrounds: `magic_shop` | `bg_shop_front` (shop entrance and counter), `bg_shop_kitchen` (kitchen), `bg_shop_storage` (storeroom) |
| Backgrounds: `school_mischief` | `bg_school_classroom` (classroom), `bg_school_cafeteria` (cafeteria), `bg_school_playground` (playground) |

- Character files: `frontend/public/assets/chars/{character}_{expression}_{pose}.png`
- Background files: `frontend/public/assets/bg/{background}.png`
- Image sizes and aspect ratios: decided by the frontend.
- Props (`cut.props`) are emoji drawn with the device's emoji font, so they need no files.
  Any single emoji is allowed (no banned list); the schema rejects letters, numbers, and several
  emoji in one item. The look differs slightly between Windows, macOS, and phones.
- The expression list is defined in `schema.py`. To add one (e.g. `determined`), update the enum,
  this table, and the placeholder images in the same commit.

## 7. Misconception rules

Rules exist for `add` and `sub` only. Questions of other operations have an empty
`misconceptions` list (no warning); a wrong answer plays `generic`.

Notation: `a = w1 n1/d1`, `b = w2 n2/d2`, `L = lcm(d1, d2)`, `n1' = n1·L/d1`, `n2' = n2·L/d2`.
A rule is **not applicable** to a question when its conditions fail; it is then left out of `misconceptions`.

| Rule ID | Student's thinking | Value | Not applicable when |
|---|---|---|---|
| `frac.combine_num_den` | Combine numerators together and denominators together | `(w1 ± w2) + (n1 ± n2)/(d1 ± d2)` | `d1 ± d2 ≤ 0`, `n1 ± n2 < 0`, or `w1 ± w2 < 0` |
| `frac.num_not_scaled` | Rewrite both denominators as `L` but keep the numerators | `(w1 + n1/L) ± (w2 + n2/L)` | `d1 = d2`, or the result is negative |
| `frac.borrow_as_ten` | Subtraction: the borrowed 1 becomes 10 added to the numerator | `(w1 − 1 − w2) + (n1' + 10 − n2')/L` | addition, no borrowing needed (`n1' ≥ n2'`), `w1 < 1`, `n1' + 10 < n2'`, or the result is negative |

Examples from the sample episode:

| Question | Answer | `combine_num_den` | `num_not_scaled` | `borrow_as_ten` |
|---|---|---|---|---|
| 1/2 + 1/3 | 5/6 | 2/5 | 2/6 | n/a (addition) |
| 3 1/6 − 1 2/3 | 1 1/2 | n/a (`1 − 2 < 0`) | 1 5/6 | 2 1/6 |

Number generation (code, not the LLM)

- Results are never negative or zero. Denominators from {2, 3, 4, 5, 6, 8, 9, 10, 12}, two different
  ones per problem, operands in lowest terms, `L ≤ 24` (fraction bar limit).
- Problem kinds per question count (`rules.UNIT_PLANS`) for 덧셈과 뺄셈: 1 → proper + proper;
  2 → proper + proper, mixed − mixed with borrowing; 3 → adds mixed + mixed in the middle.
  Other units: 약분과 통분 `equiv_up` / + `equiv_down` / `equiv_up, common_den, compare`;
  곱셈 `mul_proper_nat` / + `mul_proper_proper` / + `mul_mixed_mixed`;
  나눗셈 `div_proper_nat` / `div_nat_nat, div_proper_nat` / + `div_mixed_nat`.
  An admin may pick the kinds per question instead (`kinds`, API.md). Every kind and its limits:
  [CURRICULUM.md](CURRICULUM.md). Every denominator shown (operands, answer, bars) is ≤ 24.
- Discard the numbers if any two values among {answer, applicable rule values} are equal,
  because the student's misconception could not be identified.
- Each question needs at least one applicable rule, and the rule its kind exists to catch
  (`rules.REQUIRED_RULES`): proper + proper → `combine_num_den`, mixed + mixed → `num_not_scaled`,
  mixed − mixed with borrowing → `borrow_as_ten`. Numbers that miss it are redrawn.
- The same `seed` always gives the same numbers.

## 8. Grading

`grade(question, raw)` in `engine`. The backend calls it; the frontend never grades.

1. Trim spaces in each box. A non-empty box with anything but digits → `invalid` / `not_a_number`.
2. Every box empty → `invalid` / `empty`.
3. Fraction question: `num` and `den` both empty → a whole-number answer. Exactly one of them filled →
   `invalid` / `incomplete`. `den = 0` → `invalid` / `zero_denominator`. Empty `whole` counts as 0.
4. Integer question: only `whole` is used; a non-empty `num` or `den` → `invalid` / `not_a_number`.
5. Value = `whole + num/den`. Equal to the answer → `correct`. Unreduced and improper fractions count (2/4 = 1/2, 7/6 = 1 1/6).
6. Otherwise the first misconception whose value is equal → `misconception` with its rule.
7. Otherwise → `generic`.

Practice problems use `grade_value(input_type, answer, raw)`: the same steps 1–5, then `generic`.

## 9. Learning flow

Retries are decided by the backend and returned as `next`. The frontend only follows `next`.

| Attempt | Result | `next` | Frontend plays |
|---|---|---|---|
| any | `invalid` | `null` | nothing; ask to re-enter (not counted, not stored) |
| 1 | `correct` | `continue` | `correct` scene → main story |
| 1 | `misconception` / `generic` | `retry` | matching misconception scene, or `generic` → back to the blank, input cleared |
| 2 | `correct` | `continue` | `correct` scene → main story |
| 2 | `misconception` / `generic` | `explanation` | `explanation` scene → main story |

- When `next` is `continue` or `explanation`, the response includes the answer so the blank can show it.
- Viewer: one cut at a time (buttons, ← → keys, swipe, a tap on the picture: the left third goes
  back, the rest goes on; taps on the answer boxes and buttons do not). Students can move back and forth through
  main-story cuts already seen; typed input is kept. Moving past an unresolved blank is blocked.
  Branch scenes are not part of the back/forward history.
- Restarting an episode creates a new play; attempt counts start over.

## 10. Content pipeline

```
admin form ─► POST /admin/generation-jobs ─► episode row (generating) + job (running)
                     │
                     ▼ background task
          generate_episode(spec)  ── numbers & rule values (code)
                                  ── outline → cuts JSON (LLM)
                                  ── assemble with the numbers, check_episode()
                                     (≤2 retries per step; errors are sent back to the LLM)
                     │
                     ▼
     report passed → in_review        report failed / no episode → check_failed
                     │
     admin preview / edit (re-check, version + 1)
                     │
           publish → published          reject → rejected
```

Episode status rules

- `publish` only from `in_review` with a passing report.
- `reject` from `in_review` or `check_failed`.
- Editing is allowed in any status except `generating`. An edit re-runs the checks and moves the
  episode to `in_review` or `check_failed` (a published episode is hidden until approved again).

Engine interface used by the backend

```python
from mathtoon_engine import Episode, GenerationSpec, RawAnswer
from mathtoon_engine import grade             # (Question, RawAnswer) -> GradeResult
from mathtoon_engine import check_episode     # (Episode) -> CheckReport
from mathtoon_engine import generate_episode  # (GenerationSpec) -> GenerationResult

episode.to_student()        # -> StudentEpisode, safe to send to students
episode.question("q1")      # -> Question
```

- `generate_episode` is synchronous and slow; run it in a background task. It reads the LLM
  settings (§14) from the process environment, so load the repo-root `.env` at startup.
- It never raises for LLM or content problems:
  - no valid episode → `episode=None`, report with one `generation_failed` issue → `check_failed`
  - retries used up with check errors left → the last episode with its failing report →
    `check_failed`, and the admin can fix it by editing
- The backend assigns `spec.episode_id`, stores `usage`, and refuses new jobs once the total
  `cost_usd` reaches `LLM_BUDGET_USD`. `cost_usd` is `null` when prices are not set.
- With `LLM_PROVIDER=fake` the whole admin flow runs offline with template stories that pass
  every check. Use it until the real provider is in place.

Prompt and tone (`prompts.py`, `gen-v5`)

- System prompt = genre world + characters + story rules + **tone guide** + **gag example scenes**
  + number rules. The episode prompt also shows the sample episode as the format example, so the
  sample is written in the same tone.
- The tone guide lists comic techniques found by studying the previews of a published science
  learning-comic series: an explanation cut followed by a reaction cut, sound effects on every
  eventful cut, boast → pratfall → deadpan one-liner (Pi boasts, Root answers), fuss → calm
  correction (Root panics, Pi stays calm), a "그건 바로…" cliffhanger revealed with `flash` in the
  next cut, objects that react (narration + sfx), harmless slapstick in failure scenes, a silent
  sfx-only cut for suspense, and thought bubbles for small asides.
- Only techniques are taken. No text, lines, characters, settings, or art from any book go into
  prompts, content, or assets.
- The gag examples are our own Pi/Root cuts (`GAG_EXAMPLES`). Tests keep them valid cuts with no
  blanks, no numbers (so nothing can be copied into the math), no banned words, and every bubble
  within 40 characters.
- The prompt asks for 2–4 techniques per episode and forbids reusing any example or sample line.
  The first live runs copied lines word for word, so the check `copied_example_line` now flags
  them in LLM episodes for the reviewer.

Demo episodes (`content/episodes/<id>.json`)

- The comics on the learning path (§15) and the extra stories, reviewed and edited by Taesun.
- An engine test keeps each file valid, named after its ID with the unit and genre prefix
  (`episode_id_prefix`, e.g. `g5s1-shop-`), and free of check issues (no errors, no warnings).
- The backend seed loads them as `published`, only if the checks pass. It also runs at server
  startup when the seed passwords are set. A row still at version 1 (never edited by the admin)
  follows its file, so `git pull` and a restart bring in changed comics; edited rows are kept.

Check codes (`checks.py`). Each issue has `code`, `severity`, `message`, and a `path` such as
`questions[1].misconceptions[0].cuts[1].bubbles[0]` for highlighting in the admin editor.

| Severity | Code | Meaning |
|---|---|---|
| error | `main_cut_count` | main story outside 8–20 cuts |
| error | `background_outside_genre` | a cut uses a background of another genre |
| error | `bubble_too_long` | bubble over 40 characters (blanks not counted) |
| error | `banned_expression` | title, summary, bubble, diagram label, or sfx has a banned word (ordinary words such as 반죽 are skipped) |
| error | `negative_result` | the operands give a negative result |
| error | `answer_mismatch` | `answer` differs from the operands' result |
| error | `rule_value_mismatch` | a rule's value is wrong, or the rule does not apply |
| error | `value_collision` | two of {answer, rule values} are equal |
| error | `hint_missing` | last cut of a misconception or `generic` scene has no Root bubble |
| error | `generation_failed` | set by `generate_episode` only: no episode came out |
| warning | `missing_applicable_rule` | a rule applies but has no scene; its answers get `generic` |
| warning | `no_misconception` | the question has no misconception scenes |
| warning | `denominator_too_large` | common denominator over 24 |
| warning | `explanation_without_diagram` | the explanation has no fraction bar |
| warning | `operands_not_mentioned` | an operand is not written in the story before its blank |
| warning | `copied_example_line` | LLM episodes only: a bubble repeats a line from the prompt examples or the sample (spacing and punctuation ignored, 5+ letters) |
| warning | `star_piece_claim` | Pi gets a star piece in a bubble or the summary (a star piece next to 획득·받았·건넸·잡았·얻었·찾았 in one sentence); the app hands it out when the unit is done |
| warning | `fraction_particle` | a particle right after a fraction does not match how it is read: a/b is read "b분의 a", so it follows the last sound of a (1/2을, 2/3를, 5/8야); a unit in between (1/2m를) is not checked |

Engine modules and CLI

| Module | Role |
|---|---|
| `schema.py` | episode contract |
| `fraction.py` | input parsing, mixed-number formatting |
| `rules.py` | rule formulas, problem generation |
| `grade.py`, `checks.py` | grading, automatic checks |
| `llm.py`, `fake_llm.py` | provider interface, settings, usage; offline fake provider |
| `prompts.py`, `draft.py`, `generate.py` | prompts, LLM output format and assembly, pipeline |

```bash
cd engine
uv run python -m mathtoon_engine problems --questions 3 --seed 1    # preview numbers
uv run python -m mathtoon_engine generate --questions 2 --seed 1    # → engine/output/<id>.json
uv run python -m mathtoon_engine check ../content/sample_episode.json
uv run python -m mathtoon_engine grade ../content/sample_episode.json q1 --num 2 --den 5
```

## 11. Backend data

| Table | Key fields |
|---|---|
| `users` | id, username, password_hash, role (`student` / `admin`) |
| `episodes` | id, unit, genre, status, version, content (Episode JSON), check_report, created_at, updated_at |
| `generation_jobs` | id, episode_id, status (`running` / `succeeded` / `failed`), error, created_at |
| `llm_usage` | job_id, model, calls, input_tokens, output_tokens, cost_usd |
| `plays` | id, student_id, episode_id, episode_version, episode_snapshot (JSON), started_at, completed_at |
| `attempts` | id, play_id, question_id, attempt_no, raw_input (JSON), result, rule, created_at |
| `practice_sessions` | id, student_id, lesson_id, problems (JSON, with answers and steps), started_at, completed_at |
| `practice_attempts` | id, practice_id, problem_id, attempt_no (1–2), raw_input (JSON), result |
| `lesson_completions` | id, student_id, lesson_id, source_id (play or practice id, unique), xp, perfect, star_piece, day (KST date), completed_at |

- MVP accounts: one demo student and one admin, created by the seed script. Later, students
  sign in with nickname + PIN only; no other personal data.
- DB: SQLite for the MVP, Postgres on deployment.
- The backend grades against the play's captured episode snapshot, so later admin edits do not
  alter an ongoing play. Repeating completion returns the original completion timestamp.
- Generation uses in-process background tasks with one server worker. Interrupted jobs are
  marked failed on restart. Runtime setup and cost-limit boundaries: [BACKEND.md](BACKEND.md).

## 12. Workflow

- Step 0 (done in the first commit): schema, sample episode, docs.
- Push small commits to `main` at least once a day: `git pull` → run your own part → `git push`.
  Never push code that does not start; the other two pull it right away.
- Frontend: until the API is ready, load `content/sample_episode.student.json` — exactly what
  `GET /episodes/{id}` returns in `episode`. Types: `docs/schema/student_episode.schema.json` →
  `json-schema-to-typescript`; switch to `openapi-typescript` once the backend is up.
- Generated files (`docs/schema/*`, `content/sample_episode.student.json`) are rebuilt with
  `uv run python -m mathtoon_engine.export_schema`; a test fails if they are stale.
- Backend: the first version of the student API may return the sample episode directly.

Integration scenarios (Taesun runs them on `main` once or twice a day)

1. Correct answer
2. Misconception answer → correct on retry
3. Wrong answer matching no rule → wrong again → explanation
4. Invalid input (not counted)
5. Admin approves an episode → it appears in the student list
6. Plays and attempts are stored in the DB

## 13. Order of work

| Step | Taesun (engine) | Sangho (backend) | Can (frontend) |
|---|---|---|---|
| 1 | schema + sample + docs ✅ | project skeleton | project skeleton |
| 2 | `fraction.py`, `rules.py`, `grade.py` ✅ | DB models, seed, auth, student API | placeholder assets, cut renderer, input, viewer |
| 3 | `checks.py` ✅ | connect `grade()` | connect to the real API |
| 4 | `llm.py`, `generate.py`, CLI, KLLM gateway ✅ | generation jobs, admin API | admin screens |
| 5 | all 6 integration scenarios pass → MVP done | | |

## 14. LLM provider

Owner: Taesun.

- Gateway: KLLM "API Gateway" (Korea University), OpenAI-compatible
  `POST https://api.baze.co/v1/gateway/chat/completions`, `Authorization: Bearer <key>`.
  Each member creates their own key on the gateway page if they need real generation.
- **Model: `claude-opus-5-5` (decided).** The LLM writes text only (story, dialogue, panel
  layout), so it is chosen on Korean dialogue and rule-following. A 2-question episode passed
  every check on a live run: about 4 minutes, 4 calls, 37K input / 29K output tokens.
- Without a key, use `LLM_PROVIDER=fake`; the backend and frontend never need the real LLM to
  develop or test.

| Setting | Values |
|---|---|
| `LLM_PROVIDER` | `fake` (offline templates, no key) or `kllm` (school gateway) |
| `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` | required for `kllm` |
| `LLM_PRICE_INPUT_PER_MTOK`, `LLM_PRICE_OUTPUT_PER_MTOK` | optional, price per million tokens for `cost_usd` |
| `LLM_MAX_OUTPUT_TOKENS`, `LLM_TIMEOUT_SECONDS` | optional, default 32000 and 600 |

Switching models needs no code change: set `LLM_MODEL` to any chat model ID from the gateway's
"모델" tab. To compare candidates on the same seeds:

```bash
uv run python -m mathtoon_engine compare --models claude-opus-5-5,gemini-3.1-pro-preview --seeds 5
```

It writes every episode and a `summary.md` table (pass rate, first-try passes, calls, tokens,
cost, warnings, time) to `engine/output/compare-<timestamp>/`.

## 15. Learning path (v1.6)

Direction: "Duolingo for grade 5–6 fractions". Short lessons on one path; comics carry the story
and the misconceptions, practice lessons carry the repetition. Numbers, answers, and steps are made
by code; no LLM call while learning (§1 holds).

**Path.** [`content/path.json`](../content/path.json), loaded and checked by
`mathtoon_engine.path` (also `docs/schema/path.schema.json`). Four units in curriculum order,
five lessons each: story → practice → practice → story → challenge (10 problems). Units that are
planned but not built are listed as `coming_soon` and shown locked ("곧 열려요"). The map shows
each unit as one card, two per row on a computer: a cover (a picture from its comics, Pi and Root,
the adventure's name in large letters, the unit with one worked example in math symbols such as
6/8 = 3/4) and its five lessons in a row; a comic lesson shows its story's main prop
(`frontend/src/app/unitCovers.ts`). The two dungeon units read 던전 어드벤처 1부 and 2부.

| Unit | Genre | Comics |
|---|---|---|
| `g5s1_frac_equiv` 약분과 통분 | `magic_shop` | `g5s1-equiv-001`, `g5s1-equiv-002` |
| `g5s1_frac_add_sub` 분수의 덧셈과 뺄셈 | `dungeon_adventure` | `g5s1-dungeon-001`, `g5s1-dungeon-002` |
| `g5s2_frac_mul` 분수의 곱셈 | `school_mischief` | `g5s2-mul-001`, `g5s2-mul-002` |
| `g6s1_frac_div` 분수의 나눗셈 | `dungeon_adventure` | `g6s1-div-001`, `g6s1-div-002` |

Episode IDs for new units are `g5s1-equiv-`, `g5s2-mul-`, `g6s1-div-` + suffix (`schema.episode_id_prefix`);
덧셈과 뺄셈 keeps its genre-based IDs.

**Unlocking.** The first lesson of every unit is open (a grade-6 student starts at grade 6).
Inside a unit, a lesson opens when the one before is done. A story whose comic is not published
stays locked and does not block the next lesson. Done lessons can be replayed.
"이어서 하기" opens the next open lesson in the unit played last, else the first open lesson.

**Practice lessons.** New numbers on every start (`practice.make_practice`: cycles the lesson's
kinds, no repeated problem). One problem at a time with its instruction and expression; integer
answers use one box. A wrong first try shows the answer and Root's steps (`steps.solution_steps`,
fraction bars when ≤ 3 bars fit), and the problem comes back once at the end. A second wrong try
shows the answer and steps and moves on. Leaving a lesson early saves nothing: the run is deleted
(`DELETE /practice/{id}`), and starting a practice also deletes the student's unfinished runs.
Story lessons that are still locked cannot be played (`409 lesson_locked`).

**Rewards.**

| Item | Rule |
|---|---|
| XP | lesson done +10 (`lesson_xp`); no wrong answer +5 (`perfect_bonus_xp`). A replay earns XP again. One play or practice run is rewarded once. |
| Daily goal | 30 XP (`daily_goal_xp`), per Korean day (KST, UTC+9) |
| Streak | Korean days in a row with at least one finished lesson; today not played yet keeps yesterday's streak |
| Star pieces | one per unit whose available lessons are all done, given once; four make the Whole Star (온전한 별). The challenge lessons are named for it (마지막 주문, 마지막 시험, 마지막 도전) |

Story lessons are rewarded through `POST /plays/{id}/complete` (`reward`); "perfect" means every
question right on the first try.

**Spoken answers.** The browser's speech recognizer (Korean, up to 5 alternatives) hears the
student; `POST /speech/parse` reads the alternatives into answer boxes (`speech.parse_spoken`:
Sino-Korean and native numbers, digits, "분의", 과/와/하고, slashes, trailing particles). The boxes
are filled and the student still presses 확인. No recognizer → no microphone button.

**Sounds.** Correct, wrong, lesson-done, and star sounds are synthesized with WebAudio (no files);
the mute switch is stored on the device.

**Not built:** hearts, leagues, gems, notifications, reminders.

## 16. Change log

- **v1.0** (shared in the group chat): principles, scope, layout, episode structure, assets, pipeline, roles.
- **v1.1** (this document): unit/genre IDs; positions `left/center/right`; `narrator` speaker;
  hints spoken by Root in the last cut; `diagrams` is a list (≤3); whole-number answers in fraction
  questions; precise rule formulas; answer returned once a question is resolved; background file path;
  `GET /catalog` for unit and genre labels; Python 3.13 instead of 3.12.
- **v1.2**: engine done, connected to the KLLM gateway with `claude-opus-5-5` (§14); final check
  codes with `path`; required rule per problem kind; `LLM_PROVIDER` with an offline `fake` provider;
  engine CLI with `compare`; everyone pushes to `main` directly (`git pull` first) instead of PRs.
- **v1.3**: emoji `props` on cuts (≤3, optional) so stories can show objects that have no image;
  prompt `gen-v3`.
- **v1.4**: genres `magic_shop` and `school_mischief` with three backgrounds each; optional cut
  `effect` and `sfx` and bubble `style`; up to 20 main-story cuts; check `background_outside_genre`;
  the fake provider writes each genre's backgrounds and uses the new fields; prompt `gen-v4`.
- **v1.5**: prompt `gen-v5` with a tone guide and gag example scenes (§10); warning
  `copied_example_line`; sample dialogue rewritten in that tone (same cuts, numbers, and blanks);
  demo episodes in `content/episodes/`; curriculum map in [CURRICULUM.md](CURRICULUM.md).
- **v1.6** (contest plan A): units `g5s1_frac_equiv`, `g5s2_frac_mul`, `g6s1_frac_div`;
  operations `mul`, `div`, `to_den`, `lcd`, `max` (§5) and 15 problem kinds; student questions get
  `expression` and `instruction`; check `input_type_mismatch`; prompt `gen-v7` (10–12 main cuts,
  per-unit topics); learning path, practice lessons, XP, streak, star pieces, spoken answers (§15);
  API `GET /path`, practice, `/speech/parse`, rewards on completion, generation `kinds`.
- **v1.7**: prompt `gen-v8`: story design rules (one goal per episode, the second problem follows
  from the first, a reason for every number), problem presentation (state the problem right before
  the blank, no gag in between, the blank line restates the numbers, bars of the given amounts, no
  "그건 바로… 두둥!" for methods), natural Korean, and an emoji prop for every guest who appears
  (🧚 🗿 🐈 🧑‍🏫 🧒); `notes` up to 600 characters; fraction bars in a cut stack in one column with
  equal length so equal amounts line up; demo comics regenerated with hand-designed plots.
- **v1.8**: prompt `gen-v9`: no calculation method before the blank (only what to find and what
  goes wrong if the answer is wrong; methods come in the hint and explanation scenes), a one-line
  setting in the first cut, and the fraction particle rule; warning `fraction_particle`; the first
  comic of a unit introduces its world (the shattered star and the shop in unit 1, Root hiding at
  school in unit 3); the map shows each genre's one-line setting on its unit card; the outline
  format states its 200-character field limits (a test run went over them and needed a retry).
- **v1.9**: the backend seed runs at server startup when the seed passwords are set, and demo
  comics the admin never edited (version 1) follow their files (§10); README in Korean and English.
- **v1.10**: prompt `gen-v10`: a star piece is earned by finishing the unit, so no comic hands one
  out (a playtester saw Pi get a piece the map did not show); warning `star_piece_claim`; demo
  comics end at starlight, a star map, or a piece locked until the last test; challenge lessons
  renamed 마지막 주문/시험/도전; the practice counter numbers the end-of-lesson retries apart
  ("다시 1/2"); a practice run replaced from another tab says so and leads back to the map; comic
  answer boxes take 6 characters like the API; a failed generation job tells the admin why; the
  map is one card per unit with a picture cover, the adventure's name and a worked example in
  math symbols (about 1.2 computer screens and 2–2.6 phone screens, was 5 to 7); a tap on the
  comic picture turns the page.
