## 1. Import your module (one-time, before branching)
- [ ] 1.1 Clone the repo, copy your files from the project zip, run your tests, commit + push to `main` (see `docs/git_plan.md`, order 1)
- [x] 1.2 `git checkout -b keshav/network-quality`

## 2. Extend the network
- [x] 2.1 Add 2 stops (with aliases) and 1 route to `STOPS`/`ROUTES` in `data/generate_dataset.py`; regenerate CSVs
- [x] 2.2 Update tests that depend on stop/route counts; add a test that each new stop is reachable from Majestic
- [ ] 2.3 Add an extractor test for each new stop name (e.g. "from <new stop> to Majestic") and ask Ramesh to review it

## 3. Route detail tool
- [x] 3.1 Implement `RouteService.get_route_details(route_short)`
- [x] 3.2 Register it in `ToolRegistry._register_defaults` (follow the existing `ToolSpec` pattern)
- [x] 3.3 Tests: known route, unknown route, and that the call is logged in `tool_calls`

## 4. Dataset integrity evidence
- [x] 4.1 Write `scripts/validate_dataset.py` with the six checks from design.md
- [x] 4.2 `tests/test_dataset.py`: one test per check, including one deliberately broken input per check
- [x] 4.3 Run it; commit `evidence/dataset_validation.md`

## 5. Coverage experiment
- [x] 5.1 Write `scripts/network_coverage.py` (uses `RouteService.find_routes`)
- [x] 5.2 Run it **before** your network extension (checkout main) and **after**; put both tables in `evidence/network_coverage.md`
- [x] 5.3 Write 3â€“5 sentences interpreting the numbers (direct vs transfer share, slowest pairs, what the new route improved; today all 306 pairs are reachable, so keep it that way)

## 6. LLM slice A: NVIDIA client + tool schemas (mandatory)
- [x] 6.1 Pull `main` so you have `src/llm_types.py` (Likhith's contract). Create your free key at build.nvidia.com; put it only in your own `.env`
- [x] 6.2 `src/llm_client.py`: `NvidiaLLMClient(LLMClient)` per design.md (config from env, timeout, never raises, JSON retry)
- [x] 6.3 `ToolRegistry.to_openai_tools()` with JSON-schema type mapping
- [x] 6.4 `tests/test_llm_client.py`: no key, timeout, HTTP 429, success (stubbed `openai`), schema export; live smoke test skipped without a key
- [x] 6.5 Add `openai` to `requirements.txt` and `NVIDIA_API_KEY=`, `NVIDIA_BASE_URL=`, `NVIDIA_MODEL=`, `LLM_TIMEOUT_S=15`, `NLU_MODE=rules` to `.env.example`
- [ ] 6.6 Run the live smoke test once with your key; note the model and median latency in `docs/contrib/keshav.md`
- [ ] 6.7 **Merge this slice early** (it can be its own PR `keshav/llm-client`): Ramesh's live comparison and Likhith's wiring need it

## 7. Merge
- [x] 7.1 `python -m pytest -q` passes (all old + new tests)
- [ ] 7.2 Open a PR `keshav/network-quality â†’ main`; Likhith reviews and merges

## 8. Shared contribution tasks (same for every member)
- [x] 8.1 Cross-module review of `src/validators.py` â†’ `docs/reviews/keshav_review.md` (template in `CONTRIBUTIONS.md`)
- [ ] 8.2 `docs/contrib/keshav.md`: report paragraph (what you built, evidence, challenge resolved in your own words), commit IDs, your individual AI-use declaration
- [ ] 8.3 Rehearse your video segment (â‰ˆ3 min: generator, `find_routes`, live coverage run, LLM client smoke test, your tests)
- [ ] 8.4 Answer viva Q12â€“16 out loud without notes; add 3 more questions about your new code (incl. the LLM client) to `docs/contrib/keshav.md`

