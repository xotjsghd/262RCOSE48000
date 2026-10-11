"""ReCall API (중간점검 범위: 업로드 → 범위 선택 → 문제 생성·기본 검사 → 풀이·해설 → 원문 확인).

    cd backend && .venv/bin/uvicorn app.main:app --reload --port 8000

API 형식은 docs/contract.md를 따른다.
"""
import logging
import os
import shutil
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

from fastapi import BackgroundTasks, FastAPI, File, HTTPException, Query, UploadFile  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from fastapi.responses import Response  # noqa: E402
from pydantic import BaseModel  # noqa: E402

from app import store  # noqa: E402
from pipeline.extract import MAX_BYTES, UnsupportedPDF, extract_pages, page_highlight, render_page  # noqa: E402
from pipeline.generate import GenerationError, generate_set, settings  # noqa: E402

log = logging.getLogger("recall")
MAX_REVIEW_CONCEPTS = 3  # 계획서 2.1: 오답·헷갈린 개념 중 최대 3개를 되묻기 복습 후보로 제안


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # 서버가 꺼지는 동안 처리 중이던 생성 작업은 끝나지 않으므로 실패로 바꿔 다시 시도할 수 있게 한다.
    for s in store.list_json(store.SETS_DIR, "set.json"):
        if s["status"] in ("queued", "processing"):
            s.update(status="failed", error="서버가 다시 시작되어 생성이 중단되었습니다. 다시 시도해 주세요")
            store.write_json(store.SETS_DIR / s["id"] / "set.json", s)
    yield


