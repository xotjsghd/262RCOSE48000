from pathlib import Path

import pytest

from pipeline.extract import extract_pages, page_highlight

SAMPLE = Path(__file__).resolve().parents[2] / "docs" / "02.산학캡스톤디자인.pdf"


@pytest.mark.skipif(not SAMPLE.exists(), reason="샘플 강의자료(저장소에 올리지 않음)가 없음")
def test_sample_lecture():
    pages = extract_pages(SAMPLE)
    assert len(pages) == 16
    p4 = pages[3]["text"]
    assert p4.startswith("공학자의 기본 소양")  # 제목 띄어쓰기 복원
    ev = "공학자의 소임 : 지식을 실행하는 것, 즉 ‘하는 것(to do)’"
    s = p4.index(ev)
    boxes = page_highlight(SAMPLE, 4, s, s + len(ev))
    assert len(boxes) == 1
    x0, y0, x1, y1 = boxes[0]
    assert 0.1 < x0 < 0.12 and 0.44 < y0 < 0.46 and 0.54 < x1 < 0.56
    # 도식: 벡터 순서도(7, 14쪽), 글자가 이미지로 들어간 쪽(5쪽)
    assert "vector" in pages[6]["figure_kinds"] and "vector" in pages[13]["figure_kinds"]
    assert pages[4]["has_figure"]
