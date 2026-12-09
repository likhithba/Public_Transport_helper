# NLU Comparison Report: Rules vs. NVIDIA LLM

Evaluated both parsers on `tests/data/nlu_labelled.csv` (n=65 total, n=15 locked holdout) using model `nvidia/nemotron-3.5-super-vl-120b-a12b`.

## 1. Summary Metrics

| Metric | Rules Parser | LLM Parser |
| :--- | :---: | :---: |
| **Overall Intent Accuracy (n=65)** | 96.9% | **86.2%** |
| **Overall Exact-Frame Accuracy (n=65)** | 89.2% | **78.5%** |
| **Holdout Intent Accuracy (n=15)** | 86.7% | **86.7%** |
| **Holdout Exact-Frame Accuracy (n=15)** | 73.3% | **80.0%** |
| **Median Latency** | 0.43 ms | 2404.59 ms |
| **p95 Latency** | 1.1 ms | 5898.42 ms |
| **Fallback Rate** | 0.0% | 0.0% |

## 2. Per-Slot Accuracy (All Utterances)

| Slot | Rules | LLM |
| :--- | :---: | :---: |
| `source` | 100.0% | 100.0% |
| `destination` | 100.0% | 100.0% |
| `time_min` | 100.0% | 100.0% |
| `time_type` | 63.6% | 58.3% |
| `mode` | 90.0% | 100.0% |
| `optimise` | 100.0% | 100.0% |

## 3. Interpretation

The deterministic rules parser achieves higher overall intent accuracy (96.9%) and exact-frame accuracy (89.2%) than the NVIDIA LLM parser (86.2% and 78.5%, respectively). On the 15-sample holdout set, both parsers achieve 86.7% intent accuracy, while the NVIDIA LLM achieves higher exact-frame accuracy (80.0% versus 73.3%). The rules parser is substantially faster, with a median latency of 0.43 ms compared with 2404.59 ms for NVIDIA. The NVIDIA parser had a 0.0% fallback rate in this evaluation. These results support using deterministic rules as the default parser while retaining the NVIDIA LLM as an alternative for further evaluation.
