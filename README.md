# MathToon (매쓰툰)

초등 5–6학년이 **분수**를 만화로 배우는 학습 앱입니다.
만화를 한 컷씩 넘기다가 주인공의 말풍선 빈칸에 답을 넣습니다. 틀리면 **왜 틀렸는지에 맞는 장면**을 보고 다시 풉니다.

English: [README.en.md](README.en.md)

## 주요 기능

**학생**
- **학습 지도**: 4단원 × 5레슨. 앞 레슨을 끝내야 다음 레슨이 열립니다.
- **만화 레슨**: 견습 모험가 파이와 랜턴 정령 루트의 이야기입니다. 빈칸에 답을 넣으면 다음처럼 진행됩니다.
  - 맞으면 이야기가 이어지고, 분수 막대 그림으로 정답을 확인합니다.
  - 틀리면 그 실수 유형(오개념)에 맞는 장면과 힌트를 보고 한 번 더 풉니다.
  - 두 번 틀리면 해설 장면이 나옵니다.
- **연습·도전 레슨**: 코드가 만든 문제를 풀고 단계별 풀이를 봅니다.
- **음성으로 답하기**, XP, 연속 학습, 별 조각(단원 완료 보상)

**관리자(선생님)**
- AI로 새 만화 생성 → 자동 검사(오류·경고) → JSON 편집으로 검수 → 공개 또는 반려

## 설계 원칙

- **학습 중에는 AI를 부르지 않습니다.** 만화는 미리 만들고, 자동 검사와 사람 검수를 거쳐 공개합니다.
- **숫자는 코드가 만듭니다.** 문제 숫자, 정답, 오답 값, 분수 막대는 코드가 계산하고 AI는 이야기와 대사만 씁니다.
  그래서 정답이 틀릴 일이 없습니다.
- **오답은 값으로 실수 유형을 판단합니다.** 예를 들어 1/2 + 1/3을 2/5라고 답하면 "분모끼리 더한 실수"로 보고
  그에 맞는 장면을 보여 줍니다.

## 학습 범위

| 단원 | 학년 | 만화 세계 |
|---|---|---|
| 약분과 통분 | 5-1 | 신비한 가게 |
| 분수의 덧셈과 뺄셈 | 5-1 | 던전 어드벤처(조각의 미궁) |
| 분수의 곱셈 | 5-2 | 학교 대소동 |
| 분수의 나눗셈 | 6-1 | 던전 어드벤처(조각의 미궁) |

각 단원은 만화 → 연습 → 연습 → 만화 → 도전 순서입니다. 만화는 모두 10편입니다(지도 8편, 더 읽을 이야기 2편).

## 폴더 구성

| 폴더 | 내용 | 담당 |
|---|---|---|
| `engine/` | 만화 형식(스키마), 오개념 규칙, 채점, 자동 검사, AI 생성, 학습 지도와 연습 문제 | 태선 |
| `backend/` | FastAPI 서버, DB, 로그인, 생성 작업, 학습 기록 | 상호 |
| `frontend/` | Next.js 학생·관리자 화면 | Can |
| `content/` | 샘플·데모 만화, 학습 지도(`path.json`) | 태선 |
| `docs/` | 설계 결정, API, 백엔드 문서, JSON 스키마 | 모두 |

## 실행 방법

### 1. 준비물

