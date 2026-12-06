## Why
The rule-based NLU is the weakest part of the system and the most likely viva target. Nothing currently measures
how well it works. Ramesh owns validation and NLU, so this change builds a labelled evaluation set, measures intent
and slot accuracy (the experimental artifact), and fixes the most common failure patterns with before/after numbers.

**Owner:** Ramesh Chaudhary (2025AA05931) · **Branch:** `ramesh/nlu-evaluation` · **Effort:** ~13 h (9 h evaluation + 4 h mandatory LLM slice)

## What Changes
- **Labelled set** `tests/data/nlu_labelled.csv`: ≥ 60 utterances with expected intent and slots; ≥ 30 written
  fresh (not copied from existing tests or transcripts) and ≥ 10 deliberately hard (typos, odd word order, mixed requests).
- **`scripts/eval_nlu.py`**: intent accuracy, per-slot accuracy, confusion table and a failure list →
  `evidence/nlu_evaluation.md`.
- **Fix ≥ 3 failure patterns** found by the evaluation in `entity_extractor.py` / `intent_classifier.py`, each with
  a regression test; record before/after accuracy.
- **LLM slice C (mandatory):** `src/llm_nlu.py`: prompt, JSON parsing into the existing intent + `Entities`
  structure, validation against the stop resolver and validators, rule-based fallback on any failure.
  `eval_nlu.py --mode rules|llm|both` → `evidence/nlu_comparison.md`. Contract: `src/llm_types.py`.

## Files this change may touch
`src/validators.py`, `src/entity_extractor.py`, `src/intent_classifier.py`, `tests/data/nlu_labelled.csv`,
`scripts/eval_nlu.py`, `tests/test_validation.py`, `tests/test_nlu.py`, `evidence/nlu_evaluation.md`,
`src/llm_nlu.py`, `tests/test_llm_nlu.py`, `evidence/nlu_comparison.md`,
`evidence/test_results.md` (by re-running `scripts/run_evidence.py`), `docs/contrib/ramesh.md`, `docs/reviews/ramesh_review.md`.

## Out of scope
Removing the rule-based NLU (it stays as the fallback), calling the endpoint directly (use Keshav's client),
wiring the parser into the app (Likhith), changes to the dialogue manager's decision logic.

## Capabilities
### Modified Capabilities
- `language-understanding`: measured accuracy, a regression-tested labelled set, fixes for the top failure patterns,
  and an LLM parser with rule fallback compared against the rules on the same set.

## Impact
Changing regexes can break existing conversation tests → the full suite and `run_evidence.py` must still pass.
