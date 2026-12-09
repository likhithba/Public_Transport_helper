# Individual Contribution Report — Ramesh Chaudhary (2025AA05931)

## 1. Owned Modules & Responsibilities

- **Validators (`src/validators.py`):** Deterministic input, time (`depart`/`arrive`, bare hours `1–6` -> PM, `now`), preference (`mode`, `optimise`), journey, and post-tool itinerary validation.
- **Intent Classifier (`src/intent_classifier.py`):** Weighted regex + entity-evidence intent classification across 10 core intents plus `provide_info` and `out_of_scope`.
- **Entity Extractor (`src/entity_extractor.py`):** Longest-alias-first exact matching, `difflib` fuzzy stop matching (cutoff `0.82`), directional cue-word role resolution, unknown place detection, time parsing, and preference extraction.
- **LLM NLU Parser & Offline/Online Evaluation (`src/llm_nlu.py`, `scripts/eval_nlu.py`, `tests/`, `evidence/`):** Labelled 65-utterance benchmark (`tests/data/nlu_labelled.csv`), before/after rule error analysis (`evidence/nlu_evaluation.md`), few-shot LLM NLU parser with strict validation and rule fallback, `FakeLLM` unit tests (`tests/test_llm_nlu.py`), and T01–T10 evidence generation.

## 2. Report Paragraph (Summary of Work)

I designed, verified, and evaluated the natural language understanding (NLU), input/output validation, and automated testing layers of the Public Transport Journey Helper. To benchmark NLU quality rigorously without overfitting, I created a 65-utterance labelled dataset (`tests/data/nlu_labelled.csv`) containing 35 fresh phrasings, 15 hard edge cases, and a locked 15-row holdout split before modifying any rules. Baseline evaluation (`scripts/eval_nlu.py`) uncovered three primary failure patterns: intent rule collisions (such as `"Book a trip..."` triggering `unsupported` and `"Start a fresh trip"` missing `new_journey`), false-positive `mode="bus"` extraction on station aliases like `"kempegowda bus station"`, and bare single-stop replies not binding to `source`/`destination` when `awaiting` was set. Fixing these three patterns with dedicated regression tests improved overall intent accuracy from 89.2% to 96.9% (and holdout exact-frame accuracy from 53.3% to 73.3%) while preserving sub-millisecond latency (~0.77 ms) and passing all 81 unit, integration, and T01–T10 evidence tests. Finally, I implemented `src/llm_nlu.py` with few-shot prompting, strict stop/time/preference validation, and deterministic fallback to rules, verified via offline `FakeLLM` tests.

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
- **Verification & ownership:** Every regex rule, validator threshold, `llm_nlu.py` validation/fallback path, and test assertion was personally reviewed, executed locally via `python -m pytest -q` (81 passed) and `python scripts/run_evidence.py` (T01–T10 passed), and benchmarked on my hand-labelled 65-row dataset. No unverified or black-box code was committed.

## 6. Viva Questions & Answers (Q21–Q24 + 3 New Code Questions)

**Q21. How are entities extracted?**
Longest-alias-first exact matching against `data/stops.csv`, followed by `difflib.get_close_matches` (cutoff `0.82`) over 1–3 word windows for typos. Roles (`source`/`destination`) come from cue words (`from`, `to`, `destination`) plus `awaiting` context for single-stop replies, while times and preferences use regexes and `validators.py`.

**Q22. How do you detect an unknown place?**
Phrases following a location cue (`from`, `to`, `towards`, `destination`, `reach`) that do not match any exact or fuzzy stop span and are not common stop-words are placed into `Entities.unknown_locations`. The dialogue manager reports the closest stop suggestion and refuses to save the unknown name into SQLite memory.

**Q23. How is intent confidence computed?**
Each intent sums the regex weights of its matching cue patterns plus entity evidence (e.g., detected locations or preferences). Confidence is computed as `top_score / sum_of_positive_scores`. If the top score is below the threshold (`1.0`), the classifier returns `provide_info` (when entities exist) or `out_of_scope`.

**Q24. Describe your test strategy.**
A 81-test `pytest` suite covering unit tests per module, end-to-end UC1–UC5 flows, negative inputs, simulated tool failures, Streamlit UI round-trips, NLU regression tests, and offline `FakeLLM` tests—paired with `scripts/run_evidence.py` (T01–T10) and `scripts/eval_nlu.py` (65-row benchmark with a locked 15-row holdout split) using a fixed demo clock (`TRANSPORT_DEMO_NOW=08:00`).

**Q25 (New — `src/llm_nlu.py` prompt design). How does `SYSTEM_PROMPT` in `src/llm_nlu.py` prevent the LLM from inventing intents or normalizing stop names prematurely?**
The system prompt explicitly enumerates the 12 allowed intents (`INTENT_RULES` keys plus `provide_info` and `out_of_scope`), requires a fixed 7-key JSON schema with `null` for unmentioned slots, instructs the model to copy place names verbatim as written by the user, and provides 4 few-shot examples covering full queries, arrival times, `awaiting` follow-ups, and history recall.

**Q26 (New — `src/llm_nlu.py` validation & fallback). What happens if the LLM hallucinates a non-existent stop, returns invalid JSON, or times out?**
`llm_nlu.parse()` never trusts raw model output: every `source` and `destination` string is passed through `RouteService.resolve_stop()`, routing unrecognized names into `Entities.unknown_locations`, and times/preferences are checked via `validators.validate_time` and `validate_preference`. If the client is unavailable, times out, returns malformed JSON, or outputs an unlisted intent, `parse()` falls back seamlessly to the deterministic rules parser (`source="rules"`) with `fallback_reason` recorded; invalid time strings set `time_error` directly without falling back.

**Q27 (New — Holdout evaluation). Why did you lock 15 rows as `holdout` in `tests/data/nlu_labelled.csv` before fixing the top 3 failure patterns?**
Tuning regexes directly against a single test set risks overfitting to specific test sentences. Locking 15 unseen utterances (`note=holdout`) in Git before editing `intent_classifier.py` or `entity_extractor.py` ensured an unbiased measurement of generalization (holdout exact-frame accuracy rose from 53.3% to 73.3% without ever inspecting holdout errors during the fix loop).