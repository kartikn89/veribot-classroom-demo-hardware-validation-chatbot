# Evaluation results (generated)

- Dataset: PLACEHOLDER boards (17 records; not the real SBC data)
- Interpreter: rule-based stand-in (NOT Qwen)
- Dense encoder (`E-RETR-01`): `sentence-transformers/all-MiniLM-L6-v2` on `cpu`

## Conversation & multi-turn harness (rule-based stand-in)

| Check | Result |
|---|---|
| Single-turn outcome-kind accuracy | 100% (20 prompts), median 24.01 ms |
| Multi-turn scripts passed | 100% (5 scripts) |

## Retrieval benchmark (`E-RETR-01`, 18 queries over 17 records, RRF k=60)

| Strategy | Recall@5 (by category) | HitRate@5 | Precision@5 | MRR | Warm median latency |
|---|---|---|---|---|---|
| BM25-only (FTS5) | **0.694** (ide 1.0, lex 0.95, sem 0.0) | 0.722 | 0.211 | **0.639** | 56.05 ms |
| Dense-only (CPU MiniLM) | **0.944** (ide 1.0, lex 1.0, sem 0.8) | 0.944 | 0.311 | **0.833** | 75.03 ms (index 163.65 ms) |
| Hybrid (BM25 + Dense + RRF) | **0.944** (ide 1.0, lex 1.0, sem 0.8) | 0.944 | 0.311 | **0.861** | 66.27 ms (index 154.72 ms) |

Failures:
[]
