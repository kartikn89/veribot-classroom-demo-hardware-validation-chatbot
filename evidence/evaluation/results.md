# Evaluation results (generated)

- Dataset: PLACEHOLDER boards (not the real SBC data)
- Interpreter: rule-based stand-in (NOT Qwen)

| Check | Result |
|---|---|
| Single-turn outcome-kind accuracy | 100% (20 prompts), median 2.09 ms |
| Multi-turn scripts passed | 100% (5 scripts) |
| BM25-only Recall@5 / Precision@5 / MRR | 0.95 / 0.783 / 0.85 |
| Hybrid (BM25 + dense + RRF) | NOT MEASURED (run with --dense where the embedding model can be downloaded) |

Failures:
[]