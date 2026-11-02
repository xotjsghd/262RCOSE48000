"""Provider-neutral LLM interface.

The rest of the engine talks to `LLMClient` only. Providers:

- `fake`: offline template writer (fake_llm.py). No key, no cost. For development and tests.
- `kllm`: the school's KLLM gateway (OpenAI-compatible `POST /chat/completions`). Any model the
  gateway lists works by changing `LLM_MODEL` (DECISIONS.md §14).

Settings come from environment variables (see .env.example).
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

from mathtoon_engine.schema import LLMUsage

Task = Literal["outline", "episode"]


class LLMConfigError(Exception):
    """Missing or invalid LLM settings."""


@dataclass(frozen=True)
class ChatMessage:
    role: Literal["user", "assistant"]
    content: str


@dataclass(frozen=True)
class LLMRequest:
    task: Task
    system: str
    messages: tuple[ChatMessage, ...]
    # JSON Schema of the expected output. Pass it to the provider's structured-output
    # feature when it has one; the prompt also describes the format in words.
    json_schema: dict[str, Any]
    # Structured inputs behind the prompt. Real providers ignore it; the fake client reads it.
    context: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class LLMResponse:
    text: str
    input_tokens: int = 0
    output_tokens: int = 0


class LLMClient(Protocol):
    model: str

    def complete(self, request: LLMRequest) -> LLMResponse: ...


@dataclass(frozen=True)
class LLMSettings:
    provider: Literal["fake", "kllm"]
    model: str
    base_url: str | None = None
    api_key: str | None = None
    price_input_per_mtok: float | None = None
    price_output_per_mtok: float | None = None
    timeout_seconds: float = 600.0
    max_output_tokens: int = 32000

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> LLMSettings:
        env = os.environ if env is None else env

        def get(name: str) -> str | None:
            value = env.get(name, "").strip()
            return value or None

        def get_float(name: str) -> float | None:
            value = get(name)
            if value is None:
                return None
            try:
                return float(value)
            except ValueError:
                raise LLMConfigError(f"{name} must be a number, got {value!r}") from None

        def get_int(name: str, default: int) -> int:
            value = get(name)
            if value is None:
                return default
            try:
                return int(value)
            except ValueError:
                raise LLMConfigError(f"{name} must be an integer, got {value!r}") from None

        provider = get("LLM_PROVIDER")
        if provider == "fake":
            return cls(
                provider="fake", model="fake", price_input_per_mtok=0.0, price_output_per_mtok=0.0
            )
        if provider == "kllm":
            missing = [n for n in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL") if not get(n)]
            if missing:
                raise LLMConfigError(f"LLM_PROVIDER=kllm needs {', '.join(missing)}")
            return cls(
                provider="kllm",
                model=get("LLM_MODEL") or "",
                base_url=get("LLM_BASE_URL"),
                api_key=get("LLM_API_KEY"),
                price_input_per_mtok=get_float("LLM_PRICE_INPUT_PER_MTOK"),
                price_output_per_mtok=get_float("LLM_PRICE_OUTPUT_PER_MTOK"),
                timeout_seconds=get_float("LLM_TIMEOUT_SECONDS") or 600.0,
                max_output_tokens=get_int("LLM_MAX_OUTPUT_TOKENS", 32000),
            )
        raise LLMConfigError(f"LLM_PROVIDER must be 'fake' or 'kllm', got {provider!r}")


class LLMError(Exception):
    """The provider returned an error or an unusable reply."""


RETRY_STATUS = {408, 429, 500, 502, 503, 504}
RETRY_DELAYS = (5.0, 20.0)  # seconds before the 2nd and 3rd try of one call


class KLLMClient:
    """KLLM gateway client (OpenAI-compatible chat completions).

    The output format is described in the prompt and validated by the caller, so no
    `response_format` is sent: not every model behind the gateway supports it.
    """

    def __init__(self, settings: LLMSettings) -> None:
        self.settings = settings
        self.model = settings.model
        self.url = (settings.base_url or "").rstrip("/") + "/chat/completions"
        # Newer OpenAI models take `max_completion_tokens`; switched on the first 400 asking for it.
        self.token_field = "max_tokens"

    def _body(self, request: LLMRequest) -> dict[str, Any]:
        messages = [{"role": "system", "content": request.system}] + [
            {"role": m.role, "content": m.content} for m in request.messages
        ]
        return {
            "model": self.model,
            "messages": messages,
            self.token_field: self.settings.max_output_tokens,
        }

    def _post(self, body: dict[str, Any]) -> dict[str, Any]:
        req = urllib.request.Request(
            self.url,
            data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self.settings.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=self.settings.timeout_seconds) as response:
            return json.loads(response.read().decode("utf-8"))

    def complete(self, request: LLMRequest) -> LLMResponse:
        attempt = 0
        while True:
            try:
                data = self._post(self._body(request))
                break
            except urllib.error.HTTPError as error:
                detail = error.read().decode("utf-8", "replace")[:500]
                if (
                    error.code == 400
                    and "max_completion_tokens" in detail
                    and self.token_field == "max_tokens"
                ):
                    self.token_field = "max_completion_tokens"
                    continue
                if error.code not in RETRY_STATUS or attempt >= len(RETRY_DELAYS):
                    raise LLMError(f"HTTP {error.code} from {self.model}: {detail}") from None
            except (urllib.error.URLError, TimeoutError) as error:
                if attempt >= len(RETRY_DELAYS):
                    raise LLMError(f"cannot reach the gateway: {error}") from None
            time.sleep(RETRY_DELAYS[attempt])
            attempt += 1

        try:
            choice = data["choices"][0]
            text = choice["message"]["content"] or ""
        except (KeyError, IndexError, TypeError):
            raise LLMError(f"unexpected reply shape: {str(data)[:500]}") from None
        if choice.get("finish_reason") == "length":
            raise LLMError(
                f"{self.model} stopped at the output limit ({self.settings.max_output_tokens} "
                "tokens); raise LLM_MAX_OUTPUT_TOKENS"
            )
        usage = data.get("usage") or {}
        return LLMResponse(
            text=text,
            input_tokens=usage.get("prompt_tokens") or 0,
            output_tokens=usage.get("completion_tokens") or 0,
        )


def create_client(settings: LLMSettings) -> LLMClient:
    if settings.provider == "fake":
        from mathtoon_engine.fake_llm import FakeLLM

        return FakeLLM()
    return KLLMClient(settings)


class UsageMeter:
    """Adds up calls and tokens across one generation."""

    def __init__(self, model: str, settings: LLMSettings | None = None) -> None:
        self.model = model
        self.settings = settings
        self.calls = 0
        self.input_tokens = 0
        self.output_tokens = 0

    def add(self, response: LLMResponse) -> None:
        self.calls += 1
        self.input_tokens += response.input_tokens
        self.output_tokens += response.output_tokens

    def to_usage(self) -> LLMUsage:
        cost = None
        settings = self.settings
        if (
            settings is not None
            and settings.price_input_per_mtok is not None
            and settings.price_output_per_mtok is not None
        ):
            cost = round(
                self.input_tokens / 1e6 * settings.price_input_per_mtok
                + self.output_tokens / 1e6 * settings.price_output_per_mtok,
                6,
            )
        return LLMUsage(
            model=self.model,
            calls=self.calls,
            input_tokens=self.input_tokens,
            output_tokens=self.output_tokens,
            cost_usd=cost,
        )