app = FastAPI(title="ReCall API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get("RECALL_CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------- 문서 ----------

def _doc_or_404(doc_id: str) -> tuple[Path, dict]:
    d = store.doc_dir(doc_id)
    doc = store.read_json(d / "document.json") if d else None
    if not doc:
        raise HTTPException(404, "문서를 찾을 수 없습니다")
    return d, doc


def _page_or_404(doc: dict, page: int) -> None:
    if not 1 <= page <= doc["page_count"]:
        raise HTTPException(404, "페이지를 찾을 수 없습니다")


@app.get("/api/health")
def health():
    cfg = settings()
    return {"ok": True, "model": cfg["model"], "mock": cfg["mock"]}


@app.get("/api/documents")
def list_documents():
    return {"documents": store.list_json(store.DOCS_DIR, "document.json")}


@app.post("/api/documents", status_code=201)
def upload_document(file: UploadFile = File(...)):
    data = file.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(400, f"{MAX_BYTES // 1024 // 1024}MB 이하의 PDF만 올릴 수 있습니다")
    if not data.startswith(b"%PDF-"):
        raise HTTPException(400, "PDF 파일만 올릴 수 있습니다. PPT는 PDF로 변환해 올려 주세요")

    doc_id = store.new_id("doc")
    d = store.DOCS_DIR / doc_id
    d.mkdir(parents=True)
    pdf = d / "source.pdf"
    pdf.write_bytes(data)
    try:
        pages = extract_pages(pdf)  # 16쪽 기준 0.3초라 업로드 요청 안에서 바로 처리한다
    except UnsupportedPDF as e:
        shutil.rmtree(d, ignore_errors=True)
        raise HTTPException(400, str(e)) from e

    doc = {
        "id": doc_id,
        "filename": Path(file.filename or "document.pdf").name,
        "page_count": len(pages),
        "text_pages": sum(1 for p in pages if p["text"]),
        "created_at": store.now(),
        "pages": [{
            "page": p["page"],
            "title": p["text"].split("\n", 1)[0][:80] if p["text"] else "",
            "has_text": bool(p["text"]),
            "has_figure": p["has_figure"],
            "skip_reason": p["skip_reason"],
        } for p in pages],
    }
    store.write_json(d / "pages.json", pages)
    store.write_json(d / "document.json", doc)
    return doc


@app.get("/api/documents/{doc_id}")
def get_document(doc_id: str):
    return _doc_or_404(doc_id)[1]


@app.get("/api/documents/{doc_id}/pages/{page}")
def get_page(doc_id: str, page: int):
    d, doc = _doc_or_404(doc_id)
    _page_or_404(doc, page)
    p = store.read_json(d / "pages.json")[page - 1]
    return {"document_id": doc_id, "page": page, "text": p["text"], "skip_reason": p["skip_reason"]}


@app.get("/api/documents/{doc_id}/pages/{page}/image")
def get_page_image(doc_id: str, page: int, w: int = Query(1200, ge=120, le=1600)):
    d, doc = _doc_or_404(doc_id)
    _page_or_404(doc, page)
    w = 240 if w <= 240 else 1200  # 썸네일과 원문 보기 두 크기만 만들어 캐시한다
    cached = d / "renders" / f"{page}_{w}.png"
    if not cached.exists():
        cached.parent.mkdir(exist_ok=True)
        # 썸네일은 여러 장이 동시에 요청되므로 요청마다 다른 임시 파일에 쓰고 바꿔치기한다.
        with tempfile.NamedTemporaryFile(dir=cached.parent, suffix=".tmp", delete=False) as f:
            f.write(render_page(d / "source.pdf", page, w))
        os.replace(f.name, cached)
    return Response(cached.read_bytes(), media_type="image/png",
                    headers={"Cache-Control": "public, max-age=86400, immutable"})


@app.get("/api/documents/{doc_id}/pages/{page}/highlight")
def get_highlight(doc_id: str, page: int, start: int = Query(..., ge=0), end: int = Query(..., ge=0)):
    """쪽 텍스트 [start, end) 구간의 슬라이드 위 위치. 좌표는 쪽 크기 대비 0~1 비율."""
    d, doc = _doc_or_404(doc_id)
    _page_or_404(doc, page)
    return {"page": page, "boxes": page_highlight(d / "source.pdf", page, start, end)}


# ---------- 문제 세트 ----------

class SetRequest(BaseModel):
    start_page: int
    end_page: int


def _run_generation(set_id: str) -> None:
    path = store.SETS_DIR / set_id / "set.json"
    s = store.read_json(path)
    s["status"] = "processing"
    store.write_json(path, s)
    try:
        pages = store.read_json(store.DOCS_DIR / s["document_id"] / "pages.json")
        result = generate_set(pages[s["start_page"] - 1:s["end_page"]], set_id)
        s.update(status="done", error=None, finished_at=store.now(), **result)
    except GenerationError as e:
        s.update(status="failed", error=str(e))
    except Exception:  # 예상하지 못한 오류도 화면에는 실패로 보여 주고, 자세한 내용은 서버 로그에 남긴다
        log.exception("generation failed: %s", set_id)
        s.update(status="failed", error="문제를 만드는 중 서버 오류가 발생했습니다")
    store.write_json(path, s)


def _set_or_404(set_id: str) -> dict:
    d = store.set_dir(set_id)
    s = store.read_json(d / "set.json") if d else None
    if not s:
        raise HTTPException(404, "문제 세트를 찾을 수 없습니다")
    return s


def _reveal(q: dict, attempt: dict) -> dict:
    """풀이를 제출한 문항에만 공개하는 정답·해설·근거."""
    return {
        "question_id": q["id"], "choice": attempt["choice"], "correct": attempt["correct"],
        "confused": attempt["confused"], "answer": q["answer"], "explanation": q["explanation"],
        "page": q["page"], "evidence": q["evidence"], "evidence_span": q["evidence_span"],
    }


def _public_set(s: dict) -> dict:
    """화면에 보내는 형태. 정답·해설·평가 기준은 빼고, 이미 푼 문항만 결과를 붙인다."""
    attempts = store.read_json(store.SETS_DIR / s["id"] / "attempts.json", {})
    out = {k: s.get(k) for k in ("id", "document_id", "filename", "start_page", "end_page",
                                 "status", "error", "notice", "created_at")}
    out["concepts"] = [{k: c[k] for k in ("id", "label", "summary", "page")} for c in s.get("concepts", [])]
    out["questions"] = [{k: q[k] for k in ("id", "concept_id", "concept", "question", "choices")}
                        for q in s.get("questions", [])]
    by_id = {q["id"]: q for q in s.get("questions", [])}
    out["results"] = {qid: _reveal(by_id[qid], a) for qid, a in attempts.items() if qid in by_id}
    return out


@app.get("/api/documents/{doc_id}/sets")
def list_sets(doc_id: str):
    _doc_or_404(doc_id)
    sets = [s for s in store.list_json(store.SETS_DIR, "set.json") if s["document_id"] == doc_id]
    return {"sets": [{k: s.get(k) for k in ("id", "start_page", "end_page", "status", "created_at")} for s in sets]}


@app.post("/api/documents/{doc_id}/sets", status_code=202)
def create_set(doc_id: str, req: SetRequest, background: BackgroundTasks):
    _, doc = _doc_or_404(doc_id)
    if not 1 <= req.start_page <= req.end_page <= doc["page_count"]:
        raise HTTPException(400, f"페이지 범위는 1~{doc['page_count']} 안에서 시작 ≤ 끝이어야 합니다")
    in_range = doc["pages"][req.start_page - 1:req.end_page]
    if not any(p["has_text"] for p in in_range):
        raise HTTPException(400, "선택한 범위에 텍스트가 있는 쪽이 없습니다 (스캔본은 지원하지 않습니다)")

    set_id = store.new_id("set")
    s = {"id": set_id, "document_id": doc_id, "filename": doc["filename"],
         "start_page": req.start_page, "end_page": req.end_page,
         "status": "queued", "error": None, "notice": None, "created_at": store.now()}
    store.write_json(store.SETS_DIR / set_id / "set.json", s)
    background.add_task(_run_generation, set_id)
    return _public_set(s)


@app.get("/api/sets/{set_id}")
def get_set(set_id: str):
    return _public_set(_set_or_404(set_id))


@app.post("/api/sets/{set_id}/retry", status_code=202)
def retry_set(set_id: str, background: BackgroundTasks):
    """실패한 생성만 다시 요청한다(계획서: 실패한 작업만 다시 요청). 완료된 응답은 캐시에서 재사용된다."""
    s = _set_or_404(set_id)
    if s["status"] != "failed":
        raise HTTPException(409, "실패한 문제 세트만 다시 시도할 수 있습니다")
    s.update(status="queued", error=None)
    store.write_json(store.SETS_DIR / set_id / "set.json", s)
    background.add_task(_run_generation, set_id)
    return _public_set(s)


class AttemptRequest(BaseModel):
    question_id: str
    choice: int
    confused: bool = False


class ConfusedRequest(BaseModel):
    confused: bool


def _question_or_404(s: dict, qid: str) -> dict:
    if s["status"] != "done":
        raise HTTPException(409, "문제가 아직 준비되지 않았습니다")
    q = next((q for q in s["questions"] if q["id"] == qid), None)
    if not q:
        raise HTTPException(404, "문항을 찾을 수 없습니다")
    return q


@app.post("/api/sets/{set_id}/attempts")
def submit_attempt(set_id: str, req: AttemptRequest):
    """객관식은 서버에 저장한 정답으로 채점한다. 첫 제출만 기록한다(최초 풀이 기준)."""
    s = _set_or_404(set_id)
    q = _question_or_404(s, req.question_id)
    if not 0 <= req.choice <= 3:
        raise HTTPException(400, "선택지 번호는 0~3입니다")
    path = store.SETS_DIR / set_id / "attempts.json"
    with store.lock:
        attempts = store.read_json(path, {})
        if q["id"] not in attempts:
            attempts[q["id"]] = {"choice": req.choice, "correct": req.choice == q["answer"],
                                 "confused": req.confused, "answered_at": store.now()}
            store.write_json(path, attempts)
    return _reveal(q, attempts[q["id"]])


@app.patch("/api/sets/{set_id}/attempts/{question_id}")
def mark_confused(set_id: str, question_id: str, req: ConfusedRequest):
    """맞혔어도 헷갈렸다고 표시할 수 있다(계획서 2.1)."""
    s = _set_or_404(set_id)
    q = _question_or_404(s, question_id)
    path = store.SETS_DIR / set_id / "attempts.json"
    with store.lock:
        attempts = store.read_json(path, {})
        if q["id"] not in attempts:
            raise HTTPException(409, "먼저 문제를 풀어 주세요")
        attempts[q["id"]]["confused"] = req.confused
        store.write_json(path, attempts)
    return _reveal(q, attempts[q["id"]])


@app.get("/api/sets/{set_id}/summary")
def get_summary(set_id: str):
    """풀이 결과와 되묻기 복습 후보 개념(오답 우선, 다음 헷갈림, 최대 3개)."""
    s = _set_or_404(set_id)
    if s["status"] != "done":
        raise HTTPException(409, "문제가 아직 준비되지 않았습니다")
    attempts = store.read_json(store.SETS_DIR / set_id / "attempts.json", {})
    concepts = {c["id"]: c for c in s["concepts"]}
    flagged: dict[str, dict] = {}
    for q in s["questions"]:
        a = attempts.get(q["id"])
        if not a or (a["correct"] and not a["confused"]):
            continue
        f = flagged.setdefault(q["concept_id"], {"concept_id": q["concept_id"], "label": q["concept"],
                                                 "wrong": 0, "confused": 0, "question_ids": []})
        f["wrong"] += not a["correct"]
        f["confused"] += a["confused"]
        f["question_ids"].append(q["id"])
    candidates = sorted(flagged.values(), key=lambda f: (-f["wrong"], -f["confused"]))[:MAX_REVIEW_CONCEPTS]
    for f in candidates:
        c = concepts.get(f["concept_id"], {})
        f["page"] = c.get("page")
        f["criteria"] = [{"type": cr["type"], "text": cr["text"], "page": cr["page"]} for cr in c.get("criteria", [])]
    return {
        "total": len(s["questions"]),
        "answered": len(attempts),
        "correct": sum(1 for a in attempts.values() if a["correct"]),
        "confused": sum(1 for a in attempts.values() if a["confused"]),
        "review_candidates": candidates,
    }
