"""End-to-end conversation tests (all members; maps to UC1-UC5 + negatives)."""


def tools_of(r):
    return [c["tool"] for c in r.tool_calls]


def test_uc1_single_turn_complete(cm):
    r = cm.handle("u1", "Bus from Majestic to Electronic City at 8:30 am")
    assert r.action == "results"
    assert {"find_routes", "find_trips", "compare_routes"} <= set(tools_of(r))
    assert "B101" in r.text and "simulated" in r.text


def test_uc2_clarification_slot_filling(cm):
    r1 = cm.handle("u2", "I need to go to Whitefield")
    assert r1.action == "ask_source" and r1.state["destination"] == "WHF"
    r2 = cm.handle("u2", "Majestic")
    assert r2.action == "ask_time" and r2.state["source"] == "MAJ"
    r3 = cm.handle("u2", "now")
    assert r3.action == "results" and r3.state["time_min"] == 480


def test_uc3_multi_turn_context(cm):
    cm.handle("u3", "I want to travel from Majestic to Electronic City")
    r2 = cm.handle("u3", "Show me the next available bus")
    assert r2.intent == "next_departure" and r2.action == "results"
    r3 = cm.handle("u3", "What if I leave at 9 AM?")
    assert r3.state["time_min"] == 540 and r3.state["destination"] == "ECY"
    r4 = cm.handle("u3", "Change the destination to Whitefield")
    assert r4.state["destination"] == "WHF"
    assert r4.state["source"] == "MAJ" and r4.state["time_min"] == 540   # retained
    assert "find_routes" in tools_of(r4)


def test_uc4_preferences_and_alternatives(cm):
    cm.handle("u4", "Majestic to Electronic City at 8:30 am")
    r = cm.handle("u4", "metro only, cheapest")
    assert r.state["mode"] == "metro" and r.state["optimise"] == "cheapest"
    assert "validate_preference" in tools_of(r)
    assert "Bus" not in r.text.split("_Demo")[0]
    r2 = cm.handle("u4", "show me alternatives")
    assert r2.intent == "alternatives" and "compare_routes" in tools_of(r2)


def test_uc5_recall_and_new_journey(cm):
    cm.handle("u5", "HSR Layout to Whitefield at 6 pm")
    r = cm.handle("u5", "what was my last journey?")
    assert r.intent == "recall_journey" and "HSR Layout" in r.text
    r2 = cm.handle("u5", "start a new journey")
    assert r2.action == "reset" and r2.state["source"] is None


def test_neg_unknown_location(cm):
    r = cm.handle("n1", "from Mars to Whitefield at 9 am")
    assert "couldn't find a stop" in r.text and r.state["source"] is None


def test_neg_same_source_destination(cm):
    r = cm.handle("n2", "Majestic to Majestic at 9 am")
    assert "both **Majestic**" in r.text and "find_routes" not in tools_of(r)


def test_neg_invalid_time_keeps_context(cm):
    cm.handle("n3", "Majestic to Whitefield")
    r = cm.handle("n3", "at 25:70")
    assert "not a valid time" in r.text and r.state["destination"] == "WHF"


def test_neg_no_schedule(cm):
    r = cm.handle("n4", "Majestic to Electronic City at 11:30 pm")
    assert r.action == "no_schedule" and "first departure" in r.text


def test_neg_no_route_for_mode(cm):
    r = cm.handle("n5", "Hebbal to Airport by metro at 9 am")
    assert r.action == "no_route" and "any mode" in r.text


def test_neg_empty_and_unsupported(cm):
    assert cm.handle("n6", "").action == "input_error"
    assert cm.handle("n6", "book a ticket for me").action == "refuse_unsupported"
    assert cm.handle("n6", "asdf qwerty").action == "fallback"


def test_neg_tool_failure_is_reported(cm, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("simulated outage")
    monkeypatch.setattr(cm.tools.schedules, "find_trips", boom)
    r = cm.handle("n7", "Majestic to Whitefield at 9 am")
    assert r.action == "tool_failure"
    calls = cm.memory.get_tool_calls("n7")
    assert any(c["status"] == "error" and c["tool_name"] == "find_trips" for c in calls)
    assert cm.memory.get_state("n7")["destination"] == "WHF"   # context kept
