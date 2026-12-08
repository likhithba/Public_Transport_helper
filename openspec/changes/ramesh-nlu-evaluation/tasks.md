## 1. Import your module (one-time, before branching)
- [x] 1.1 After Mythili's import, pull, copy your files from the project zip, run `tests/test_validation.py`, commit + push to `main` (`docs/git_plan.md`, order 3)
- [x] 1.2 `git checkout -b ramesh/nlu-evaluation`

## 2. Labelled set
- [x] 2.1 Write `tests/data/nlu_labelled.csv` (≥ 60 rows, ≥ 30 fresh, ≥ 10 hard, 15 marked `holdout`) **before** changing any rule
- [x] 2.2 Test that loads the CSV and checks it is well formed

## 3. Evaluation (before)
- [x] 3.1 `scripts/eval_nlu.py` with all metrics from design.md
- [x] 3.2 Run it; save the "before" results; group the failures by cause

## 4. Fix the top 3 failure patterns
- [x] 4.1 Fix pattern 1 + regression tests in `tests/test_nlu.py`
- [x] 4.2 Fix pattern 2 + regression tests
- [x] 4.3 Fix pattern 3 + regression tests
- [x] 4.4 After each fix run the full `python -m pytest -q`; never weaken an existing test to make it pass

## 5. Evaluation (after) and evidence
- [x] 5.1 Rerun `eval_nlu.py`; `evidence/nlu_evaluation.md` has before/after tables, holdout accuracy and 3–5 sentences of interpretation
- [x] 5.2 Rerun `scripts/run_evidence.py`; commit the refreshed `evidence/` (T01–T10 must still pass)

## 6. LLM slice C: parser + comparison (mandatory)
- [x] 6.1 Pull `main` so you have `src/llm_types.py`; create your free key at build.nvidia.com (only in your own `.env`)
- [x] 6.2 `src/llm_nlu.py`: prompt with few-shot examples, JSON parse, validation, fallback (design.md)
- [x] 6.3 `tests/test_llm_nlu.py` with `FakeLLM`: valid output, invalid JSON, hallucinated stop, invalid time, timeout, follow-up with context
- [x] 6.4 After Keshav's LLM client is merged: `eval_nlu.py --mode rules|llm|both` using `NvidiaLLMClient`
- [ ] 6.5 Run `--mode both` with the team's agreed `NVIDIA_MODEL`; commit `evidence/nlu_comparison.md` with 3–5 sentences of interpretation (where the LLM helps, where it hurts, whether it's worth the latency)

## 7. Merge
- [x] 7.1 `python -m pytest -q` passes (no test may need the network)
- [ ] 7.2 Open a PR `ramesh/nlu-evaluation → main`; Likhith reviews and merges

## 8. Shared contribution tasks (same for every member)
- [x] 8.1 Cross-module review of `src/dialogue_manager.py` → `docs/reviews/ramesh_review.md`
- [x] 8.2 `docs/contrib/ramesh.md`: report paragraph, challenge resolved in your own words, commit IDs, your individual AI-use declaration
- [ ] 8.3 Rehearse your video segment (≈3 min: negative inputs live, eval before/after, rules vs LLM comparison, `run_evidence.py`)
- [ ] 8.4 Answer viva Q21–24 out loud without notes; add 3 more questions about your new code (incl. the prompt and fallback) to `docs/contrib/ramesh.md`
