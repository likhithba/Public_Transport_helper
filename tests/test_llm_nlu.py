import json
from src.entity_extractor import EntityExtractor
from src.intent_classifier import IntentClassifier
from src.llm_nlu import parse
from src.llm_types import FakeLLM
from src.route_service import DEFAULT_DATA_DIR, RouteService, TransportData


def _setup():
    data = TransportData(DEFAULT_DATA_DIR)
    rs = RouteService(data)
    ext = EntityExtractor(data.alias_to_stop, data.stop_names)
    clf = IntentClassifier()
    return rs, ext, clf


def test_llm_nlu_valid_output():
    rs, ext, clf = _setup()
    payload = json.dumps({
        "intent": "plan_journey",
        "source": "Majestic",
        "destination": "Whitefield",
        "time": "9 am",
        "time_type": "depart",
        "mode": "metro",
        "optimise": "cheapest",
    })
    client = FakeLLM([payload])
    res = parse("Go from Majestic to Whitefield at 9 am cheapest metro", None, client, ext, clf, route_service=rs)

    assert res.source == "llm"
    assert res.fallback_reason is None
    assert res.intent == "plan_journey"
    assert res.entities.source == "MAJ"
    assert res.entities.destination == "WHF"
    assert res.entities.time_min == 540
    assert res.entities.time_type == "depart"
    assert res.entities.mode == "metro"
    assert res.entities.optimise == "cheapest"


def test_llm_nlu_invalid_json_falls_back_to_rules():
    rs, ext, clf = _setup()
    client = FakeLLM(["NOT VALID JSON {{{"])
    res = parse("From Majestic to Electronic City", None, client, ext, clf, route_service=rs)

    assert res.source == "rules"
    assert res.fallback_reason == "invalid_json"
    assert res.intent == "plan_journey"
    assert res.entities.source == "MAJ"
    assert res.entities.destination == "ECY"


def test_llm_nlu_hallucinated_stop_becomes_unknown_location():
    rs, ext, clf = _setup()
    payload = json.dumps({
        "intent": "plan_journey",
        "source": "Majestic",
        "destination": "Atlantis Spaceport",
        "time": None,
        "time_type": None,
        "mode": None,
        "optimise": None,
    })
    client = FakeLLM([payload])
    res = parse("From Majestic to Atlantis Spaceport", None, client, ext, clf, route_service=rs)

    assert res.source == "llm"
    assert res.entities.source == "MAJ"
    assert res.entities.destination is None
    assert "Atlantis Spaceport" in res.entities.unknown_locations


def test_llm_nlu_invalid_time_sets_time_error_without_fallback():
    rs, ext, clf = _setup()
    payload = json.dumps({
        "intent": "plan_journey",
        "source": "Hebbal",
        "destination": "Airport",
        "time": "25:99",
        "time_type": None,
        "mode": None,
        "optimise": None,
    })
    client = FakeLLM([payload])
    res = parse("From Hebbal to Airport at 25:99", None, client, ext, clf, route_service=rs)

    assert res.source == "llm"
    assert res.fallback_reason is None
    assert res.entities.time_min is None
    assert res.entities.time_error == "invalid_time"


def test_llm_nlu_timeout_falls_back_to_rules():
    rs, ext, clf = _setup()
    client = FakeLLM([TimeoutError("request timed out")])
    res = parse("Show my last journey", None, client, ext, clf, route_service=rs)

    assert res.source == "rules"
    assert res.fallback_reason is not None and "TimeoutError" in res.fallback_reason
    assert res.intent == "recall_journey"


def test_llm_nlu_followup_with_context():
    rs, ext, clf = _setup()
    payload = json.dumps({
        "intent": "provide_info",
        "source": None,
        "destination": "Koramangala",
        "time": None,
        "time_type": None,
        "mode": None,
        "optimise": None,
    })
    client = FakeLLM([payload])
    ctx = {
        "state": {"source": "Majestic", "destination": None, "awaiting": "destination"},
        "recent_turns": [{"role": "assistant", "text": "Where are you heading?"}],
    }
    res = parse("Koramangala", ctx, client, ext, clf, awaiting="destination", route_service=rs)

    assert res.source == "llm"
    assert res.intent == "provide_info"
    assert res.entities.destination == "KOR"
    assert len(client.calls) == 1
    assert "Koramangala" in client.calls[0][1]