- [uv](https://docs.astral.sh/uv/getting-started/installation/): Python 3.13을 알아서 설치합니다.
- Node 22, pnpm(`corepack enable`). pnpm이 없으면 각 명령을 `npx --yes pnpm@10.34.9 <명령>`으로 실행합니다.
- Windows에서는 한글이 없는 경로(예: `C:\mathtoon`)에 받습니다. 한글 경로에서는 Node가 비정상 종료될 수 있습니다.

### 2. 처음 한 번

```bash
git clone https://github.com/xotjsghd/Capstone_MathToon.git
cd Capstone_MathToon
cp .env.example .env
```

`.env`에서 다음 값을 바꿉니다.

- `AUTH_SECRET`: 32자 이상 임의 문자열. 만들기: `python -c "import secrets; print(secrets.token_urlsafe(48))"`
- `SEED_STUDENT_PASSWORD`, `SEED_ADMIN_PASSWORD`: 데모 계정(`demo_student`, `admin`) 비밀번호
- `LLM_PROVIDER=fake`는 그대로 둡니다. 키 없이 동작하고, AI 생성은 연습용 가짜 만화로 대신합니다.

```bash
cd frontend
pnpm install --frozen-lockfile
pnpm build
```

### 3. 실행 (터미널 2개)

```bash
# 터미널 1: 백엔드 (http://localhost:8000)
cd backend
uv run uvicorn mathtoon_backend.app:create_app --factory --host 0.0.0.0 --port 8000

# 터미널 2: 프론트 (http://localhost:3000)
cd frontend
pnpm start
```

- 백엔드는 켜질 때 DB(`backend/mathtoon.db`)를 만들고, 데모 계정과 만화 10편을 자동으로 등록합니다.
- 브라우저에서 http://localhost:3000 을 열고 `demo_student`(학생) 또는 `admin`(관리자)으로 로그인합니다.
- API 문서는 http://localhost:8000/docs 에 있습니다.

### 4. `git pull`로 새 버전을 받은 뒤

- **백엔드**: 다시 켜기만 하면 새 만화와 고쳐진 만화가 자동으로 반영됩니다.
  관리자가 화면에서 고친 만화와 학습 기록은 그대로 남습니다.
- **프론트**: `pnpm build`를 다시 한 뒤 `pnpm start` 합니다.
  개발 중에는 `pnpm dev`를 쓰면 저장할 때마다 바로 반영되어 빌드가 필요 없습니다.
- 패키지가 바뀌었으면 `pnpm install --frozen-lockfile`을 합니다. Python 쪽은 `uv run`이 알아서 맞춥니다.

### 5. 시연할 때

- 크롬이나 엣지로 http://localhost:3000 을 엽니다. 음성으로 답하기(마이크)는 이 주소에서만 됩니다.
- 학습 기록과 관리자가 만든·고친 만화는 각 컴퓨터의 DB에만 남고, git으로 공유되지 않습니다.
- 처음 상태로 시작하려면 백엔드를 끄고 `backend/mathtoon.db`를 지운 뒤 다시 켭니다.
  데모 계정과 만화 10편이 새로 등록됩니다.
- 휴대폰으로 보여 주려면
  - 휴대폰을 노트북과 같은 와이파이에 연결하고 `http://<노트북 IP>:3000`을 엽니다.
    IP는 Windows에서 `ipconfig`의 IPv4 주소, Mac에서 시스템 설정 → Wi-Fi → 세부사항에 있습니다.
  - 열리지 않으면 Windows 방화벽에서 Node.js를 허용합니다(처음 켤 때 뜨는 창에서 "액세스 허용").
  - 기기끼리 연결을 막는 와이파이(학교 와이파이 등)에서는 열리지 않을 수 있습니다. 이때는 노트북을 휴대폰 핫스팟에 연결합니다.
  - 휴대폰에서는 마이크가 동작하지 않습니다. 브라우저가 https가 아닌 주소에서는 마이크를 막기 때문입니다.

### 6. 참고

- 백엔드는 워커 1개로 실행합니다. AI 생성 작업이 서버 안에서 돌기 때문입니다.
  생성 중에는 `--reload`를 쓰지 말고, 재시작하면 진행 중이던 생성 작업은 실패로 표시됩니다.
- 프론트는 `/api/*` 요청을 `BACKEND_URL`(기본값 `http://localhost:8000`)로 넘깁니다.
  다른 주소를 쓰려면 지정하고 다시 빌드합니다: `BACKEND_URL=http://192.168.0.10:8000 pnpm build`

## AI로 만화 만들기 (선택)

- `.env`에 `LLM_PROVIDER=kllm`과 본인의 `LLM_API_KEY`를 넣습니다. 키는 각자 KLLM "API Gateway" 페이지에서 만들고,
  공유하지 않습니다. 누적 비용이 `LLM_BUDGET_USD`에 닿으면 생성이 멈춥니다.
- 관리자 화면에서 단원과 장르를 골라 생성하면, 몇 분 뒤 검사 결과와 함께 검수 목록에 나타납니다.
- 명령줄로도 만들 수 있습니다: `cd engine && uv run python -m mathtoon_engine generate --questions 2 --seed 1`
  (결과는 `engine/output/`)

## 개발 명령

```bash
# engine
cd engine
uv run pytest
uv run ruff check . && uv run ruff format .
uv run python -m mathtoon_engine.export_schema    # schema.py나 샘플 만화를 바꾼 뒤
uv run python -m mathtoon_engine check ../content/sample_episode.json
uv run python -m mathtoon_engine grade ../content/sample_episode.json q1 --num 2 --den 5
uv run python -m mathtoon_engine problems --questions 3 --seed 1

# backend
cd backend
uv run pytest
uv run ruff check . && uv run ruff format --check .
uv run python -m mathtoon_backend seed    # 서버를 켜지 않고 데모 데이터만 등록·갱신

# frontend
cd frontend
pnpm lint
```

## 문서

- [docs/DECISIONS.md](docs/DECISIONS.md): 설계 결정(기준 문서)
- [docs/API.md](docs/API.md): API
- [docs/BACKEND.md](docs/BACKEND.md): 백엔드 설정, 저장 방식, 테스트
- [docs/CURRICULUM.md](docs/CURRICULUM.md): 교육과정 지도
- [frontend/README.md](frontend/README.md): 화면 구성
- [engine/src/mathtoon_engine/schema.py](engine/src/mathtoon_engine/schema.py): 만화 JSON 형식

## 작업 규칙

- `main`에 직접 push하고, push 전에는 항상 `git pull` 합니다. PR은 쓰지 않고, `git push --force`는 금지입니다.
- 자기 폴더에서만 작업합니다. 공유값(스키마, ID, API)을 바꾸면 같은 커밋에서 `docs/`도 고치고 단톡방에 공지합니다.
- `.env`는 커밋하지 않습니다.
