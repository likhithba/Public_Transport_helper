## Context
`generate_dataset.py` holds `STOPS` and `ROUTES` as Python tuples; the CSVs are derived from them.
`RouteService` reads the CSVs through `TransportData`.

## Decisions
- **Keep generation deterministic.** New stops and routes are added to the tuples, not hand-edited in CSVs.
- **New route must create at least one new transfer** with an existing route, so the coverage analysis changes
  in a visible way (good for the video).
- **`get_route_details`** lives in `RouteService` and returns a dict; registration in `ToolRegistry` follows the
  existing `ToolSpec` pattern (args `{"route_short": str}`, required `("route_short",)`). Unknown routes return
  `None`, not an exception.
- **Integrity checks** (each one a function returning a list of problems):
  1. every `route_stops.stop_id` exists in `stops.csv`; 2. offsets strictly increase along each route;
  3. every route has trips and they fall within 04:00–23:59; 4. every alias maps to exactly one stop;
  5. inbound is the exact reverse of outbound; 6. every stop is reachable from Majestic within one transfer.
- **Coverage** uses `RouteService.find_routes` directly (no new search logic), so it measures the real tool.

## LLM slice A: client + tool schemas (mandatory)
- `class NvidiaLLMClient(LLMClient)` from `src/llm_types.py`. Uses the `openai` package with
  `base_url=NVIDIA_BASE_URL` (default `https://integrate.api.nvidia.com/v1`), `api_key=NVIDIA_API_KEY`,
  `model=NVIDIA_MODEL`, `timeout=LLM_TIMEOUT_S` (default 15), temperature 0, max 300 tokens.
- `available()` = key and model both set; makes no network call.
- `complete_json(system, user)`: sends system + user messages and asks for JSON only. Catches **every**
  exception (timeout, HTTP 401/429/5xx, connection) and returns `LLMResponse(ok=False, error=...)`. Never logs the key.
- If the endpoint rejects `response_format={"type": "json_object"}` for the chosen model, retry once without it
  (the parser validates the JSON anyway).
- `ToolRegistry.to_openai_tools()` maps each `ToolSpec` to
  `{"type": "function", "function": {"name", "description", "parameters": {"type": "object", "properties", "required"}}}`,
  with Python types mapped to JSON-schema types (`str→string`, `int→integer`, `list→array`).
- Tests use a stubbed `openai` client (monkeypatch) and never hit the network. One live smoke test is skipped unless `NVIDIA_API_KEY` is set.

## Risks / Trade-offs
- Free-tier rate limits/model availability can change → the client must fail softly; the app falls back to rules.
- New aliases may collide with existing words in `entity_extractor.COMMON_WORDS` → pick unambiguous names and add
  an extractor test (ask Ramesh to review that test).
