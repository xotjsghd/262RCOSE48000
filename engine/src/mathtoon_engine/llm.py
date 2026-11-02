"""Provider-neutral LLM interface.

The rest of the engine talks to `LLMClient` only. Providers:

- `fake`: offline template writer (fake_llm.py). No key, no cost. For development and tests.
- `kllm`: the school's KLLM gateway. **Not implemented yet** — `KLLMClient.complete` is the
  one place to fill in once the API format and model are decided (DECISIONS.md §14).

Settings come from environment variables (see .env.example).
"""

from __future__ import annotations

import os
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
    timeout_seconds: float = 300.0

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
            )
        raise LLMConfigError(f"LLM_PROVIDER must be 'fake' or 'kllm', got {provider!r}")


class KLLMClient:
    """KLLM gateway client. Fill in `complete` once the API is decided."""

    def __init__(self, settings: LLMSettings) -> None:
        self.settings = settings
        self.model = settings.model

    def complete(self, request: LLMRequest) -> LLMResponse:
        # TODO(Taesun): decide the KLLM API format and model, then implement:
        #   1. Send request.system and request.messages to settings.base_url with
        #      settings.api_key, using settings.model and settings.timeout_seconds.
        #   2. If the API supports structured output, pass request.json_schema.
        #   3. Return the raw text and the token counts from the response.
        # Raise any exception on failure; generate.py records it as `generation_failed`.
        raise NotImplementedError(
            "KLLM client is not implemented yet: fill in KLLMClient.complete in llm.py"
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
