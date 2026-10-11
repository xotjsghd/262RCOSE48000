import json
import types

import pytest

from pipeline import budget, generate

PAGES = [
    {"page": 1, "text": "스레드\n스레드는 프로세스 안의 실행 흐름으로 코드와 데이터 영역을 공유한다", "skip_reason": None},
    {"page": 2, "text": "경쟁 상태\n여러 스레드가 공유 데이터를 동시에 수정하면 결과가 달라진다", "skip_reason": None},
]


def model_output(n_good=12, n_bad=2):
    q = {"concept_id": "c1", "page": 1, "question": "스레드가 공유하는 것은?",
         "choices": ["코드와 데이터 영역", "레지스터", "스택", "프로그램 카운터"], "answer": 0,
         "explanation": "1쪽에 따르면 스레드는 코드와 데이터 영역을 공유한다.",
         "evidence": "코드와 데이터 영역을 공유한다"}
    bad = {**q, "evidence": "자료에 없는 근거 문장입니다"}
    return {
        "concepts": [{"id": "c1", "label": "스레드", "summary": "실행 흐름", "page": 1, "criteria": [
            {"type": "definition", "text": "스레드의 의미를 설명한다", "page": 1, "evidence": "프로세스 안의 실행 흐름"},
            {"type": "reason", "text": "근거 없는 기준", "page": 2, "evidence": "자료에 없는 근거 문장입니다"}]}],
        "questions": [q] * n_good + [bad] * n_bad,
    }


class FakeStream:
    def __init__(self, response):
        self.response = response
    def __enter__(self):
        return self
    def __exit__(self, *a):
        return False
    def get_final_message(self):
        return self.response


@pytest.fixture
def fake_api(monkeypatch):
    calls = []
    state = {"stop": "end_turn", "data": model_output()}

    class FakeClient:
        def __init__(self, **kw):
            self.beta = types.SimpleNamespace(messages=types.SimpleNamespace(stream=self.stream))
        def stream(self, **kw):
            calls.append(kw)
            assert kw["fallbacks"] == "default" and kw["output_config"]["format"]["type"] == "json_schema"
            assert "<page number=\"1\">" in kw["messages"][0]["content"]
            return FakeStream(types.SimpleNamespace(
                stop_reason=state["stop"], model="claude-opus-5-5",
                content=[types.SimpleNamespace(type="thinking"),
                         types.SimpleNamespace(type="text", text=json.dumps(state["data"]))],
                usage=types.SimpleNamespace(input_tokens=10_000, output_tokens=5_000)))
    monkeypatch.setattr(generate.anthropic, "Anthropic", FakeClient)
    monkeypatch.delenv("RECALL_MOCK_GENERATION", raising=False)
    return calls, state


def test_generate_checks_caches_and_records_cost(fake_api):
    calls, _ = fake_api
    r = generate.generate_set(PAGES, "set_test")
    assert len(r["questions"]) == 10 and r["notice"] is None
    assert [q["id"] for q in r["questions"]][:2] == ["q01", "q02"]
    assert len(r["rejected"]) == 2 and "원문에 없음" in r["rejected"][0]["reasons"][0]
    c = r["concepts"][0]
    assert len(c["criteria"]) == 1 and len(c["dropped_criteria"]) == 1  # 근거 없는 기준은 제외
    assert r["meta"]["model_used"] == "claude-opus-5-5" and not r["meta"]["cached"]
    assert budget.spent_usd() == pytest.approx((10_000 * 4 + 5_000 * 20) / 1e6)

    again = generate.generate_set(PAGES, "set_test2")
    assert again["meta"]["cached"] and len(calls) == 1  # 같은 범위는 API를 다시 부르지 않는다


def test_fewer_than_ten_gives_notice(fake_api):
    _, state = fake_api
    state["data"] = model_output(n_good=4, n_bad=3)
    r = generate.generate_set(PAGES, "s")
    assert len(r["questions"]) == 4 and "4문항만" in r["notice"]


def test_refusal_and_spend_limit(fake_api, monkeypatch):
    _, state = fake_api
    state["stop"] = "refusal"
    with pytest.raises(generate.GenerationError, match="거절"):
        generate.generate_set(PAGES, "s")
    monkeypatch.setenv("RECALL_SPEND_LIMIT_USD", "0")
    with pytest.raises(generate.GenerationError, match="지출 한도"):
        generate.generate_set([{**PAGES[0], "text": PAGES[0]["text"] + " "}], "s")


def test_selection_spreads_over_concepts():
    qs = [{"concept_id": c, "n": i} for i, c in enumerate("aaaaaabbbcc")]
    picked = generate._spread_over_concepts(qs, 6)
    assert [q["concept_id"] for q in picked] == ["a", "a", "b", "b", "c", "c"]
    assert [q["n"] for q in picked] == sorted(q["n"] for q in picked)  # 원래 순서 유지
    assert generate._spread_over_concepts(qs[:3], 6) == qs[:3]
