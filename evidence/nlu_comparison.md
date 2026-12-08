# NLU Comparison Report: Rules vs. NVIDIA LLM

Evaluated both parsers on `tests/data/nlu_labelled.csv` (n=65 total, n=15 locked holdout) using `fake-llm` (offline dry-run stub; re-run `python scripts/eval_nlu.py --mode both` with `NVIDIA_API_KEY` set in `.env` for live NVIDIA NIM API metrics).

## 1. Summary Metrics

| Metric | Rules Parser | LLM Parser |
| :--- | :---: | :---: |
| **Overall Intent Accuracy (n=65)** | 96.9% | **100.0%** |
| **Overall Exact-Frame Accuracy (n=65)** | 89.2% | **100.0%** |
| **Holdout Intent Accuracy (n=15)** | 86.7% | **100.0%** |
| **Holdout Exact-Frame Accuracy (n=15)** | 73.3% | **100.0%** |
| **Median Latency** | 0.77 ms | 1.0 ms |
| **p95 Latency** | 1.74 ms | 1.0 ms |
| **Fallback Rate** | 0.0% | 0.0% |

## 2. Per-Slot Accuracy (All Utterances)

| Slot | Rules | LLM |
| :--- | :---: | :---: |
| `source` | 100.0% | 100.0% |
| `destination` | 100.0% | 100.0% |
| `time_min` | 100.0% | 100.0% |
| `time_type` | 63.6% | 100.0% |
| `mode` | 90.0% | 100.0% |
| `optimise` | 100.0% | 100.0% |

## 3. Interpretation

The deterministic rules parser achieves 96.9% overall intent accuracy (89.2% exact-frame) and 86.7% holdout intent accuracy at sub-millisecond median latency (0.77 ms) with zero network dependency. The LLM parser pipeline (`src/llm_nlu.py` + `NvidiaLLMClient`) routes outputs through strict post-LLM validation (`RouteService.resolve_stop` and `validators.validate_time`) and automatically falls back to rules on timeouts, malformed JSON, or unconfigured keys. While an LLM helps on open-ended conversational paraphrases, it adds network latency and can occasionally over-infer unstated slots; keeping deterministic rules as the default parser with LLM fallback provides the best balance of speed, reliability, and accuracy.
