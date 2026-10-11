"""형식·인용 검사 (계획서 2.3 "형식과 인용을 검사"). API를 부르지 않는다.

근거 문장은 공백·줄바꿈·따옴표 모양 차이를 무시하고 원문에서 찾되,
찾은 위치는 원문 텍스트 기준 [start, end)로 돌려준다(화면에서 원문을 강조할 때 쓴다).
근거는 추출한 원문 텍스트에서만 인정한다. 이미지 설명 같은 모델 생성 텍스트는 근거가 될 수 없다.
"""
MIN_EVIDENCE_CHARS = 8  # 공백을 뺀 글자 수. 너무 짧은 근거는 어디에나 맞아 버린다
CRITERION_TYPES = ("definition", "reason", "application")

# 모델이 옮겨 적으며 바꾸기 쉬운 문자. 1:1 치환만 넣어야 위치 대응이 유지된다.
_CHAR_MAP = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', "–": "-", "—": "-", " ": " "})


def _normalized(s: str, drop_spaces: bool) -> tuple[str, list[int]]:
    """정규화한 문자열과, 정규화된 글자마다 원래 문자열에서의 위치."""
    out, index = [], []
    prev_space = True
    for i, c in enumerate(s.translate(_CHAR_MAP)):
        if c.isspace():
            if drop_spaces or prev_space:
                continue
            c = " "
            prev_space = True
        else:
            prev_space = False
        out.append(c)
        index.append(i)
    while out and out[-1] == " ":
        out.pop()
        index.pop()
    return "".join(out), index


def find_span(text: str, evidence: str) -> list[int] | None:
    """원문 text에서 evidence의 위치 [start, end). 없으면 None."""
    if not evidence.strip():
        return None
    i = text.find(evidence)
    if i >= 0:
        return [i, i + len(evidence)]
    # 띄어쓰기 복원이 원문과 조금 다를 수 있으므로, 공백을 하나로 → 공백 무시 순서로 찾는다.
    for drop_spaces in (False, True):
        norm_text, index = _normalized(text, drop_spaces)
        norm_ev, _ = _normalized(evidence, drop_spaces)
        j = norm_text.find(norm_ev) if norm_ev else -1
        if j >= 0:
            return [index[j], index[j + len(norm_ev) - 1] + 1]
    return None


def check_evidence(evidence: str, page, pages: dict[int, str]) -> tuple[list[str], list[int] | None]:
    """근거 문장이 해당 쪽 원문에 있는지. (실패 사유 목록, 원문 위치)."""
    if not isinstance(page, int) or isinstance(page, bool) or page not in pages:
        return ["근거 페이지가 학습 범위에 없음"], None
    if len("".join(str(evidence or "").split())) < MIN_EVIDENCE_CHARS:
        return ["근거 문장이 없거나 너무 짧음"], None
    span = find_span(pages[page], evidence)
    if span is None:
        return ["근거 문장이 해당 페이지 원문에 없음"], None
    return [], span


def check_question(q: dict, pages: dict[int, str]) -> tuple[list[str], list[int] | None]:
    """문항의 실패 사유 목록과 근거 위치. 사유가 비어 있으면 통과."""
    reasons = []
    for field, label in (("question", "질문"), ("explanation", "해설")):
        if not str(q.get(field) or "").strip():
            reasons.append(f"{label}이 비어 있음")

    choices = q.get("choices") or []
    if len(choices) != 4:
        reasons.append(f"선택지가 4개가 아님({len(choices)}개)")
    elif any(not str(c).strip() for c in choices):
        reasons.append("빈 선택지가 있음")
    elif len({"".join(str(c).split()).casefold() for c in choices}) < 4:
        reasons.append("중복된 선택지가 있음")

    answer = q.get("answer")
    if not isinstance(answer, int) or isinstance(answer, bool) or not 0 <= answer <= 3:
        reasons.append("정답 번호가 0~3 범위를 벗어남")

    ev_reasons, span = check_evidence(q.get("evidence"), q.get("page"), pages)
    return reasons + ev_reasons, span


def check_criterion(c: dict, pages: dict[int, str]) -> tuple[list[str], list[int] | None]:
    """되묻기 복습의 평가 기준 한 항목. 근거가 원문에 없는 기준은 피드백에 쓰지 않는다."""
    reasons = []
    if c.get("type") not in CRITERION_TYPES:
        reasons.append("기준 종류가 정의·이유·적용이 아님")
    if not str(c.get("text") or "").strip():
        reasons.append("기준 내용이 비어 있음")
    ev_reasons, span = check_evidence(c.get("evidence"), c.get("page"), pages)
    return reasons + ev_reasons, span
