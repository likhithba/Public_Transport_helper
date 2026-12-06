## Context
`EntityExtractor.extract(text) -> Entities` and `IntentClassifier.classify(text, entities, awaiting) -> IntentResult`
are pure functions of the text (plus the awaiting slot), so they can be evaluated offline without the database.

## Decisions
- **CSV columns:** `utterance, awaiting, intent, source, destination, time_min, time_type, mode, optimise, note`.
  Empty cell = slot not expected. Stops use stop ids (e.g. `MAJ`). `time_min` is minutes since midnight.
- **Metrics:** intent accuracy; per-slot accuracy over rows where the slot is expected or predicted; exact-frame
  accuracy (all slots right); the `TRANSPORT_DEMO_NOW=08:00` clock is set so "now" is stable.
- **Fix loop:** run eval → group failures by cause → fix the 3 largest groups → add each fixed utterance as a
  regression test in `tests/test_nlu.py` → rerun eval. Keep both runs in the report (honest before/after, including
  any regressions).
- **Hold-out:** mark 15 rows `note=holdout`; write them before fixing and never tune on them; report holdout accuracy
  separately so the improvement isn't just overfitting.

## LLM slice C: parser + comparison (mandatory)
- `parse(text, context, client, extractor, classifier, awaiting) -> NLUResult` (types in `src/llm_types.py`).
- **Prompt:** system message lists the allowed intents (the 10 rule intents in `INTENT_RULES` plus `provide_info` and
  `out_of_scope`), the JSON keys `intent, source, destination, time, time_type, mode, optimise`, the allowed values,
  and "reply with JSON only; use null when not mentioned; copy place names as the user wrote them". The user message
  is the context JSON (from `build_llm_context`) plus the new utterance. Include 3–4 short examples (few-shot).
- **Validation (never trust the model):** JSON must parse; the intent must be allowed; place names go through
  `RouteService.resolve_stop` and anything unresolved becomes `unknown_locations`; time goes through
  `validators.validate_time`; mode and optimise go through `validate_preference`. Build a real `Entities` object.
- **Fallback:** no client, `available()` false, `ok=False`, bad JSON, unknown intent → rules result with
  `source="rules"` and `fallback_reason` set. An invalid time from the LLM is reported as `time_error`
  (same as the rules), not as a fallback.
- **Comparison:** `eval_nlu.py --mode both` runs both parsers on the same labelled set, including holdout, and reports
  accuracy, holdout accuracy, median and p95 latency, and fallback rate. Each utterance has no prior context
  except its `awaiting` value. It needs Keshav's merged client and a real key.

## Risks / Trade-offs
- Over-fitting regexes to the test set → the holdout split guards against it.
- The LLM may be *worse* on some rows or slower than useful → report it honestly; that is a valid finding.
- Broad regex changes can misfire elsewhere → the full pytest suite and `run_evidence.py` are the safety net.
