"""PDF → 쪽별 텍스트 + 도식 유무. API를 부르지 않는다."""
import sys
from collections import Counter
from pathlib import Path

import pymupdf

# 계획서 1.4 초기 입력 범위: 문서당 50페이지·20MB 이하
MAX_PAGES = 50
MAX_BYTES = 20 * 1024 * 1024

# 글자 사이 간격이 그 줄의 보통 글자 간격보다 폰트 크기의 10% 이상 넓으면 띄어쓰기로 본다.
# 절대 간격으로 판단하면 글자 상자가 글자 폭보다 넓은 폰트(제목 등)에서 모든 간격이 음수라 공백이 사라진다.
# (관측값: 본문 14pt 단어 안 -1.0~0 / 단어 사이 2.6~4.8, 제목 22pt 단어 안 -9.4 / 단어 사이 -3.8)
GAP_RATIO = 0.1
# 세로 중심이 줄 높이의 절반 이내로 가까우면 같은 줄로 본다.
ROW_TOLERANCE = 0.5

# 도식 판정 기준 (페이지 면적 대비)
MIN_IMAGE_AREA = 0.003   # 이보다 작은 이미지는 아이콘·글머리표로 본다
MIN_FIGURE_AREA = 0.04   # 벡터 도형 묶음이 이보다 작으면 밑줄·구분선으로 본다
FULL_PAGE_AREA = 0.9     # 이보다 큰 이미지·도형은 배경으로 본다
TEMPLATE_RATIO = 0.5     # 전체 쪽의 절반 이상에 반복되는 이미지·도형은 템플릿 장식으로 본다
TEXT_COVER_RATIO = 0.5   # 이미지 면적의 절반 이상이 추출된 텍스트 줄과 겹치면 글자 효과(그림자 등)로 본다
MIN_VECTOR_ITEMS = 3     # 도형이 이 개수 이상 모여 있어야 도식(순서도·표 등)으로 본다

# 이미지 바이너리까지 읽는 기본 rawdict 플래그는 텍스트만 쓸 때 7배쯤 느리다.
TEXT_FLAGS = pymupdf.TEXTFLAGS_RAWDICT & ~pymupdf.TEXT_PRESERVE_IMAGES

SKIP_NO_TEXT = "추출된 텍스트 없음 (스캔본 등, 이번 학기 지원 범위 밖)"


class UnsupportedPDF(ValueError):
    """지원 범위 밖의 PDF. 메시지는 사용자에게 그대로 보여 준다."""


