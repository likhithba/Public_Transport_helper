"""NLU_MODE wiring tests (Likhith, change likhith-llm-integration). FakeLLM only - no network."""
import json

import pytest

from src.conversation_manager import ConversationManager
from src.llm_types import FakeLLM


def llm_json(**slots):
    base = {"intent": "plan_journey", "source": None, "destination": None, "time": None,
            "time_type": None, "mode": None, "optimise": None}
    base.update(slots)
    return json.dumps(base)


def test_default_mode_needs_no_key(tmp_path, monkeypatch):
    monkeypatch.delenv("NLU_MODE", raising=False)
    monkeypatch.delenv("NVIDIA_API_KEY", raising=False)
    cm = ConversationManager(tmp_path / "a.db")
    assert cm.nlu_mode == "rules"
    r = cm.handle("s", "Majestic to Whitefield at 9 am")
    assert r.action == "results" and r.nlu_source == "rules" and r.fallback_reason is None
    assert cm.memory.get_llm_calls("s") == []          # no LLM traffic in rules mode


def test_llm_mode_with_valid_answer(tmp_path):
    fake = FakeLLM([llm_json(source="Majestic", destination="Whitefield", time="9 am")])
    cm = ConversationManager(tmp_path / "b.db", nlu_mode="llm", llm_client=fake)
    r = cm.handle("s", "take me from majestic over to whitefield around nine in the morning")
    assert r.nlu_source == "llm" and r.action == "results"
    assert r.state["source"] == "MAJ" and r.state["destination"] == "WHF" and r.state["time_min"] == 540
    assert {"find_routes", "find_trips"} <= {c["tool"] for c in r.tool_calls}   # facts still from tools
    calls = cm.memory.get_llm_calls("s")
    assert len(calls) == 1 and calls[0]["ok"] == 1 and calls[0]["used_fallback"] == 0
    # the model received the memory context with stop names
    assert "Utterance" in fake.calls[0][1]


def test_llm_mode_falls_back_on_failure(tmp_path):
    fake = FakeLLM([TimeoutError("endpoint too slow")])
    cm = ConversationManager(tmp_path / "c.db", nlu_mode="llm", llm_client=fake)
    r = cm.handle("s", "Majestic to Whitefield at 9 am")
    assert r.nlu_source == "rules" and r.action == "results"
    assert r.fallback_reason and "TimeoutError" in r.fallback_reason
    calls = cm.memory.get_llm_calls("s")
    assert calls[0]["ok"] == 0 and calls[0]["used_fallback"] == 1


def test_llm_mode_without_key_falls_back(tmp_path):
    cm = ConversationManager(tmp_path / "d.db", nlu_mode="llm",
                             llm_client=FakeLLM([], available=False))
    r = cm.handle("s", "Majestic to Whitefield at 9 am")
    assert r.nlu_source == "rules" and r.fallback_reason == "client_unavailable"


def test_llm_follow_up_uses_memory_context(tmp_path):
    fake = FakeLLM([llm_json(source="Majestic", destination="Electronic City"),
                    llm_json(intent="modify_journey", time="9 am")])
    cm = ConversationManager(tmp_path / "e.db", nlu_mode="llm", llm_client=fake)
    cm.handle("s", "Majestic to Electronic City")
    r = cm.handle("s", "what if I leave at 9?")
    assert r.state["source"] == "MAJ" and r.state["destination"] == "ECY" and r.state["time_min"] == 540
    second_prompt = fake.calls[1][1]
    assert "Majestic" in second_prompt and "Electronic City" in second_prompt   # names from memory


def test_hallucinated_stop_never_reaches_memory(tmp_path):
    fake = FakeLLM([llm_json(source="Majestic", destination="Mars", time="9 am")])
    cm = ConversationManager(tmp_path / "f.db", nlu_mode="llm", llm_client=fake)
    r = cm.handle("s", "Majestic to Mars at 9 am")
    assert r.state["destination"] is None and "couldn't find a stop" in r.text


def test_rules_mode_uses_awaiting_slot(tmp_path):
    cm = ConversationManager(tmp_path / "g.db")
    cm.handle("s", "I need to go to Whitefield")          # bot now awaits the source
    r = cm.handle("s", "Majestic")
    assert r.state["source"] == "MAJ" and r.state["destination"] == "WHF"


def test_wrongly_typed_field_falls_back_to_rules(tmp_path):
    bad = json.dumps({"intent": "plan_journey", "source": "Majestic", "destination": ["Whitefield"], "time": 9})
    cm = ConversationManager(tmp_path / "h.db", nlu_mode="llm", llm_client=FakeLLM([bad]))
    r = cm.handle("s", "Majestic to Whitefield at 9 am")
    assert r.nlu_source == "rules" and r.fallback_reason.startswith("bad_type:destination")
    assert r.state["destination"] == "WHF"          # rules recovered what the model mangled
    assert cm.memory.get_llm_calls("s")[0]["used_fallback"] == 1


@pytest.mark.parametrize("bad_intent", [["plan_journey"], {"name": "plan_journey"}, 5, None, True])
def test_non_string_intent_falls_back_to_rules(tmp_path, bad_intent):
    bad = json.dumps({"intent": bad_intent, "source": "Majestic", "destination": "Whitefield", "time": "9 am"})
    cm = ConversationManager(tmp_path / "i.db", nlu_mode="llm", llm_client=FakeLLM([bad]))
    r = cm.handle("s", "Majestic to Whitefield at 9 am")          # must not raise
    assert r.nlu_source == "rules" and r.fallback_reason.startswith("bad_type:intent")
    assert r.action == "results"
