"""API 토큰 사용량 기록과 지출 한도 (계획서 2.8: 토큰 사용량을 기록하고 지출 한도에 도달하면 추가 생성을 중지)."""
import json
import os
import threading
from datetime import datetime, timezone
from pathlib import Path

USAGE_FILE = Path(__file__).resolve().parent.parent / "data" / "usage.jsonl"
DEFAULT_LIMIT_USD = 10.0

# 백만 토큰당 (입력, 출력) 달러. 목록에 없는 모델은 가장 비싼 값으로 계산해 한도를 넘기지 않게 한다.
PRICES = {
    "claude-opus-5-5": (4.0, 20.0),
    "claude-opus-5": (5.0, 25.0),
    "claude-sonnet-5-5": (2.0, 10.0),
    "claude-haiku-4-5": (1.0, 5.0),
}
_FALLBACK_PRICE = (10.0, 50.0)
_lock = threading.Lock()


def cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    pin, pout = PRICES.get(model, _FALLBACK_PRICE)
    return (input_tokens * pin + output_tokens * pout) / 1_000_000


def limit_usd() -> float:
    try:
        return float(os.environ.get("RECALL_SPEND_LIMIT_USD", DEFAULT_LIMIT_USD))
    except ValueError:
        return DEFAULT_LIMIT_USD


def spent_usd() -> float:
    try:
        lines = USAGE_FILE.read_text(encoding="utf-8").splitlines()
    except OSError:
        return 0.0
    return sum(json.loads(line)["cost_usd"] for line in lines if line.strip())


def record(purpose: str, model: str, input_tokens: int, output_tokens: int, ref: str) -> float:
    cost = cost_usd(model, input_tokens, output_tokens)
    entry = {
        "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "purpose": purpose, "ref": ref, "model": model,
        "input_tokens": input_tokens, "output_tokens": output_tokens, "cost_usd": round(cost, 6),
    }
    with _lock:
        USAGE_FILE.parent.mkdir(parents=True, exist_ok=True)
        with USAGE_FILE.open("a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return cost
