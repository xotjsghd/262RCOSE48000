# ReCall API 약속 (중간점검 기준)

서버 `http://localhost:8000`, 모든 경로는 `/api`로 시작한다. 오류는 `{"detail": "사용자에게 보여 줄 한국어 메시지"}`.
> EN: All endpoints are under `/api`. Errors are `{"detail": message}` (Korean, user-facing).

## 문서

| 요청 | 응답 |
|---|---|
| `POST /api/documents` (multipart, 필드 `file`) | `201` 문서. 업로드 요청 안에서 추출까지 끝난다. `400`: PDF 아님, 50쪽·20MB 초과, 암호 PDF |
| `GET /api/documents` | `{"documents": [문서...]}` 최신순 |
| `GET /api/documents/{id}` | 문서 |
| `GET /api/documents/{id}/pages/{n}` | `{"document_id", "page", "text", "skip_reason"}` |
| `GET /api/documents/{id}/pages/{n}/image?w=240\|1200` | PNG (썸네일 / 원문 보기) |
| `GET /api/documents/{id}/pages/{n}/highlight?start=&end=` | `{"page", "boxes": [[x0,y0,x1,y1], ...]}` 쪽 텍스트 [start,end) 구간의 위치, 쪽 크기 대비 0~1 |

문서:
```json
{ "id": "doc_1a2b3c4d5e6f", "filename": "os.pdf", "page_count": 16, "text_pages": 16,
  "created_at": "2026-10-11T18:00:00+09:00",
  "pages": [{ "page": 1, "title": "첫 줄", "has_text": true, "has_figure": false, "skip_reason": null }] }
```

## 문제 세트 (학습 범위 하나 = 세트 하나)

| 요청 | 응답 |
|---|---|
| `POST /api/documents/{id}/sets` `{"start_page", "end_page"}` | `202` 세트(`queued`). 백그라운드에서 생성 |
| `GET /api/documents/{id}/sets` | `{"sets": [{id, start_page, end_page, status, created_at}]}` |
| `GET /api/sets/{id}` | 세트. 화면은 `queued`/`processing`이면 2초마다 다시 조회 |
| `POST /api/sets/{id}/retry` | `202` 실패한 세트만 다시 생성 (`409`: 실패 상태가 아님) |
| `POST /api/sets/{id}/attempts` `{"question_id", "choice"}` | 결과. 첫 제출만 기록 |
| `PATCH /api/sets/{id}/attempts/{qid}` `{"confused"}` | 결과 (헷갈림 표시) |
| `GET /api/sets/{id}/summary` | 점수와 되묻기 복습 후보 개념 |

`status`: `queued` → `processing` → `done` / `failed`(`error`에 사유)

세트 (정답·해설은 풀기 전에 보내지 않는다):
```json
{ "id": "set_...", "document_id": "doc_...", "filename": "os.pdf", "start_page": 1, "end_page": 16,
  "status": "done", "error": null, "notice": "원문 근거를 확인한 문항이 8개라 8문항만 제공합니다 (...)",
  "concepts": [{ "id": "c1", "label": "스레드", "summary": "...", "page": 3 }],
  "questions": [{ "id": "q01", "concept_id": "c1", "concept": "스레드", "question": "...", "choices": ["", "", "", ""] }],
  "results": { "q01": "결과 (이미 푼 문항만)" } }
```

결과:
```json
{ "question_id": "q01", "choice": 2, "correct": false, "confused": false, "answer": 1,
  "explanation": "...", "page": 3, "evidence": "원문 근거 문장", "evidence_span": [102, 139] }
```
- `answer`, `choice`는 0부터 센다 (0~3). `page`는 1부터.
- `evidence_span`은 `GET /pages/{page}`의 `text` 기준 위치. 원본 이미지 위 강조는 `/highlight?start=&end=`로 받는다.

요약:
```json
{ "total": 10, "answered": 10, "correct": 7, "confused": 2,
  "review_candidates": [{ "concept_id": "c1", "label": "스레드", "wrong": 1, "confused": 1,
    "question_ids": ["q01"], "page": 3,
    "criteria": [{ "type": "definition", "text": "스레드의 의미를 설명한다", "page": 3 }] }] }
```
`review_candidates`: 오답 많은 순, 다음 헷갈림 많은 순, 최대 3개. `criteria.type`은 `definition`(정의)·`reason`(이유)·`application`(적용).

## 저장 (중간점검용 파일 저장, 이후 Supabase)

```
backend/data/documents/{doc_id}/  source.pdf, document.json, pages.json, renders/
backend/data/sets/{set_id}/       set.json (정답·평가 기준·검사에서 떨어진 문항 포함), attempts.json
backend/data/cache/generation/    같은 범위·모델·프롬프트의 생성 결과 재사용
backend/data/usage.jsonl          API 토큰 사용량·비용 기록
```
