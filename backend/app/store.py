"""파일 저장소 (중간점검용). Supabase로 옮기기 전까지 쓴다.

backend/data/documents/{doc_id}/  source.pdf, document.json, pages.json, renders/
backend/data/sets/{set_id}/       set.json(생성 결과·상태), attempts.json(풀이 기록)
"""
import json
import os
import re
import tempfile
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DOCS_DIR = DATA_DIR / "documents"
SETS_DIR = DATA_DIR / "sets"
_ID_RE = re.compile(r"^(doc|set)_[0-9a-f]{12}$")
# 풀이 기록처럼 읽고-고쳐-쓰는 파일은 동시에 두 요청이 고치지 않게 잠근다.
lock = threading.Lock()


def now() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def _dir(base: Path, item_id: str, prefix: str) -> Path | None:
    """id 형식을 확인해서(경로 조작 방지) 있는 폴더만 돌려준다."""
    if not _ID_RE.match(item_id) or not item_id.startswith(prefix + "_"):
        return None
    path = base / item_id
    return path if path.is_dir() else None


def doc_dir(doc_id: str) -> Path | None:
    return _dir(DOCS_DIR, doc_id, "doc")


def set_dir(set_id: str) -> Path | None:
    return _dir(SETS_DIR, set_id, "set")


def write_json(path: Path, data) -> None:
    # 임시 파일에 쓰고 바꿔치기해서, 다른 요청이 반쯤 쓴 파일을 읽지 않게 한다.
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, suffix=".tmp", delete=False) as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(f.name, path)


def read_json(path: Path, default=None):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def list_json(base: Path, name: str) -> list[dict]:
    if not base.is_dir():
        return []
    items = [read_json(d / name) for d in base.iterdir() if d.is_dir()]
    return sorted((i for i in items if i), key=lambda i: i["created_at"], reverse=True)
