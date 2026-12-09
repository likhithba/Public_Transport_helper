import csv
from pathlib import Path
from src.intent_classifier import INTENT_RULES

CSV_PATH = Path(__file__).parent / "data" / "nlu_labelled.csv"
STOPS_PATH = Path(__file__).resolve().parents[1] / "data" / "stops.csv"

EXPECTED_COLUMNS = [
    "utterance", "awaiting", "intent", "source", "destination",
    "time_min", "time_type", "mode", "optimise", "note"
]

def _load_valid_stop_ids() -> set[str]:
    with STOPS_PATH.open(encoding="utf-8") as f:
        reader = csv.DictReader(f)
        return {row["stop_id"].strip() for row in reader if row.get("stop_id")}

def test_nlu_labelled_csv_schema():
    assert CSV_PATH.exists(), f"Missing dataset at {CSV_PATH}"
    valid_stops = _load_valid_stop_ids()
    allowed_intents = set(INTENT_RULES.keys()) | {"provide_info", "out_of_scope"}

    with CSV_PATH.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        assert reader.fieldnames == EXPECTED_COLUMNS, f"Bad columns: {reader.fieldnames}"
        rows = list(reader)

    assert len(rows) >= 60, f"Expected >= 60 rows, found {len(rows)}"

    holdout_count = sum(1 for r in rows if r["note"].strip() == "holdout")
    hard_count = sum(1 for r in rows if r["note"].strip() == "hard")
    fresh_count = sum(1 for r in rows if r["note"].strip() == "fresh")

    assert holdout_count == 15, f"Expected exactly 15 holdout rows, found {holdout_count}"
    assert hard_count >= 10, f"Expected >= 10 hard rows, found {hard_count}"
    assert fresh_count >= 30, f"Expected >= 30 fresh rows, found {fresh_count}"

    for idx, row in enumerate(rows, start=2):
        assert row["utterance"].strip(), f"Row {idx}: empty utterance"
        assert row["intent"] in allowed_intents, f"Row {idx}: invalid intent '{row['intent']}'"
        if row["source"]:
            assert row["source"] in valid_stops, f"Row {idx}: invalid source stop '{row['source']}'"
        if row["destination"]:
            assert row["destination"] in valid_stops, f"Row {idx}: invalid dest stop '{row['destination']}'"
        if row["time_min"]:
            val = int(row["time_min"])
            assert 0 <= val < 1440, f"Row {idx}: time_min out of range ({val})"

def test_regression_pattern_1_intent_rules():
    from src.entity_extractor import EntityExtractor
    from src.intent_classifier import IntentClassifier
    from src.route_service import TransportData, DEFAULT_DATA_DIR
    data = TransportData(DEFAULT_DATA_DIR)
    ext = EntityExtractor(data.alias_to_stop, data.stop_names)
    clf = IntentClassifier()

    assert clf.classify("Book a trip starting at Indiranagar heading to Whitefield", ext.extract("Book a trip starting at Indiranagar heading to Whitefield")).intent == "plan_journey"
    assert clf.classify("Start a fresh trip", ext.extract("Start a fresh trip")).intent == "new_journey"
    assert clf.classify("What stops do you support", ext.extract("What stops do you support")).intent == "help"
    assert clf.classify("Next bus from kbs to kia", ext.extract("Next bus from kbs to kia")).intent == "next_departure"

def test_regression_pattern_2_and_3_entities():
    from src.entity_extractor import EntityExtractor
    from src.route_service import TransportData, DEFAULT_DATA_DIR
    data = TransportData(DEFAULT_DATA_DIR)
    ext = EntityExtractor(data.alias_to_stop, data.stop_names)

    e1 = ext.extract("Need to reach krishnarajapuram from kempegowda bus station by 6")
    assert e1.source == "MAJ" and e1.destination == "KRP" and e1.mode is None

    e2 = ext.extract("Whitefield", awaiting="destination")
    assert e2.destination == "WHF" and e2.source is None
