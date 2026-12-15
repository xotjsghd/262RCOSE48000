# MathToon

A learning app where grade 5–6 students learn **fractions** through comics.
Students read a comic one cut at a time and type the answer into a blank in the hero's speech
bubble. A wrong answer shows **a scene that matches why it was wrong**, and the student tries again.

한국어: [README.md](README.md)

## Features

**Students**
- **Learning path**: 4 units × 5 lessons. Each lesson opens after the one before it.
- **Comic lessons**: stories of Pi, an apprentice adventurer, and Root, a lantern spirit. After
  the student enters an answer in a blank:
  - Correct: the story goes on, and fraction bars show the answer.
  - Wrong: a scene and hint that match the mistake (misconception), then one more try.
  - Wrong twice: an explanation scene.
- **Practice and challenge lessons**: problems made by code, with step-by-step solutions.
- **Voice answers**, XP, streaks, and star pieces (the reward for finishing a unit).

**Admin (teacher)**
- Generate a comic with AI → automatic checks (errors and warnings) → review by editing the
  JSON → publish or reject.

## Design principles

- **No AI calls while students learn.** Comics are made in advance, checked automatically,
  reviewed by a person, and then published.
- **Code makes the numbers.** Problem numbers, answers, wrong-answer values, and fraction bars
  come from code; the AI writes only the story and dialogue, so answers are never wrong.
- **Wrong answers are classified by their value.** For example, answering 2/5 to 1/2 + 1/3 is
  read as "added the denominators", and the matching scene is shown.

## Curriculum

| Unit | Grade | Comic world |
|---|---|---|
| Simplifying and common denominators (약분과 통분) | 5-1 | Magic shop |
| Adding and subtracting fractions (분수의 덧셈과 뺄셈) | 5-1 | Dungeon adventure (the shard maze) |
| Multiplying fractions (분수의 곱셈) | 5-2 | School mischief |
| Dividing fractions (분수의 나눗셈) | 6-1 | Dungeon adventure (the shard maze) |

Each unit goes comic → practice → practice → comic → challenge. There are 10 comics in all: 8 on
the path and 2 extra stories.

## Layout

| Path | What | Owner |
|---|---|---|
| `engine/` | Comic format (schema), misconception rules, grading, checks, AI generation, learning path and practice problems | Taesun |
| `backend/` | FastAPI server, DB, login, generation jobs, learning records | Sangho |
| `frontend/` | Next.js student and admin screens | Can |
| `content/` | Sample and demo comics, learning path (`path.json`) | Taesun |
| `docs/` | Decisions, API, backend notes, JSON Schema | everyone |

## How to run

### 1. Requirements

