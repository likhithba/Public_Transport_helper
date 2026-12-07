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
