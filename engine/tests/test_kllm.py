"""KLLMClient against a local stand-in for the gateway."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from mathtoon_engine import llm
from mathtoon_engine.llm import ChatMessage, KLLMClient, LLMError, LLMRequest, LLMSettings


def reply(text: str, finish_reason: str = "stop") -> tuple[int, dict]:
    return 200, {
        "choices": [{"index": 0, "finish_reason": finish_reason, "message": {"content": text}}],
        "usage": {"prompt_tokens": 120, "completion_tokens": 30},
    }


class Gateway:
    def __init__(self, responses: list[tuple[int, dict]]) -> None:
        self.responses = list(responses)
        self.requests: list[dict] = []
        gateway = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):  # noqa: N802
                length = int(self.headers["Content-Length"])
                gateway.requests.append(
                    {
                        "path": self.path,
                        "auth": self.headers["Authorization"],
                        "body": json.loads(self.rfile.read(length)),
                    }
                )
                status, payload = gateway.responses.pop(0)
                data = json.dumps(payload).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *args):
                pass

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}/v1/gateway/"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def client(self, **overrides) -> KLLMClient:
        settings = LLMSettings(
            provider="kllm", model="test-model", base_url=self.url, api_key="secret", **overrides
        )
        return KLLMClient(settings)


@pytest.fixture(autouse=True)
def no_retry_wait(monkeypatch):
    monkeypatch.setattr(llm, "RETRY_DELAYS", (0.0, 0.0))


@pytest.fixture
def gateway(request):
    server = Gateway(request.param)
    yield server
    server.server.shutdown()


REQUEST = LLMRequest(
    task="outline",
    system="시스템",
    messages=(
        ChatMessage("user", "질문"),
        ChatMessage("assistant", "답"),
        ChatMessage("user", "다시"),
    ),
    json_schema={},
)


@pytest.mark.parametrize("gateway", [[reply('{"ok": true}')]], indirect=True)
def test_sends_openai_chat_request(gateway):
    response = gateway.client(max_output_tokens=1234).complete(REQUEST)
    assert (response.text, response.input_tokens, response.output_tokens) == (
        '{"ok": true}',
        120,
        30,
    )
    (sent,) = gateway.requests
    assert sent["path"] == "/v1/gateway/chat/completions"
    assert sent["auth"] == "Bearer secret"
    assert sent["body"] == {
        "model": "test-model",
        "messages": [
            {"role": "system", "content": "시스템"},
            {"role": "user", "content": "질문"},
            {"role": "assistant", "content": "답"},
            {"role": "user", "content": "다시"},
        ],
        "max_tokens": 1234,
    }


@pytest.mark.parametrize(
    "gateway",
    [[(400, {"error": "use max_completion_tokens instead"}), reply("ok"), reply("again")]],
    indirect=True,
)
def test_switches_to_max_completion_tokens(gateway):
    client = gateway.client()
    assert client.complete(REQUEST).text == "ok"
    assert client.complete(REQUEST).text == "again"
    fields = [set(r["body"]) - {"model", "messages"} for r in gateway.requests]
    assert fields == [{"max_tokens"}, {"max_completion_tokens"}, {"max_completion_tokens"}]


@pytest.mark.parametrize(
    "gateway",
    [[(503, {"error": "busy"}), (429, {"error": "slow down"}), reply("ok")]],
    indirect=True,
)
def test_retries_busy_gateway(gateway):
    assert gateway.client().complete(REQUEST).text == "ok"
    assert len(gateway.requests) == 3


@pytest.mark.parametrize("gateway", [[(503, {"error": "busy"})] * 3], indirect=True)
def test_gives_up_after_retries(gateway):
    with pytest.raises(LLMError, match="HTTP 503"):
        gateway.client().complete(REQUEST)


@pytest.mark.parametrize("gateway", [[(401, {"error": "bad key"})]], indirect=True)
def test_auth_error_is_not_retried(gateway):
    with pytest.raises(LLMError, match="HTTP 401.*bad key"):
        gateway.client().complete(REQUEST)
    assert len(gateway.requests) == 1


@pytest.mark.parametrize("gateway", [[reply('{"cut', finish_reason="length")]], indirect=True)
def test_truncated_output_is_an_error(gateway):
    with pytest.raises(LLMError, match="LLM_MAX_OUTPUT_TOKENS"):
        gateway.client().complete(REQUEST)


@pytest.mark.parametrize("gateway", [[(200, {"unexpected": True})]], indirect=True)
def test_unexpected_reply_shape(gateway):
    with pytest.raises(LLMError, match="unexpected reply shape"):
        gateway.client().complete(REQUEST)


def test_unreachable_gateway():
    settings = LLMSettings(provider="kllm", model="m", base_url="http://127.0.0.1:1", api_key="k")
    with pytest.raises(LLMError, match="cannot reach the gateway"):
        KLLMClient(settings).complete(REQUEST)


def test_settings_limits_from_env():
    env = {
        "LLM_PROVIDER": "kllm",
        "LLM_BASE_URL": "u",
        "LLM_API_KEY": "k",
        "LLM_MODEL": "m",
        "LLM_MAX_OUTPUT_TOKENS": "64000",
        "LLM_TIMEOUT_SECONDS": "900",
    }
    settings = LLMSettings.from_env(env)
    assert (settings.max_output_tokens, settings.timeout_seconds) == (64000, 900.0)
    defaults = LLMSettings.from_env({k: v for k, v in env.items() if not k.startswith("LLM_MAX")})
    assert defaults.max_output_tokens == 32000
