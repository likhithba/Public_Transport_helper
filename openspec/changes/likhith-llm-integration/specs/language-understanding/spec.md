## ADDED Requirements

### Requirement: Selectable NLU mode
The system SHALL read `NLU_MODE` (`rules` or `llm`, default `rules`). In `llm` mode each turn SHALL be parsed with
the LLM parser using context from memory, every LLM call SHALL be logged, and the dialogue manager SHALL receive
the same intent and entity structure in both modes.

#### Scenario: Default mode needs no key
- **WHEN** `NLU_MODE` is unset and `NVIDIA_API_KEY` is unset
- **THEN** the application behaves exactly as before and all existing tests pass

#### Scenario: LLM mode with a working model
- **WHEN** `NLU_MODE=llm` and the (fake) LLM returns a valid journey
- **THEN** the reply is built from tool results, `BotReply.nlu_source` is `llm` and one `llm_calls` row is written

#### Scenario: LLM mode falls back
- **WHEN** `NLU_MODE=llm` and the LLM call fails
- **THEN** the turn is still answered using the rule-based parser, `nlu_source` is `rules` and the fallback reason is shown

### Requirement: Evidence in both modes
The evidence runner SHALL accept `--nlu rules|llm` and the documented tests T01–T10 SHALL be executed and reported
in both modes.

#### Scenario: LLM-mode evidence
- **WHEN** `python scripts/run_evidence.py --nlu llm` runs with a valid key
- **THEN** transcripts and a results table are written to `evidence/llm/`, showing the parser used for each turn
