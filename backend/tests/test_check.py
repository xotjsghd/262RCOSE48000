from pipeline.check import check_criterion, check_question, find_span

TEXT = "공학자의 기본 소양\n- 공학자의 소임 : 지식을 실행하는 것, 즉 ‘하는 것(to do)’\n- 다음 줄"
PAGES = {4: TEXT, 5: ""}


def test_find_span_exact_and_normalized():
    ev = "공학자의 소임 : 지식을 실행하는 것"
    s, e = find_span(TEXT, ev)
    assert TEXT[s:e] == ev
    # 띄어쓰기·따옴표 모양이 달라도 찾고, 위치는 원문 기준이다.
    s, e = find_span(TEXT, "공학자의소임 : 지식을실행하는것, 즉 '하는 것(to do)'")
    assert TEXT[s:e] == "공학자의 소임 : 지식을 실행하는 것, 즉 ‘하는 것(to do)’"
    assert find_span(TEXT, "원문에 없는 문장입니다") is None


def _q(**kw):
    q = {"question": "Q", "choices": ["a", "b", "c", "d"], "answer": 1, "explanation": "E",
         "page": 4, "evidence": "지식을 실행하는 것"}
    q.update(kw)
    return q


def test_question_passes():
    reasons, span = check_question(_q(), PAGES)
    assert reasons == [] and TEXT[span[0]:span[1]] == "지식을 실행하는 것"


def test_question_failures():
    assert "중복된 선택지가 있음" in check_question(_q(choices=["a", "A", "c", "d"]), PAGES)[0]
    assert "선택지가 4개가 아님(3개)" in check_question(_q(choices=["a", "b", "c"]), PAGES)[0]
    assert "정답 번호가 0~3 범위를 벗어남" in check_question(_q(answer=4), PAGES)[0]
    assert "정답 번호가 0~3 범위를 벗어남" in check_question(_q(answer=True), PAGES)[0]
    assert "근거 페이지가 학습 범위에 없음" in check_question(_q(page=9), PAGES)[0]
    assert "근거 문장이 없거나 너무 짧음" in check_question(_q(evidence="소임"), PAGES)[0]
    assert "근거 문장이 해당 페이지 원문에 없음" in check_question(_q(evidence="자료에 없는 근거 문장"), PAGES)[0]


def test_criterion():
    ok = {"type": "definition", "text": "소임을 설명한다", "page": 4, "evidence": "지식을 실행하는 것"}
    assert check_criterion(ok, PAGES)[0] == []
    assert "기준 종류가 정의·이유·적용이 아님" in check_criterion({**ok, "type": "x"}, PAGES)[0]
