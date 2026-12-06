## ADDED Requirements

### Requirement: Session listing and summary
The memory manager SHALL list sessions ordered by last activity and SHALL return a summary for one session with
its turn count, journey count, tool-call count, tool-error count and current journey state.

#### Scenario: Summary after a planned journey
- **WHEN** a session plans one journey and `session_summary` is called
- **THEN** it reports at least one turn, one journey and the tool calls made, and the state shows the stored stops

#### Scenario: Unknown session
- **WHEN** `session_summary("does-not-exist")` is called
- **THEN** it returns `None` and creates no rows

### Requirement: Session export
The memory manager SHALL export all stored data for a session as a JSON-serialisable dictionary.

#### Scenario: Export round trip
- **WHEN** a session is exported and written with `json.dumps`
- **THEN** the output contains its messages, journey state, journey history and tool calls

### Requirement: Session purge
The memory manager SHALL delete sessions inactive for longer than a given number of days from every memory
table (including `llm_calls`) in a single transaction, and the inspector CLI SHALL only purge when `--yes` is given.

#### Scenario: Old session purged, recent kept
- **WHEN** one session is older than the cutoff and one is recent and `purge_sessions` runs
- **THEN** only the old session's rows are removed from all five tables

#### Scenario: Dry run
- **WHEN** `inspect_memory.py --purge 30` runs without `--yes`
- **THEN** it prints what would be deleted and deletes nothing

### Requirement: Memory inspector CLI
The project SHALL include `scripts/inspect_memory.py`, which prints a Markdown view of a session's state, recent
messages, journey history and tool calls.

#### Scenario: Inspect the evidence session
- **WHEN** the inspector runs on the session from evidence test T05
- **THEN** it shows the HSR Layout → Whitefield journey and the reset recorded in journey history

### Requirement: Memory benchmark
The project SHALL include `scripts/memory_benchmark.py`, which measures restart persistence, session isolation and
operation latency on a temporary database and writes `evidence/memory_benchmark.md`.

#### Scenario: Benchmark report
- **WHEN** the benchmark runs
- **THEN** the report shows PASS/FAIL for persistence and isolation, and p50/p95 latency for get_state, save_state and add_message

### Requirement: LLM context from memory
The memory manager SHALL build the LLM context from the stored journey frame, using stop names and a readable time,
and the most recent turns of the session, in the shape defined in `src/llm_types.py`.

#### Scenario: Follow-up context
- **WHEN** a session has planned Majestic → Electronic City and `build_llm_context` is called
- **THEN** the context state names Majestic and Electronic City and the recent turns end with the latest assistant reply

#### Scenario: Empty session
- **WHEN** `build_llm_context` is called for a session with no messages
- **THEN** every state slot is null and `recent_turns` is empty

### Requirement: LLM call log
The memory manager SHALL record every LLM call with model, success, latency, whether the fallback was used and any
error in an `llm_calls` table, created without breaking existing databases, and SHALL never store the API key.

#### Scenario: Fallback is logged
- **WHEN** `log_llm_call` records a failed call that used the rule-based fallback
- **THEN** an `llm_calls` row with `ok=0` and `used_fallback=1` is written and appears in `session_summary`

#### Scenario: Old database still opens
- **WHEN** a database created before this change is opened
- **THEN** the `llm_calls` table is added and existing data is unchanged