- [uv](https://docs.astral.sh/uv/getting-started/installation/), which installs Python 3.13 by itself.
- Node 22 and pnpm (`corepack enable`). Without pnpm, run each command as
  `npx --yes pnpm@10.34.9 <command>`.
- On Windows, clone into a path without Korean characters (for example `C:\mathtoon`). Node can
  crash on a Korean path.

### 2. First time only

```bash
git clone https://github.com/xotjsghd/Capstone_MathToon.git
cd Capstone_MathToon
cp .env.example .env
```

In `.env`, change these values:

- `AUTH_SECRET`: a random string of at least 32 characters. Make one with
  `python -c "import secrets; print(secrets.token_urlsafe(48))"`
- `SEED_STUDENT_PASSWORD`, `SEED_ADMIN_PASSWORD`: passwords for the demo accounts
  (`demo_student`, `admin`)
- Keep `LLM_PROVIDER=fake`. It works without a key; AI generation makes practice placeholder comics.

```bash
cd frontend
pnpm install --frozen-lockfile
pnpm build
```

### 3. Run (two terminals)

```bash
# Terminal 1: backend (http://localhost:8000)
cd backend
uv run uvicorn mathtoon_backend.app:create_app --factory --host 0.0.0.0 --port 8000

# Terminal 2: frontend (http://localhost:3000)
cd frontend
pnpm start
```

- On startup the backend creates the DB (`backend/mathtoon.db`) and registers the demo accounts
  and the 10 comics.
- Open http://localhost:3000 and log in as `demo_student` (student) or `admin` (admin).
- API docs are at http://localhost:8000/docs.

### 4. After `git pull`

- **Backend**: restart it. New and changed comics come in automatically. Comics the admin edited
  on screen and learning records stay as they are.
- **Frontend**: run `pnpm build` again, then `pnpm start`. While developing, `pnpm dev` shows
  changes on save and needs no build.
- If packages changed, run `pnpm install --frozen-lockfile`. On the Python side, `uv run` keeps
  packages in sync by itself.

### 5. For a demo

- Open http://localhost:3000 in Chrome or Edge. Answering by voice (the microphone) works only at
  this address.
- Learning records and comics the admin made or edited stay in each computer's DB; git does not
  share them.
- To start from a clean state, stop the backend, delete `backend/mathtoon.db`, and start it again.
  The demo accounts and the 10 comics are registered again.
- To show it on a phone:
  - Connect the phone to the same Wi-Fi as the laptop and open `http://<laptop IP>:3000`.
    On Windows the IP is the IPv4 address from `ipconfig`; on a Mac it is in System Settings →
    Wi-Fi → Details.
  - If it does not open, allow Node.js through the Windows firewall ("Allow access" in the window
    that appears on first start).
  - Wi-Fi that blocks devices from reaching each other (such as school Wi-Fi) may not work. Then
    connect the laptop to the phone's hotspot.
  - The microphone does not work on the phone: browsers block it on addresses that are not https.

### 6. Notes

- Run the backend with one worker: AI generation runs inside the server. Avoid `--reload` during
  generation; a restart marks unfinished generation jobs as failed.
- The frontend forwards `/api/*` to `BACKEND_URL` (default `http://localhost:8000`). To use
  another address, set it and build again: `BACKEND_URL=http://192.168.0.10:8000 pnpm build`

## Making comics with AI (optional)

- In `.env`, set `LLM_PROVIDER=kllm` and your own `LLM_API_KEY`. Each member makes their own key
  on the KLLM "API Gateway" page and does not share it. Generation stops once the total cost
  reaches `LLM_BUDGET_USD`.
- In the admin screen, pick a unit and genre and generate. A few minutes later the comic shows up
  in the review list with its check results.
- From the command line: `cd engine && uv run python -m mathtoon_engine generate --questions 2 --seed 1`
  (output in `engine/output/`)

## Development commands

```bash
# engine
cd engine
uv run pytest
uv run ruff check . && uv run ruff format .
uv run python -m mathtoon_engine.export_schema    # after changing schema.py or the sample comic
uv run python -m mathtoon_engine check ../content/sample_episode.json
uv run python -m mathtoon_engine grade ../content/sample_episode.json q1 --num 2 --den 5
uv run python -m mathtoon_engine problems --questions 3 --seed 1

# backend
cd backend
uv run pytest
uv run ruff check . && uv run ruff format --check .
uv run python -m mathtoon_backend seed    # register or refresh demo data without starting the server

# frontend
cd frontend
pnpm lint
```

## Documents

- [docs/DECISIONS.md](docs/DECISIONS.md): design decisions (the reference document)
- [docs/API.md](docs/API.md): API
- [docs/BACKEND.md](docs/BACKEND.md): backend configuration, storage, tests
- [docs/CURRICULUM.md](docs/CURRICULUM.md): curriculum map
- [frontend/README.md](frontend/README.md): screens
- [engine/src/mathtoon_engine/schema.py](engine/src/mathtoon_engine/schema.py): comic JSON format

## Workflow

- Push to `main` directly, and run `git pull` before every push. No PRs; `git push --force` is
  not allowed.
- Work only in your own folder. If you change anything shared (schema, IDs, API), update `docs/`
  in the same commit and post a note in the group chat.
- Do not commit `.env`.
