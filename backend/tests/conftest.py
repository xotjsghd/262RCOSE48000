import pymupdf
import pytest

from app import store
from pipeline import budget, generate


@pytest.fixture(autouse=True)
def isolated_data(tmp_path, monkeypatch):
    """테스트마다 빈 저장소를 쓴다. 실제 backend/data는 건드리지 않는다."""
    monkeypatch.setattr(store, "DOCS_DIR", tmp_path / "documents")
    monkeypatch.setattr(store, "SETS_DIR", tmp_path / "sets")
    monkeypatch.setattr(generate, "CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(budget, "USAGE_FILE", tmp_path / "usage.jsonl")
    return tmp_path


LECTURE = [
    ["프로세스와 스레드", "- 프로세스는 실행 중인 프로그램으로 독립된 메모리 공간을 가진다",
     "- 스레드는 프로세스 안의 실행 흐름으로 코드와 데이터 영역을 공유한다"],
    ["경쟁 상태", "- 여러 스레드가 공유 데이터를 동시에 수정하면 결과가 실행 순서에 따라 달라진다",
     "- 임계 구역에는 한 번에 하나의 스레드만 들어가도록 상호 배제를 보장해야 한다"],
    ["교착 상태", "- 두 프로세스가 서로가 가진 자원을 기다리며 영원히 진행하지 못하는 상태이다",
     "- 상호 배제, 점유 대기, 비선점, 순환 대기 조건이 모두 성립할 때 발생한다"],
    [],  # 텍스트 없는 쪽(스캔본 흉내)
]


@pytest.fixture
def lecture_pdf(tmp_path) -> bytes:
    doc = pymupdf.open()
    for lines in LECTURE:
        page = doc.new_page()
        y = 72
        for line in lines:
            page.insert_text((60, y), line, fontname="korea", fontsize=14)
            y += 30
    return doc.tobytes()
