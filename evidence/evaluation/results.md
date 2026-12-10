# Evaluation results (generated)

- Dataset: PLACEHOLDER boards (not the real SBC data)
- Interpreter: rule-based stand-in (NOT Qwen)
- Dense encoder (`E-RETR-01`): `sentence-transformers/all-MiniLM-L6-v2` on `cpu`

## Conversation & multi-turn harness (rule-based stand-in)

| Check | Result |
|---|---|
| Single-turn outcome-kind accuracy | 100% (20 prompts), median 18.93 ms |
| Multi-turn scripts passed | 100% (5 scripts) |

## Retrieval benchmark (`E-RETR-01`, 18 queries over 17 records, RRF k=60)

| Strategy | Recall@5 (by category) | HitRate@5 | Precision@5 | MRR | Warm median latency |
|---|---|---|---|---|---|
| BM25-only (FTS5) | **0.694** (ide 1.0, lex 0.95, sem 0.0) | 0.722 | 0.211 | **0.639** | 12.48 ms |
| Dense-only (CPU MiniLM) | **0.944** (ide 1.0, lex 1.0, sem 0.8) | 0.944 | 0.311 | **0.833** | 46.74 ms (index 184.19 ms) |
| Hybrid (BM25 + Dense + RRF) | **0.944** (ide 1.0, lex 1.0, sem 0.8) | 0.944 | 0.311 | **0.861** | 59.63 ms (index 93.7 ms) |

### Results by when the queries were labelled

| Strategy | Q01-Q10 pre-registered (R@5 / MRR) | Q01-Q15 (R@5 / MRR) | All 18 (R@5 / MRR) |
|---|---|---|---|
| BM25-only | 0.950 / 0.850 | 0.633 / 0.567 | 0.694 / 0.639 |
| Dense-only | 1.000 / 0.900 | 0.933 / 0.867 | 0.944 / 0.833 |
| Hybrid RRF | 1.000 / 0.900 | 0.933 / 0.867 | 0.944 / 0.861 |

**Read this before quoting the numbers above.** Q01-Q10 were labelled before any retriever was run. Q11-Q15 (semantic paraphrases) were added after seeing the 10-query results, and Q16-Q18 (exact record IDs) were added after Hybrid and Dense-only tied on Q01-Q15. Only the Q01-Q10 column is free of post-hoc query selection. On a 17-record placeholder corpus, a one-query rank change moves MRR by ~0.03, so Hybrid vs Dense-only differences of that size are not meaningful.

**Metric definitions.** Recall@5 = relevant records in the top 5 / all relevant records. Precision@5 = relevant records in the top 5 / 5 (fixed denominator). Earlier versions of this harness divided by the number of results returned, which favoured BM25 (it often returns only 1-2 rows); that value is still reported as `precision@returned` in results.json. Old and new Precision@5 values are therefore not comparable. MRR = mean of 1/rank of the first relevant record (0 if none in top 5).

Failures:
[]
