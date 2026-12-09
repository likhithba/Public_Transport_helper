## 1. Contract (do this first, today)
- [x] 1.1 Commit `src/llm_types.py` + `tests/test_llm_types.py` to `main` (right after the module imports) and tell the team to pull
- [ ] 1.2 Create a free key at build.nvidia.com; with the team, pick one `NVIDIA_MODEL` from a model page offering a free endpoint; share the model id (never the key)

## 2. Wiring (after Keshav, Mythili and Ramesh have merged their LLM slices)
- [x] 2.1 `git checkout -b likhith/llm-integration`
- [x] 2.2 `ConversationManager`: `NLU_MODE` switch, call `build_llm_context` → `llm_nlu.parse` → `log_llm_call`
- [x] 2.3 `BotReply.nlu_source` + `fallback_reason`; show them in `cli.py` transcripts and the `app.py` sidebar
- [x] 2.4 Tests in `tests/test_llm_integration.py` for the three scenarios (use `FakeLLM`, no network)

## 3. Evidence
- [x] 3.1 `run_evidence.py --nlu rules|llm` (output to `evidence/llm/` for llm mode)
- [ ] 3.2 Run both modes with a real key; investigate and record any FAIL honestly (don't edit transcripts)

## 4. Docs, report, video
- [x] 4.1 Add the LLM parser + fallback to both architecture diagrams; rerender PNGs
- [ ] 4.2 Update report sections 4, 5, 7 and 10 (AI disclosure now also covers the NVIDIA model used *in* the app)
- [x] 4.3 README: `.env` setup for `NVIDIA_API_KEY`, `NVIDIA_MODEL`, `NLU_MODE`; rules mode stays the default
- [ ] 4.4 Video: one UC3 run in `llm` mode, then unset the key and show the same turn falling back to rules
- [ ] 4.5 PR `likhith/llm-integration → main`; ask one member to review it before you merge
