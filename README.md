# ReCall

강의자료(PDF)로 핵심 개념과 연습 문제를 만들고, 틀린 문제의 근거를 원본 슬라이드에서 바로 확인하는 복습 서비스.
계획서: `docs/프로젝트 계획서_ReCall_수정본.docx` · API 약속: [`docs/contract.md`](docs/contract.md)

## 지금 되는 것 (10/13 중간점검 범위)

PDF 업로드 → 학습 범위 선택 → 핵심 개념 요약 → 4지선다 최대 10문항 → 풀이·채점·해설 → 원본 슬라이드에서 근거 문장 강조 → 오답·헷갈린 개념(되묻기 복습 후보) 정리

- 문항은 정답 근거 문장이 해당 쪽 원문에 실제로 있는지 코드로 검사한 뒤에만 보여 준다. 10개가 안 되면 확보한 문항만 주고 이유를 안내한다.
- 개념마다 정의·이유·적용 평가 기준을 원문 근거와 함께 만들어 둔다 (10/14 이후 되묻기 복습에서 사용).
- 정답은 서버에만 있고, 답을 제출한 문항에만 정답·해설·근거를 돌려준다.

## 실행

필요한 것: Python 3.10+, Node.js 20+

```bash
# 백엔드 (http://localhost:8000)
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt     # Windows: .venv\Scripts\pip
cp .env.example .env                          # ANTHROPIC_API_KEY 입력 (없으면 RECALL_MOCK_GENERATION=1)
.venv/bin/uvicorn app.main:app --reload --port 8000

# 프론트엔드 (http://localhost:3000)
cd frontend
npm install
npm run dev
```

API 키 없이 화면을 개발하려면 `backend/.env`에 `RECALL_MOCK_GENERATION=1`을 두면 된다. 원문 문장으로 `[예시 문항]`을 만든다.

## 테스트

```bash
cd backend && .venv/bin/python -m pytest -q     # 검사·생성(가짜 API)·API 흐름
cd frontend && npm run build                    # 타입 검사 + 빌드
```

샘플 강의자료(`docs/02.산학캡스톤디자인.pdf`)로 추출을 확인하는 테스트도 함께 돈다. 이 저장소는 비공개로 유지한다 — 공개로 바꾸기 전에 강의자료 공개 허가를 확인하고 PDF를 기록에서 지울 것.

## 구조

```
backend/pipeline/   extract.py  PDF → 쪽별 텍스트·도식 여부·글자 위치(형광펜)
                    generate.py 개념·평가 기준·문항 생성 (Claude API, 캐시, 지출 한도)
                    check.py    형식·인용 검사
                    budget.py   토큰 사용량 기록과 지출 한도
backend/app/        main.py     FastAPI 엔드포인트,  store.py 파일 저장소
frontend/app/       /                  업로드·자료 목록
                    /documents/[id]    쪽 썸네일·학습 범위 선택
                    /sets/[id]         개념 요약 → 풀이 → 결과
docs/contract.md    API·데이터 형식
```

## 아직 안 된 것 (계획서 일정)

- 10/14~: 오답 개념 한 개 되묻기·후속 질문·기준별 피드백·대화 저장
- Supabase(DB·파일·인증)로 저장소 이전, 배포
- 도식 쪽 이미지 설명(비전), 별도 검토 단계(정답·근거 일치 LLM 검토), 오류 신고
