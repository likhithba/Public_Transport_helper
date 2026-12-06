"""Contract tests for src/llm_types.py (Likhith)."""
from src.llm_types import FakeLLM, LLMClient, LLMResponse


def test_fake_llm_returns_queue_in_order():
    f = FakeLLM(['{"intent": "greeting"}', TimeoutError("slow")])
    assert isinstance(f, LLMClient) and f.available()
    r1, r2, r3 = (f.complete_json("s", "u") for _ in range(3))
    assert r1.ok and r1.text.startswith("{")
    assert not r2.ok and "TimeoutError" in r2.error
    assert not r3.ok and r3.error == "no_queued_response"
    assert len(f.calls) == 3


def test_fake_llm_unavailable_never_raises():
    r = FakeLLM([], available=False).complete_json("s", "u")
    assert isinstance(r, LLMResponse) and not r.ok and r.error == "not_available"
