
from types import SimpleNamespace

from src import llm_client
from src.llm_client import NvidiaLLMClient
from src.llm_types import LLMResponse


def test_nvidia_client_available(monkeypatch):
    monkeypatch.setenv("NVIDIA_API_KEY", "test-key")
    monkeypatch.setenv("NVIDIA_BASE_URL", "https://example.com/v1")
    monkeypatch.setenv("NVIDIA_MODEL", "test-model")

    client = NvidiaLLMClient()

    assert client.available() is True
    assert client.model == "test-model"


def test_nvidia_client_unavailable_without_api_key(monkeypatch):
    monkeypatch.setattr(llm_client, "load_env", lambda: None)
    monkeypatch.delenv("NVIDIA_API_KEY", raising=False)
    monkeypatch.setenv("NVIDIA_BASE_URL", "https://example.com/v1")
    monkeypatch.setenv("NVIDIA_MODEL", "test-model")

    client = NvidiaLLMClient()
    result = client.complete_json("system", "user")

    assert client.available() is False
    assert isinstance(result, LLMResponse)
    assert result.ok is False
    assert result.error == "not_available"


def test_nvidia_client_success(monkeypatch):
    monkeypatch.setenv("NVIDIA_API_KEY", "test-key")
    monkeypatch.setenv("NVIDIA_BASE_URL", "https://example.com/v1")
    monkeypatch.setenv("NVIDIA_MODEL", "test-model")

    fake_response = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    content='{"intent": "greeting"}'
                )
            )
        ]
    )

    class FakeCompletions:
        def create(self, **kwargs):
            assert kwargs["model"] == "test-model"
            return fake_response

    class FakeOpenAI:
        def __init__(self, **kwargs):
            self.chat = SimpleNamespace(
                completions=FakeCompletions()
            )

    monkeypatch.setattr(llm_client, "OpenAI", FakeOpenAI)

    client = NvidiaLLMClient()
    result = client.complete_json("system", "user")

    assert result.ok is True
    assert result.text == '{"intent": "greeting"}'
    assert result.model == "test-model"


def test_nvidia_client_handles_api_error(monkeypatch):
    monkeypatch.setenv("NVIDIA_API_KEY", "test-key")
    monkeypatch.setenv("NVIDIA_BASE_URL", "https://example.com/v1")
    monkeypatch.setenv("NVIDIA_MODEL", "test-model")

    class FakeCompletions:
        def create(self, **kwargs):
            raise TimeoutError("API timeout")

    class FakeOpenAI:
        def __init__(self, **kwargs):
            self.chat = SimpleNamespace(
                completions=FakeCompletions()
            )

    monkeypatch.setattr(llm_client, "OpenAI", FakeOpenAI)

    client = NvidiaLLMClient()
    result = client.complete_json("system", "user")

    assert result.ok is False
    assert "TimeoutError" in result.error

def test_nvidia_client_retries_invalid_json(monkeypatch):
    monkeypatch.setenv("NVIDIA_API_KEY", "test-key")
    monkeypatch.setenv("NVIDIA_BASE_URL", "https://example.com/v1")
    monkeypatch.setenv("NVIDIA_MODEL", "test-model")

    responses = [
        "Invalid JSON",
        '{"intent": "greeting"}',
    ]

    class FakeCompletions:
        def __init__(self):
            self.call_count = 0

        def create(self, **kwargs):
            content = responses[self.call_count]
            self.call_count += 1

            return SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        message=SimpleNamespace(content=content)
                    )
                ]
            )

    fake_completions = FakeCompletions()

    class FakeOpenAI:
        def __init__(self, **kwargs):
            self.chat = SimpleNamespace(
                completions=fake_completions
            )

    monkeypatch.setattr(llm_client, "OpenAI", FakeOpenAI)

    client = NvidiaLLMClient()
    result = client.complete_json("system", "user")

    assert result.ok is True
    assert result.text == '{"intent": "greeting"}'
    assert fake_completions.call_count == 2

def test_nvidia_client_uses_configured_timeout(monkeypatch):
    monkeypatch.setenv("NVIDIA_API_KEY", "test-key")
    monkeypatch.setenv("NVIDIA_BASE_URL", "https://example.com/v1")
    monkeypatch.setenv("NVIDIA_MODEL", "test-model")
    monkeypatch.setenv("LLM_TIMEOUT_S", "25")

    captured_kwargs = {}

    class FakeOpenAI:
        def __init__(self, **kwargs):
            captured_kwargs.update(kwargs)

    monkeypatch.setattr(llm_client, "OpenAI", FakeOpenAI)

    client = NvidiaLLMClient()

    assert client.available() is True
    assert captured_kwargs["timeout"] == 25.0





def test_nvidia_client_handles_http_429(monkeypatch):
    monkeypatch.setenv("NVIDIA_API_KEY", "test-key")
    monkeypatch.setenv("NVIDIA_BASE_URL", "https://example.com/v1")
    monkeypatch.setenv("NVIDIA_MODEL", "test-model")

    class RateLimitError(Exception):
        """Simulates an HTTP 429 rate-limit exception."""

    class FakeCompletions:
        def create(self, **kwargs):
            raise RateLimitError("429 Rate limit exceeded")

    class FakeOpenAI:
        def __init__(self, **kwargs):
            self.chat = SimpleNamespace(
                completions=FakeCompletions()
            )

    monkeypatch.setattr(llm_client, "OpenAI", FakeOpenAI)

    client = NvidiaLLMClient()
    result = client.complete_json("system", "user")

    assert result.ok is False
    assert "RateLimitError" in result.error
    assert "429" in result.error
