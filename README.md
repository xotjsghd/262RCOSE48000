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
| `content/` | Sample episode (full and student view) | Taesun |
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

_To be filled in by the backend owner (install, migrate, seed, run on port 8000)._

### frontend

_To be filled in by the frontend owner (install, `frontend/.env.local`, run on port 3000)._

## Workflow

Push to `main` directly, and run `git pull` before every push. Work only in your own folder.
If you change anything shared (schema, IDs, API), update `docs/` in the same commit and post a
note in the group chat. Details: [docs/DECISIONS.md §12](docs/DECISIONS.md#12-workflow).
