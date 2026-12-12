import json

import pytest
from conftest import SAMPLE_PATH

from mathtoon_engine.__main__ import main
from mathtoon_engine.schema import Episode


@pytest.fixture(autouse=True)
def ignore_dotenv(monkeypatch):
    """Keep a developer's real .env out of the tests."""
    monkeypatch.setattr("dotenv.load_dotenv", lambda *args, **kwargs: False)


def test_check_sample(capsys):
    assert main(["check", str(SAMPLE_PATH)]) == 0
    out = capsys.readouterr().out
    assert "schema: passed" in out and "checks: passed, no issues" in out


def test_check_reports_schema_errors(tmp_path, capsys, sample_data):
    sample_data["cuts"][0]["background"] = "bg_castle"
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(sample_data, ensure_ascii=False), encoding="utf-8")
    assert main(["check", str(path)]) == 1
    assert "schema: FAILED" in capsys.readouterr().out


def test_check_reports_check_errors(tmp_path, capsys, sample_data):
    sample_data["questions"][0]["answer"] = {"whole": 0, "num": 4, "den": 6}
    path = tmp_path / "wrong.json"
    path.write_text(json.dumps(sample_data, ensure_ascii=False), encoding="utf-8")
    assert main(["check", str(path)]) == 1
    out = capsys.readouterr().out
    assert "checks: FAILED" in out and "answer_mismatch" in out


def test_grade(capsys):
    assert main(["grade", str(SAMPLE_PATH), "q1", "--num", "2", "--den", "5"]) == 0
    graded = json.loads(capsys.readouterr().out)
    assert graded == {"result": "misconception", "rule": "frac.combine_num_den"}


def test_problems(capsys):
    assert main(["problems", "--questions", "3", "--seed", "1"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert [line.split()[0] for line in lines if not line.startswith(" ")] == ["q1", "q2", "q3"]


def test_generate_with_fake_provider(tmp_path, capsys, monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "fake")
    code = main(
        ["generate", "--questions", "3", "--seed", "2", "--id", "ep-test", "--out", str(tmp_path)]
    )
    assert code == 0
    episode = Episode.model_validate_json((tmp_path / "ep-test.json").read_text(encoding="utf-8"))
    assert episode.id == "ep-test" and len(episode.questions) == 3
    result = json.loads((tmp_path / "ep-test.result.json").read_text(encoding="utf-8"))
    assert result["report"]["passed"] is True
    assert result["usage"]["calls"] == 2
    assert "checks: passed, no issues" in capsys.readouterr().out


def test_generate_failure_writes_only_the_result(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr("mathtoon_engine.llm.RETRY_DELAYS", (0.0, 0.0))
    monkeypatch.setenv("LLM_PROVIDER", "kllm")
    monkeypatch.setenv("LLM_BASE_URL", "http://127.0.0.1:1")
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_MODEL", "some-model")
    assert main(["generate", "--id", "ep-fail", "--out", str(tmp_path)]) == 1
    assert not (tmp_path / "ep-fail.json").exists()
    result = json.loads((tmp_path / "ep-fail.result.json").read_text(encoding="utf-8"))
    assert result["episode"] is None
    assert result["report"]["issues"][0]["code"] == "generation_failed"
    assert "generation_failed" in capsys.readouterr().out


def test_compare(tmp_path, capsys, monkeypatch):
    from mathtoon_engine import __main__ as cli
    from mathtoon_engine.fake_llm import FakeLLM
    from mathtoon_engine.generate import generate_episode

    for name, value in {
        "LLM_PROVIDER": "kllm",
        "LLM_BASE_URL": "http://127.0.0.1:1",
        "LLM_API_KEY": "k",
        "LLM_MODEL": "m",
    }.items():
        monkeypatch.setenv(name, value)
    seen = []

    def offline(spec, settings):
        seen.append(settings.model)
        return generate_episode(spec, client=FakeLLM())

    monkeypatch.setattr(cli, "generate_episode", offline)
    assert main(["compare", "--models", "a,b", "--seeds", "2", "--out", str(tmp_path)]) == 0
    assert sorted(seen) == ["a", "a", "b", "b"]
    (run_dir,) = tmp_path.iterdir()
    assert (run_dir / "a-s1.json").exists() and (run_dir / "b-s2.result.json").exists()
    summary = (run_dir / "summary.md").read_text(encoding="utf-8")
    assert "| a | 2/2 | 2/2 | 2.0 |" in summary and "| b | 2/2 |" in summary
    assert "| a | 2/2" in capsys.readouterr().out


def test_compare_needs_kllm(capsys, monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "fake")
    assert main(["compare", "--models", "a"]) == 1
    assert "LLM_PROVIDER=kllm" in capsys.readouterr().out


def test_problems_for_a_new_unit_with_kinds(capsys):
    args = ["problems", "--unit", "g5s1_frac_equiv", "--questions", "2", "--seed", "1"]
    assert main([*args, "--kinds", "equiv_down,compare"]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[0].startswith("q1 [equiv_down]") and "= □/" in lines[0]
    assert lines[1].startswith("q2 [compare]") and "→" in lines[1]


def test_generate_with_kinds(tmp_path, monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "fake")
    args = ["generate", "--unit", "g6s1_frac_div", "--questions", "2", "--seed", "3"]
    args += ["--kinds", "div_nat_nat,div_mixed_nat", "--id", "ep-div", "--out", str(tmp_path)]
    assert main(args) == 0
    episode = Episode.model_validate_json((tmp_path / "ep-div.json").read_text(encoding="utf-8"))
    assert [q.operation.value for q in episode.questions] == ["div", "div"]
    assert episode.questions[0].operands[0].num == 0 and episode.questions[1].operands[0].whole
