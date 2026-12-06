## Why
The team decided to make the NVIDIA LLM parser a **mandatory** part of Phase I. The rule-based NLU misreads
unusual phrasing; an open model served free from NVIDIA's OpenAI-compatible endpoint
(`https://integrate.api.nvidia.com/v1`, key from build.nvidia.com) can parse messages more flexibly. Route/schedule
tools and reply templates stay in Python, so the model can never invent transport data, and the rule-based parser
stays as the fallback so the app still runs with no key (assignment: no paid API may be mandatory).

The LLM work is split into three equal slices inside each member's own change:
- **Keshav** (`keshav-network-quality`): `src/llm_client.py` + OpenAI-format tool schemas
- **Mythili** (`mythili-memory-inspection`): LLM context from memory + `llm_calls` log
- **Ramesh** (`ramesh-nlu-evaluation`): `src/llm_nlu.py` parser + rules-vs-LLM comparison

This change holds the parts that join them. **Owner:** Likhith B A (2025AA05017) · **Branch:** `likhith/llm-integration` · **Effort:** ~4 h

## What Changes
- **Shared contract** `src/llm_types.py` (`LLMResponse`, `LLMClient`, `FakeLLM`, `NLUResult`, context dict shape),
  committed **first** so the three slices can be built in parallel.
- **Wiring:** `NLU_MODE=rules|llm` (default `rules`) in `ConversationManager`; every LLM call logged through
  `MemoryManager.log_llm_call`; the UI sidebar shows which parser answered each turn.
- **Evidence in both modes:** `run_evidence.py --nlu llm` writes `evidence/llm/`; T01–T10 must pass in both modes.
- **Report/video:** architecture diagram, L4/L5 sections and AI disclosure updated; video shows LLM mode and the fallback.

## Files this change may touch
`src/llm_types.py`, `tests/test_llm_types.py`, `src/conversation_manager.py`, `app.py`, `cli.py`,
`scripts/run_evidence.py` (`--nlu` flag only), `tests/test_conversation.py`, `docs/architecture.md`,
`docs/diagrams/*`, `report/report_src.md`, `README.md`, `evidence/llm/`.

## Out of scope
LLM-written replies, RAG or embeddings, letting the model call tools directly, fine-tuning, any L9–L16 claim.

## Capabilities
### Modified Capabilities
- `language-understanding`: a selectable LLM parser mode wired into the conversation pipeline.

## Impact
Merge order matters: contract first → Keshav, Mythili, Ramesh slices (any order) → wiring last.
