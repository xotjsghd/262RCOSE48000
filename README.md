# MathToon

Interactive math comics for upper-elementary students. Students read a short comic, type the
answer into a blank in a speech bubble, and see a scene that matches the misconception behind a
wrong answer before trying again.

- Design decisions: [docs/DECISIONS.md](docs/DECISIONS.md)
- API: [docs/API.md](docs/API.md)
- Episode contract: [engine/src/mathtoon_engine/schema.py](engine/src/mathtoon_engine/schema.py)
- Sample episode: [content/sample_episode.json](content/sample_episode.json)

## Layout

| Path | What | Owner |
|---|---|---|
| `engine/` | Episode schema, misconception rules, grading, checks, LLM generation | Taesun |
| `backend/` | FastAPI API, DB, auth, generation jobs | Sangho |
| `frontend/` | Next.js student and admin screens | Can |
| `content/` | Sample episode (full and student view), demo episodes, learning path (`path.json`) | Taesun |
| `docs/` | Decisions, API, generated JSON Schema | everyone |

## Requirements

- [uv](https://docs.astral.sh/uv/getting-started/installation/) (installs Python 3.13 by itself)
- Node 22 LTS and pnpm (`corepack enable`)

## Setup

```bash
cp .env.example .env          # Python side (engine + backend); fill in values
```

### engine

```bash
cd engine
uv sync                                         # creates engine/.venv
uv run pytest                                   # tests
uv run ruff check . && uv run ruff format .     # lint and format
uv run python -m mathtoon_engine.export_schema  # after changing schema.py or the sample episode

uv run python -m mathtoon_engine generate --questions 2 --seed 1   # writes engine/output/<id>.json
uv run python -m mathtoon_engine check ../content/sample_episode.json
uv run python -m mathtoon_engine grade ../content/sample_episode.json q1 --num 2 --den 5
uv run python -m mathtoon_engine problems --questions 3 --seed 1
```

`generate` uses `LLM_PROVIDER` from `.env`: `fake` works offline with no key; `kllm` calls the
school gateway with your own key ([DECISIONS.md §14](docs/DECISIONS.md#14-llm-provider)).

### backend

In the repo-root `.env`, replace `AUTH_SECRET` with a random secret (at least 32 characters),
set `SEED_STUDENT_PASSWORD` and `SEED_ADMIN_PASSWORD`, and keep `LLM_PROVIDER=fake` for offline
development. Generate a secret with `python -c "import secrets; print(secrets.token_urlsafe(48))"`.
Do not commit the resulting `.env`.

```bash
cd backend
uv sync --locked
uv run python -m mathtoon_backend init-db       # create the initial SQLite tables
uv run python -m mathtoon_backend seed          # accounts + checked, published sample and demo episodes; repeatable
uv run uvicorn mathtoon_backend.app:create_app --factory --host 0.0.0.0 --port 8000
```

The API is under `/api/v1`, interactive OpenAPI docs under `/docs`, and the schema under
`/openapi.json`. Login as `demo_student` or `admin` with the corresponding seed password.
Frontend rewrites should forward `/api/*` to port 8000 without removing the `/api` prefix.

```bash
uv run pytest
uv run ruff check .
uv run ruff format --check .
```

Run **one Uvicorn worker**: generation uses in-process background tasks. Restarting marks
unfinished jobs as failed; the admin can submit a new job. Avoid `--reload` during generation.
See [backend runtime details](docs/BACKEND.md) for storage, configuration, and limitations.

### frontend

Start the backend first.

```bash
cd frontend
pnpm install --frozen-lockfile
pnpm lint
pnpm build                    # production build
pnpm start                    # http://localhost:3000
pnpm dev                      # or: development server with reload on save, same port
```

The browser only talks to port 3000. Requests to `/api/*` are forwarded to `BACKEND_URL`
(default `http://localhost:8000`). The value is fixed when `pnpm build` or `pnpm dev` starts, so
to use another backend, set it and build again: `BACKEND_URL=http://192.168.0.10:8000 pnpm build`.
Without a global pnpm, run each command as `npx --yes pnpm@10.34.9 <command>`.
Screens and known gaps: [frontend/README.md](frontend/README.md).

## Workflow

Push to `main` directly, and run `git pull` before every push. Work only in your own folder.
If you change anything shared (schema, IDs, API), update `docs/` in the same commit and post a
note in the group chat. Details: [docs/DECISIONS.md §12](docs/DECISIONS.md#12-workflow).
