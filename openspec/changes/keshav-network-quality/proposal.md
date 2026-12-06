## Why
The demo network is small (18 stops) and nothing proves the data is internally consistent. Keshav owns the
dataset and the route/schedule tools, so this change makes the network bigger, adds a route-detail tool, and
produces two pieces of evidence: a dataset integrity check and a network coverage analysis (Appendix A's
"experimental artifact").

**Owner:** Keshav Kumar Kashyap (2025AA05007) · **Branch:** `keshav/network-quality` · **Effort:** ~13 h (9 h network + 4 h mandatory LLM slice)

## What Changes
- Extend the generator with **2 new stops and 1 new route** (synthetic names), updating CSVs and tests.
- New tool **`get_route_details(route_short)`**: ordered stops, mode, first/last departure, headway, fare rule.
- New script **`scripts/validate_dataset.py`**: referential and timetable integrity checks; non-zero exit on failure.
- New script **`scripts/network_coverage.py`**: for every ordered stop pair, direct / 1-transfer / unreachable,
  number of options and best ride time → `evidence/network_coverage.md`.
- **LLM slice A (mandatory):** `src/llm_client.py` with `NvidiaLLMClient` for NVIDIA's OpenAI-compatible endpoint
  (`https://integrate.api.nvidia.com/v1`): config from `.env`, timeout, never raises. Plus
  `ToolRegistry.to_openai_tools()`, which exports every tool in OpenAI function-tool format. Contract: `src/llm_types.py`.

## Files this change may touch
`data/generate_dataset.py`, `data/*.csv`, `src/route_service.py`, `src/schedule_service.py`,
`src/tool_registry.py` (registration lines for the new tool only), `scripts/validate_dataset.py`,
`scripts/network_coverage.py`, `tests/test_routes.py`, `tests/test_schedules.py`, `tests/test_dataset.py`,
`evidence/dataset_validation.md`, `evidence/network_coverage.md`, `src/llm_client.py`, `tests/test_llm_client.py`,
`requirements.txt` (add `openai`), `.env.example` (LLM variables), `src/tool_registry.py` (`to_openai_tools` method), `docs/contrib/keshav.md`, `docs/reviews/keshav_review.md`.

## Out of scope
Parsing messages with the LLM (Ramesh), LLM call logging (Mythili), wiring into the app (Likhith), more than one transfer, weekday/weekend timetables, real BMTC/Metro data, changes to the dialogue manager or UI.

## Capabilities
### Modified Capabilities
- `transport-network`: larger network, route-detail tool, integrity and coverage evidence.
- `tool-calling`: NVIDIA LLM client and OpenAI-format tool schema export.

## Impact
Existing tests that hard-code stop counts must be updated. All 51 existing tests must still pass.
