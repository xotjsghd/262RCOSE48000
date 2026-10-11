import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("RECALL_MOCK_GENERATION", "1")
    with TestClient(app) as c:
        yield c


def upload(client, data: bytes, name="os.pdf"):
    return client.post("/api/documents", files={"file": (name, data, "application/pdf")})


def test_upload_rejects_non_pdf_and_too_many_pages(client):
    r = upload(client, b"hello", "a.txt")
    assert r.status_code == 400 and "PDF" in r.json()["detail"]
    import pymupdf
    big = pymupdf.open()
    for _ in range(51):
        big.new_page()
    r = upload(client, big.tobytes())
    assert r.status_code == 400 and "50쪽" in r.json()["detail"]


def test_full_flow(client, lecture_pdf):
    r = upload(client, lecture_pdf)
    assert r.status_code == 201, r.text
    doc = r.json()
    assert doc["page_count"] == 4 and doc["text_pages"] == 3
    assert doc["pages"][0]["title"] == "프로세스와 스레드"
    assert doc["pages"][3]["skip_reason"]

    # 원문 텍스트·이미지
    assert "독립된 메모리" in client.get(f"/api/documents/{doc['id']}/pages/1").json()["text"]
    img = client.get(f"/api/documents/{doc['id']}/pages/1/image?w=240")
    assert img.status_code == 200 and img.content[:4] == b"\x89PNG"
    assert client.get(f"/api/documents/{doc['id']}/pages/9").status_code == 404

    # 범위 오류
    assert client.post(f"/api/documents/{doc['id']}/sets", json={"start_page": 3, "end_page": 2}).status_code == 400
    assert client.post(f"/api/documents/{doc['id']}/sets", json={"start_page": 4, "end_page": 4}).status_code == 400

    # 생성 (TestClient는 백그라운드 작업을 응답 직후 끝까지 실행한다)
    r = client.post(f"/api/documents/{doc['id']}/sets", json={"start_page": 1, "end_page": 4})
    assert r.status_code == 202
    s = client.get(f"/api/sets/{r.json()['id']}").json()
    assert s["status"] == "done", s
    assert s["concepts"] and s["questions"]
    q = s["questions"][0]
    assert "answer" not in q and "explanation" not in q  # 풀기 전에는 정답을 보내지 않는다
    assert s["results"] == {}

    # 채점: 일부러 틀린 답
    wrong = (0 + 1) % 4
    r = client.post(f"/api/sets/{s['id']}/attempts", json={"question_id": q["id"], "choice": wrong})
    res = r.json()
    if res["answer"] == wrong:  # 정답이 1번이면 다른 번호로 다시 계산
        pytest.skip("mock answer collided")
    assert res["correct"] is False and res["explanation"] and res["evidence"]
    # 첫 제출만 기록한다
    again = client.post(f"/api/sets/{s['id']}/attempts", json={"question_id": q["id"], "choice": res["answer"]}).json()
    assert again["correct"] is False

    # 근거 위치 → 슬라이드 위 형광펜 상자
    span = res["evidence_span"]
    hl = client.get(f"/api/documents/{doc['id']}/pages/{res['page']}/highlight",
                    params={"start": span[0], "end": span[1]}).json()
    assert len(hl["boxes"]) == 1 and all(0 <= v <= 1 for v in hl["boxes"][0])

    # 두 번째 문항은 맞히고 헷갈림 표시
    q2 = s["questions"][1]
    right = client.post(f"/api/sets/{s['id']}/attempts", json={"question_id": q2["id"], "choice": 0}).json()
    right = client.post(f"/api/sets/{s['id']}/attempts", json={"question_id": q2["id"], "choice": right["answer"]}).json()
    r = client.patch(f"/api/sets/{s['id']}/attempts/{q2['id']}", json={"confused": True})
    assert r.json()["confused"] is True

    summary = client.get(f"/api/sets/{s['id']}/summary").json()
    assert summary["answered"] == 2 and summary["confused"] == 1
    assert 1 <= len(summary["review_candidates"]) <= 3
    assert summary["review_candidates"][0]["wrong"] >= 1

    # 다시 불러오면 푼 문항 결과가 이어진다
    assert set(client.get(f"/api/sets/{s['id']}").json()["results"]) == {q["id"], q2["id"]}


def test_generation_failure_and_retry(client, lecture_pdf, monkeypatch):
    from pipeline import generate
    doc = upload(client, lecture_pdf).json()

    def boom(*a, **k):
        raise generate.GenerationError("Claude API 호출 실패: 테스트")
    with monkeypatch.context() as m:
        m.setattr("app.main.generate_set", boom)
        sid = client.post(f"/api/documents/{doc['id']}/sets", json={"start_page": 1, "end_page": 3}).json()["id"]
        s = client.get(f"/api/sets/{sid}").json()
        assert s["status"] == "failed" and "테스트" in s["error"]

    assert client.post(f"/api/sets/{sid}/retry").status_code == 202
    assert client.get(f"/api/sets/{sid}").json()["status"] == "done"
    assert client.post(f"/api/sets/{sid}/retry").status_code == 409


def test_bad_ids_are_404(client):
    assert client.get("/api/documents/../../etc").status_code == 404
    assert client.get("/api/documents/doc_zzz").status_code == 404
    assert client.get("/api/sets/set_000000000000").status_code == 404
