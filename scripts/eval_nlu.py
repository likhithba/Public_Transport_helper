import argparse
import csv
import json
import os
import statistics
import time
from collections import defaultdict
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

os.environ["TRANSPORT_DEMO_NOW"] = "08:00"

from src.entity_extractor import EntityExtractor
from src.route_service import TransportData, DEFAULT_DATA_DIR
from src.intent_classifier import IntentClassifier

ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = ROOT / "tests" / "data" / "nlu_labelled.csv"
BEFORE_JSON = ROOT / "evidence" / "nlu_before.json"

SLOTS = ["source", "destination", "time_min", "time_type", "mode", "optimise"]


def norm_val(slot: str, val):
    if val is None or val == "":
        return None
    if slot == "time_min":
        return int(val)
    return str(val).strip()


def categorize_failure(row: dict, pred_intent: str, pred_slots: dict) -> list[str]:
    reasons = []
    exp_intent = row["intent"]
    if pred_intent != exp_intent:
        reasons.append(f"intent_mismatch ({exp_intent} -> {pred_intent})")

    if norm_val("source", row["source"]) != pred_slots["source"] or norm_val("destination", row["destination"]) != pred_slots["destination"]:
        reasons.append("stop_extraction_or_direction")

    if norm_val("time_min", row["time_min"]) != pred_slots["time_min"] or norm_val("time_type", row["time_type"]) != pred_slots["time_type"]:
        reasons.append("time_or_time_type_parsing")

    if norm_val("mode", row["mode"]) != pred_slots["mode"] or norm_val("optimise", row["optimise"]) != pred_slots["optimise"]:
        reasons.append("mode_or_optimise_parsing")

    return reasons or ["other"]


def evaluate_rules(rows: list[dict], split_filter: str | None = None) -> dict:
    data = TransportData(DEFAULT_DATA_DIR)
    extractor = EntityExtractor(data.alias_to_stop, data.stop_names)
    classifier = IntentClassifier()

    subset = [r for r in rows if (split_filter is None or (r["note"] == "holdout") == (split_filter == "holdout"))]

    intent_correct = 0
    exact_frame_correct = 0
    slot_tp = defaultdict(int)
    slot_denom = defaultdict(int)
    latencies_ms = []
    failures = []

    for idx, row in enumerate(subset, start=2):
        text = row["utterance"]
        awaiting = row["awaiting"].strip() or None

        t0 = time.perf_counter()
        entities = extractor.extract(text, awaiting)
        intent_res = classifier.classify(text, entities, awaiting)
        latencies_ms.append((time.perf_counter() - t0) * 1000.0)

        pred_intent = intent_res.intent
        pred_slots = {
            "source": norm_val("source", entities.source),
            "destination": norm_val("destination", entities.destination),
            "time_min": norm_val("time_min", entities.time_min),
            "time_type": norm_val("time_type", entities.time_type),
            "mode": norm_val("mode", entities.mode),
            "optimise": norm_val("optimise", entities.optimise),
        }

        exp_intent = row["intent"].strip()
        exp_slots = {s: norm_val(s, row[s]) for s in SLOTS}

        if pred_intent == exp_intent:
            intent_correct += 1

        all_slots_ok = True
        for s in SLOTS:
            exp_v = exp_slots[s]
            pred_v = pred_slots[s]
            if exp_v is not None or pred_v is not None:
                slot_denom[s] += 1
                if exp_v == pred_v:
                    slot_tp[s] += 1
                else:
                    all_slots_ok = False

        if pred_intent == exp_intent and all_slots_ok:
            exact_frame_correct += 1
        else:
            failures.append({
                "row": idx,
                "note": row["note"],
                "utterance": text,
                "awaiting": awaiting,
                "expected": {"intent": exp_intent, **{k: v for k, v in exp_slots.items() if v is not None}},
                "predicted": {"intent": pred_intent, **{k: v for k, v in pred_slots.items() if v is not None}},
                "reasons": categorize_failure(row, pred_intent, pred_slots),
            })

    n = len(subset)
    slot_acc = {
        s: round((slot_tp[s] / slot_denom[s]) * 100, 1) if slot_denom[s] else 100.0
        for s in SLOTS
    }
    lat_sorted = sorted(latencies_ms)
    p95_idx = max(0, int(len(lat_sorted) * 0.95) - 1)

    return {
        "total": n,
        "intent_acc": round((intent_correct / n) * 100, 1) if n else 0.0,
        "exact_frame_acc": round((exact_frame_correct / n) * 100, 1) if n else 0.0,
        "slot_acc": slot_acc,
        "median_ms": round(statistics.median(latencies_ms), 2) if latencies_ms else 0.0,
        "p95_ms": round(lat_sorted[p95_idx], 2) if lat_sorted else 0.0,
        "failures": failures,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--save-before", action="store_true", help="Save baseline JSON to evidence/nlu_before.json")
    args = parser.parse_args()

    with CSV_PATH.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))

    dev_res = evaluate_rules(rows, split_filter="dev")
    holdout_res = evaluate_rules(rows, split_filter="holdout")
    all_res = evaluate_rules(rows, split_filter=None)

    print(f"=== DEV SPLIT (n={dev_res['total']}) ===")
    print(f"Intent Accuracy:      {dev_res['intent_acc']}%")
    print(f"Exact-Frame Accuracy: {dev_res['exact_frame_acc']}%")
    print(f"Per-Slot Accuracy:    {dev_res['slot_acc']}")
    print(f"Latency (med / p95):  {dev_res['median_ms']} ms / {dev_res['p95_ms']} ms\n")

    print(f"=== HOLDOUT SPLIT (n={holdout_res['total']}) ===")
    print(f"Intent Accuracy:      {holdout_res['intent_acc']}%")
    print(f"Exact-Frame Accuracy: {holdout_res['exact_frame_acc']}%")
    print(f"Per-Slot Accuracy:    {holdout_res['slot_acc']}\n")

    grouped = defaultdict(list)
    for fail in dev_res["failures"]:
        for r in fail["reasons"]:
            grouped[r].append(fail)

    print("=== DEV FAILURES GROUPED BY CAUSE (for Task 4) ===")
    for cause, items in sorted(grouped.items(), key=lambda x: -len(x[1])):
        print(f"\n[{len(items)} failures] {cause}")
        for it in items:
            print(f"  Row {it['row']} ({it['note']}): \"{it['utterance']}\" (awaiting={it['awaiting']})")
            print(f"    Expected : {it['expected']}")
            print(f"    Predicted: {it['predicted']}")

    if args.save_before:
        BEFORE_JSON.parent.mkdir(parents=True, exist_ok=True)
        BEFORE_JSON.write_text(json.dumps({"dev": dev_res, "holdout": holdout_res, "all": all_res}, indent=2), encoding="utf-8")
        print(f"\nSaved baseline to {BEFORE_JSON}")


if __name__ == "__main__":
    main()