def _row_text(pieces: list[dict]) -> tuple[str, list[tuple | None]]:
    # PPT에서 변환한 PDF는 공백 문자 없이 글자 위치만 띄워서 띄어쓰기를 표현하는 경우가 많다.
    # 글자 간 간격으로 공백을 복원해야 원문 대조(환각 검증)가 가능하다.
    chars = [c for piece in sorted(pieces, key=lambda p: p["x0"]) for c in piece["chars"]]
    gaps = sorted(b[1][0] - a[1][2] for a, b in zip(chars, chars[1:]))
    # 단어 안 간격이 대부분이므로 하위 25% 값을 그 줄의 보통 글자 간격으로 쓴다.
    base = gaps[len(gaps) // 4] if gaps else 0.0
    parts: list[tuple[str, tuple | None]] = []
    prev_x1 = None
    for c, bbox, size in chars:
        if prev_x1 is not None and bbox[0] - prev_x1 - base > size * GAP_RATIO:
            parts.append((" ", None))
        parts.append((c, bbox))
        prev_x1 = bbox[2]

    # 공백 정리(" ".join(s.split())와 같은 결과)를 하면서 글자마다 원래 위치를 함께 남긴다.
    out: list[str] = []
    boxes: list[tuple | None] = []
    pending_space = False
    for c, bbox in parts:
        if c.isspace():
            pending_space = bool(out)
            continue
        if pending_space:
            out.append(" ")
            boxes.append(None)
            pending_space = False
        out.append(c)
        boxes.append(bbox)
    return "".join(out), boxes


def _page_text(page: pymupdf.Page) -> tuple[str, list[pymupdf.Rect], list[tuple | None]]:
    """쪽 텍스트, 글자 효과 이미지를 걸러 낼 때 쓸 텍스트 줄 영역, 텍스트 글자마다의 위치(공백·줄바꿈은 None)."""
    # 단어마다 별도의 줄 객체로 저장된 PDF도 있어서, 같은 높이의 조각을 모아 한 줄로 합친다.
    pieces = []
    for block in page.get_text("rawdict", flags=TEXT_FLAGS)["blocks"]:
        for line in block.get("lines", []):
            chars = [(ch["c"], ch["bbox"], span["size"]) for span in line["spans"] for ch in span["chars"]]
            if not any(c.strip() for c, _, _ in chars):
                continue
            x0, y0, x1, y1 = line["bbox"]
            pieces.append({"x0": x0, "yc": (y0 + y1) / 2, "h": y1 - y0, "chars": chars,
                           "rect": pymupdf.Rect(x0, y0, x1, y1)})

    rows: list[list[dict]] = []
    for piece in sorted(pieces, key=lambda p: p["yc"]):
        if rows and abs(piece["yc"] - rows[-1][-1]["yc"]) < piece["h"] * ROW_TOLERANCE:
            rows[-1].append(piece)
        else:
            rows.append([piece])

    lines: list[str] = []
    boxes: list[tuple | None] = []
    for row in rows:
        row_text, row_boxes = _row_text(row)
        if not row_text:
            continue
        if lines:
            boxes.append(None)  # 줄바꿈
        lines.append(row_text)
        boxes.extend(row_boxes)
    return "\n".join(lines), [p["rect"] for p in pieces], boxes


def page_highlight(pdf_path: Path, page_no: int, start: int, end: int) -> list[list[float]]:
    """쪽 텍스트의 [start, end) 구간이 슬라이드의 어디에 있는지. 줄마다 상자 하나, 좌표는 쪽 크기 대비 0~1."""
    with pymupdf.open(pdf_path) as doc:
        page = doc[page_no - 1]
        _, _, boxes = _page_text(page)
        w, h = page.rect.width, page.rect.height
    rects: list[list[float]] = []
    for bbox in boxes[max(start, 0):min(end, len(boxes))]:
        if bbox is None:
            continue
        x0, y0, x1, y1 = bbox
        last = rects[-1] if rects else None
        # 같은 줄(세로로 절반 이상 겹침)이면 이어 붙여 형광펜 한 줄로 만든다.
        if last and min(last[3], y1) - max(last[1], y0) > 0.5 * (y1 - y0):
            rects[-1] = [min(last[0], x0), min(last[1], y0), max(last[2], x1), max(last[3], y1)]
        else:
            rects.append([x0, y0, x1, y1])
    return [[r[0] / w, r[1] / h, r[2] / w, r[3] / h] for r in rects]


def render_page(pdf_path: Path, page_no: int, width: int) -> bytes:
    """쪽을 가로 width px PNG로 렌더링한다."""
    with pymupdf.open(pdf_path) as doc:
        page = doc[page_no - 1]
        zoom = width / page.rect.width
        return page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom)).tobytes("png")


def _drawing_key(d: dict) -> tuple:
    return (d["type"], *(round(v) for v in d["rect"]))


