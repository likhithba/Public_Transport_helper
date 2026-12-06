## ADDED Requirements

### Requirement: Labelled NLU evaluation set
The project SHALL include a labelled evaluation set of at least 60 utterances with expected intent and slots,
including at least 15 holdout rows that are never used to tune rules.

#### Scenario: Set is well formed
- **WHEN** the test suite loads `tests/data/nlu_labelled.csv`
- **THEN** every row has an utterance and a known intent, and every stop id exists in the dataset

### Requirement: NLU evaluation report
The project SHALL include `scripts/eval_nlu.py`, which reports intent accuracy, per-slot accuracy, exact-frame
accuracy, holdout accuracy, a confusion table and the list of failed utterances in `evidence/nlu_evaluation.md`.

#### Scenario: Report generated
- **WHEN** the script runs with the demo clock at 08:00
- **THEN** the report contains all listed metrics and every failure shows the expected and predicted values

### Requirement: LLM parser with rule fallback
The system SHALL provide `llm_nlu.parse`, which asks the LLM for a JSON interpretation of the message and its
context, validates every value with the existing stop resolver and validators, returns the same intent and entity
structure as the rule-based parser, and SHALL fall back to the rule-based parser on any LLM failure.

#### Scenario: Valid LLM output
- **WHEN** the fake LLM returns `{"intent":"plan_journey","source":"Majestic","destination":"Whitefield","time":"9 am"}`
- **THEN** the result has source `MAJ`, destination `WHF`, time 540 and `source="llm"`

#### Scenario: Invalid JSON falls back
- **WHEN** the fake LLM returns text that is not valid JSON
- **THEN** the rule-based result is returned with `source="rules"` and a fallback reason

#### Scenario: Hallucinated stop is rejected
- **WHEN** the fake LLM returns destination "Mars"
- **THEN** "Mars" is listed as an unknown place and no destination is set

#### Scenario: Context is used for a follow-up
- **WHEN** the context names Majestic → Electronic City and the fake LLM returns `{"intent":"modify_journey","time":"9 am"}` for "what if I leave at 9?"
- **THEN** the result has intent `modify_journey`, time 540 and no new source or destination

### Requirement: Rule versus LLM comparison
The project SHALL report intent accuracy, slot accuracy, holdout accuracy, median and p95 latency and fallback rate
for both parsers on the same labelled set in `evidence/nlu_comparison.md`.

#### Scenario: Comparison generated
- **WHEN** `eval_nlu.py --mode both` runs with a valid key
- **THEN** the report has one column per parser for every metric and lists the utterances where they disagree

## MODIFIED Requirements

### Requirement: Entity extraction
The system SHALL extract stops (exact alias or fuzzy match), their source/destination role, unknown place names,
a time with its depart/arrive type, the transport mode and the optimisation preference from one message, and SHALL
correctly handle every utterance in the regression suite `tests/test_nlu.py`, which covers at least three failure
patterns found by the evaluation.

#### Scenario: Typo in a stop name
- **WHEN** the user types "I need to go to whitfeild"
- **THEN** the destination is resolved to Whitefield

#### Scenario: Invalid time
- **WHEN** the user types "at 25:70"
- **THEN** a time error is reported and no time is stored

#### Scenario: Fixed failure patterns stay fixed
- **WHEN** `tests/test_nlu.py` runs
- **THEN** every regression utterance produces its labelled intent and slots
