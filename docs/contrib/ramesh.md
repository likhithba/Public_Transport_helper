# Individual Contribution Report — Ramesh Chaudhary (2025AA05931)

## 1. Owned Modules & Responsibilities

- **Validators (`src/validators.py`):** Deterministic input, time (`depart`/`arrive`, bare hours `1–6` -> PM, `now`), preference (`mode`, `optimise`), journey, and post-tool itinerary validation.
- **Intent Classifier (`src/intent_classifier.py`):** Weighted regex + entity-evidence intent classification across 10 core intents plus `provide_info` and `out_of_scope`.
- **Entity Extractor (`src/entity_extractor.py`):** Longest-alias-first exact matching, `difflib` fuzzy stop matching (cutoff `0.82`), directional cue-word role resolution, unknown place detection, time parsing, and preference extraction.
- **LLM NLU Parser & Offline/Online Evaluation (`src/llm_nlu.py`, `scripts/eval_nlu.py`, `tests/`, `evidence/`):** Labelled 65-utterance benchmark (`tests/data/nlu_labelled.csv`), before/after rule error analysis (`evidence/nlu_evaluation.md`), few-shot LLM NLU parser with strict validation and rule fallback, `FakeLLM` unit tests (`tests/test_llm_nlu.py`), and T01–T10 evidence generation.

## 2. Report Paragraph (Summary of Work)

I designed, verified, and evaluated the natural language understanding (NLU), input/output validation, and automated testing layers of the Public Transport Journey Helper. To benchmark NLU quality rigorously without overfitting, I created a 65-utterance labelled dataset (`tests/data/nlu_labelled.csv`) containing 35 fresh phrasings, 15 hard edge cases, and a locked 15-row holdout split before modifying any rules. Baseline evaluation (`scripts/eval_nlu.py`) uncovered three primary failure patterns: intent rule collisions (such as `"Book a trip..."` triggering `unsupported` and `"Start a fresh trip"` missing `new_journey`), false-positive `mode="bus"` extraction on station aliases like `"kempegowda bus station"`, and bare single-stop replies not binding to `source`/`destination` when `awaiting` was set. Fixing these three patterns with dedicated regression tests improved overall intent accuracy from 89.2% to 96.9% (and holdout intent accuracy from 80.0% to 86.7%, while holdout exact-frame accuracy held steady at 73.3%) while preserving sub-millisecond latency (~0.77 ms) and passing all 140 unit, integration, and T01–T10 evidence tests. Finally, I implemented `src/llm_nlu.py` with few-shot prompting, strict stop/time/preference validation, and deterministic fallback to rules, verified via offline `FakeLLM` tests.

## 3. Technical Challenge Resolved (In My Own Words)

The core challenge in my slice was handling messy, ambiguous human phrasing deterministically without relying on an external LLM at runtime, while still guaranteeing zero hallucinated stops or invalid schedules. Specifically, cue words overlap in natural speech: `"bus"` can refer to a preferred travel mode or be part of a stop alias (`"kempegowda bus station"`), `"book"` can mean buying a ticket (unsupported) or planning a trip (`"book a trip from X to Y"`), and a single-word reply like `"Whitefield"` only makes sense when paired with the dialogue state's `awaiting` slot. By isolating a locked 15-row holdout set first, grouping dev failures by root cause, and adding targeted negative lookaheads, intent score guards, and `awaiting`-aware slot assignment—backed by post-LLM validation and rule fallback in `src/llm_nlu.py`—I eliminated these false positives without breaking any existing multi-turn flows.

## 4. Commit IDs on `ramesh/nlu-evaluation`

- `f8a1a7c` — Task 2: add labelled NLU dataset (65 rows) and schema validation test
- `7ded239` — Task 3: add NLU evaluation script and record before baseline
- `6615d92` — Task 3: add NLU evaluation script and record clean before baseline
- `74b38b0` — Task 4.1: fix intent rule collisions and add regression tests
- `d1cae5f` — Task 4.2-4.3: fix bus station mode false positive and awaiting stop resolution
- `8020c14` — Task 5: add before/after NLU evaluation report and refresh T01-T10 evidence
- `40dd570` — Task 6.2-6.3: implement LLM NLU parser and FakeLLM unit tests
- `31898f4` — Task 6.4-6.5: add --mode rules|llm|both support and offline comparison baseline

## 5. Individual AI-Use Declaration

- **Tools used:** Claude / Gemini coding assistants used during initial scaffolding, rule-pattern debugging, test case brainstorming, and documentation formatting.
- **Verification & ownership:** Every regex rule, validator threshold, `llm_nlu.py` validation/fallback path, and test assertion was personally reviewed, executed locally via `python -m pytest -q` (140 passed) and `python scripts/run_evidence.py` (T01–T10 passed), and benchmarked on my hand-labelled 65-row dataset. No unverified or black-box code was committed.
