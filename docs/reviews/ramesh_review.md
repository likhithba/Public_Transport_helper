# Cross-Module Review

- Reviewer: Ramesh Chaudhary
- Module reviewed: `src/dialogue_manager.py`
- Module owner: Likhith B A (with Nishtala Mythili)
- Date: 2026-12-09

## 1. What the module does

`DialogueManager` implements the frame-based state tracker and decision engine for each conversational turn. It merges newly extracted entities into a deep copy of the current journey frame (`_merge`), checks for missing required slots (`source`, `destination`, `time`), invokes route/schedule/comparison tools (`_search`), validates tool outputs before presenting itineraries, and coordinates clarification prompts, history recall, and resets.

## 2. Inputs and outputs checked

Reviewed the following methods and data structures:
- `TurnOutcome` dataclass (`text`, `state`, `action`, `changes`, `errors`)
- `DialogueManager._suggest`
- `DialogueManager._merge`
- `DialogueManager._missing`
- `DialogueManager._search`

## 3. Issues found

| Function | Finding | Severity |
|---|---|---|
| `_merge` | When `validate_preference` returns `ok=False` (e.g., an unsupported mode or optimisation value), the failure is silently ignored instead of appending an error message to `errors`. | Low |
| `_merge` | If a user provides three or more unassigned stops in a single utterance, stops beyond the first two overwrite `dst` repeatedly inside the `for stop in ent.unassigned_stops` loop instead of flagging ambiguity. | Low |
| `_search` | `self.names[state["source"]]` and `self.names[state["destination"]]` assume stop IDs are always present in `self.names`; a corrupted or manually edited SQLite state row would raise `KeyError`. | Low |
| `_search` | When `itineraries` is empty after `V.validate_itinerary` filtering, `no_schedule` is returned even if `s.data` had raw trips that failed output validation (could mask a schema bug as a timetable gap). | Medium |

## 4. Tests and manual checks performed

- Reviewed multi-turn dialogue flows in `tests/` and `scripts/run_evidence.py` (T01–T10).
- Verified slot rollback behavior when `source == destination` (T07) and verified unknown stops are rejected without polluting memory (T06).
- Verified `V.validate_itinerary` filtering in `_search` and tool-failure fallback handling (T10).
- Ran the complete test suite (`python -m pytest -q`): all 62 tests pass.

## 5. Suggested improvements

1. Append a user-friendly validation message to `errors` in `_merge` if `validate_preference` returns `ok=False`.
2. Warn the user when more than two stops are mentioned in a single turn rather than silently overwriting `destination`.
3. Use `self.names.get(stop_id, stop_id)` in `_search` as a defensive fallback against `KeyError`.
4. Distinguish between zero scheduled trips (`len(s.data) == 0`) and itineraries rejected by `V.validate_itinerary` so validation errors are logged clearly.

No changes were made to `src/dialogue_manager.py`. Findings are shared for the module owner's review.