def _figure_kinds(page: pymupdf.Page, images: list[dict], drawings: list[dict],
                  line_rects: list[pymupdf.Rect], template: set) -> list[str]:
    """도식이라고 판단한 근거. "image"(래스터 이미지), "vector"(도형 묶음). 없으면 빈 목록."""
    kinds = []
    page_area = page.rect.get_area()

    for info in images:
        if info["digest"] in template:
            continue
        rect = pymupdf.Rect(info["bbox"]) & page.rect
        ratio = rect.get_area() / page_area
        if not MIN_IMAGE_AREA <= ratio <= FULL_PAGE_AREA:
            continue
        # 같은 자리에 실제 텍스트가 있으면 글자 그림자 같은 효과 이미지다.
        # 반대로 텍스트와 겹치지 않는 줄 모양 이미지는 글자를 그림으로 넣은 것이라 도식 설명 단계에서 옮겨야 한다.
        covered = sum((rect & r).get_area() for r in line_rects)
        if covered >= rect.get_area() * TEXT_COVER_RATIO:
            continue
        kinds.append("image")
        break

    shapes = [d for d in drawings
              if _drawing_key(d) not in template
              and (d["rect"] & page.rect).get_area() / page_area <= FULL_PAGE_AREA]
    if len(shapes) >= MIN_VECTOR_ITEMS:
        for cluster in page.cluster_drawings(drawings=shapes):
            if cluster.get_area() / page_area < MIN_FIGURE_AREA:
                continue
            if sum(1 for d in shapes if d["rect"].intersects(cluster)) >= MIN_VECTOR_ITEMS:
                kinds.append("vector")
                break

    return kinds


def open_pdf(pdf_path: Path) -> pymupdf.Document:
    """계획서의 입력 범위를 확인하고 연다. 범위 밖이면 UnsupportedPDF."""
    size = pdf_path.stat().st_size
    if size > MAX_BYTES:
        raise UnsupportedPDF(f"파일이 {size / 1024 / 1024:.1f}MB입니다. {MAX_BYTES // 1024 // 1024}MB 이하만 지원합니다.")
    try:
        doc = pymupdf.open(pdf_path)
    except pymupdf.FileDataError as e:
        raise UnsupportedPDF(f"PDF를 열 수 없습니다: {e}") from e
    if doc.needs_pass:
        doc.close()
        raise UnsupportedPDF("암호가 걸린 PDF는 지원하지 않습니다.")
    if len(doc) > MAX_PAGES:
        n = len(doc)
        doc.close()
        raise UnsupportedPDF(f"{n}쪽입니다. {MAX_PAGES}쪽 이하만 지원합니다.")
    return doc


def extract_pages(pdf_path: Path) -> list[dict]:
    """쪽마다 {"page", "text", "has_figure", "figure_kinds", "skip_reason"}.

    텍스트가 없는 쪽도 목록에 남기고 skip_reason에 제외 사유를 적는다(계획서: 스캔본 OCR 제외, 사유 안내).
    """
    with open_pdf(pdf_path) as doc:
        # 템플릿 판정에 전체 쪽 정보가 필요하므로 먼저 모아 두고, 이미지 해시는 쪽마다 한 번만 계산한다.
        scanned = []
        for page in doc:
            text, line_rects, _ = _page_text(page)
            scanned.append((text, line_rects, page.get_image_info(hashes=True), page.get_drawings()))

        template = set()
        if len(doc) >= 3:  # 쪽이 너무 적으면 반복 여부로 템플릿을 판단할 수 없다
            counts = Counter()
            for _, _, images, drawings in scanned:
                counts.update({info["digest"] for info in images} | {_drawing_key(d) for d in drawings})
            template = {k for k, n in counts.items() if n >= len(doc) * TEMPLATE_RATIO}

        pages = []
        for i, (page, (text, line_rects, images, drawings)) in enumerate(zip(doc, scanned), start=1):
            kinds = _figure_kinds(page, images, drawings, line_rects, template) if text else []
            pages.append({
                "page": i,
                "text": text,
                "has_figure": bool(kinds),
                "figure_kinds": kinds,
                "skip_reason": None if text else SKIP_NO_TEXT,
            })
    return pages


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("usage: python -m pipeline.extract <pdf 경로>")
    try:
        pages = extract_pages(Path(sys.argv[1]))
    except UnsupportedPDF as e:
        sys.exit(str(e))
    with_text = [p for p in pages if p["text"]]
    figure_pages = [p["page"] for p in pages if p["has_figure"]]
    print(f"전체 {len(pages)}쪽 / 텍스트 있는 쪽 {len(with_text)}개 / 도식 있는 쪽 {figure_pages}\n")
    for p in with_text[:3]:
        print(f"--- {p['page']}쪽 ---")
        print(p["text"][:500])
        print()
