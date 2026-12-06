## Context
Three members build the LLM slices in parallel. To avoid waiting on each other, the interfaces live in one small
file (`src/llm_types.py`) that is merged before anyone starts. Each slice is tested only against `FakeLLM`.

## Interface contract (see `src/llm_types.py` for the code)
| Owner | Provides | Signature |
|---|---|---|
| Likhith | contract | `LLMResponse`, `LLMClient` (abstract), `FakeLLM`, `NLUResult`, context dict shape (module docstring) |
| Keshav | `src/llm_client.py` | `class NvidiaLLMClient(LLMClient)`: reads `NVIDIA_API_KEY`, `NVIDIA_BASE_URL`, `NVIDIA_MODEL`, `LLM_TIMEOUT_S`; `available()`, `complete_json(system, user)` (never raises) |
| Keshav | `ToolRegistry.to_openai_tools()` | `list[dict]` in OpenAI function-tool format |
| Mythili | `MemoryManager.build_llm_context(sid, max_turns=4) -> dict` | the context dict shape |
| Mythili | `MemoryManager.log_llm_call(sid, turn, model, ok, latency_ms, used_fallback, error)` | writes `llm_calls` |
| Ramesh | `llm_nlu.parse(text, context, client, extractor, classifier, awaiting) -> NLUResult` | falls back to rules on any failure |

## Wiring decisions
- `ConversationManager.__init__` builds `NvidiaLLMClient()` only when `NLU_MODE=llm`; otherwise nothing changes.
- Per turn in `llm` mode: `ctx = memory.build_llm_context(sid)` → `res = llm_nlu.parse(...)` → `memory.log_llm_call(...)`
  → `res.intent`/`res.entities` go into the **unchanged** `DialogueManager.handle`.
- `BotReply` gains `nlu_source` ("llm" / "rules") and `fallback_reason`; transcripts and the sidebar show both.
- Model choice: one free-endpoint model the team agrees on (in `.env`); temperature 0; if median latency > 3 s, switch to a smaller model.

## Risks / Trade-offs
- Free-tier limits or model availability can change before the demo → record the video segment early; rules mode always works.
- Latency 1–5 s vs ~8 ms → shown honestly in Ramesh's comparison and the report.
