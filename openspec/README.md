# Group 87 · remaining work (OpenSpec)

Likhith's part (architecture, orchestration, tool registry, dialogue manager, UI, report) is done.
The remaining work is **three equal changes (~13 h each)**, one per member, plus a short Likhith integration change.
**The NVIDIA LLM parser is mandatory.** Each member owns one LLM slice inside their own change.

| Member | Change | Branch | Core feature | Mandatory LLM slice | Experimental artifact | Reviews |
|---|---|---|---|---|---|---|
| Keshav | `keshav-network-quality` | `keshav/network-quality` (+ `keshav/llm-client`) | +2 stops, +1 route, `get_route_details` tool | `src/llm_client.py` (NVIDIA endpoint) + OpenAI tool schemas | dataset integrity + network coverage | `validators.py` |
| Mythili | `mythili-memory-inspection` | `mythili/memory-inspection` | session list/summary/export/purge + inspector CLI | `build_llm_context` + `llm_calls` log | memory benchmark | `route_service.py`, `schedule_service.py` |
| Ramesh | `ramesh-nlu-evaluation` | `ramesh/nlu-evaluation` | fixes for top 3 NLU failure patterns | `src/llm_nlu.py` parser with rule fallback | NLU accuracy before/after + rules vs LLM comparison | `dialogue_manager.py` |
| Likhith | `likhith-llm-integration` | `likhith/llm-integration` | shared contract `src/llm_types.py` (first) + wiring `NLU_MODE` (last) | - | evidence T01–T10 in both modes | one PR review |

## Order (only these steps depend on each other)
1. **Module imports to `main`:** Keshav → Mythili → Ramesh → Likhith (see `docs/git_plan.md`).
2. **Likhith commits `src/llm_types.py`.** Everyone pulls. From here, all three slices are built in parallel against `FakeLLM`.
3. **Keshav merges `keshav/llm-client` early.** Ramesh's live comparison (task 6.4) needs it.
4. All member PRs merged → **Likhith wires `NLU_MODE`** and runs evidence in both modes.

## How each member works
1. Read your folder in this order: `proposal.md` → `design.md` → `specs/*/spec.md` → `tasks.md`.
2. Work through `tasks.md`, ticking `- [ ]` → `- [x]` in your own commits. Every **Scenario** in your spec needs a test.
3. Tests never call the network (use `FakeLLM` or a stub); `python -m pytest -q` must pass without a key.
4. Open a Pull Request to `main`; Likhith reviews and merges.

## Rules
- Touch only the files listed in your `proposal.md`. If you need another file, ask its owner first.
- Your NVIDIA key lives only in your own `.env` (git-ignored). Never commit, paste or screenshot it.
- The app must still work with `NLU_MODE=rules` and no key (the assignment forbids mandatory paid APIs).
- Commit from your own GitHub account. Never fabricate results, screenshots, commit IDs or timestamps.
- Write your own words in `docs/contrib/<name>.md`, including your challenge resolved and your AI-use declaration.

## Optional CLI
`npm install -g @fission-ai/openspec`, then `openspec list`, `openspec show <change>`, `openspec validate --all --strict`.
The Markdown files work without it.
