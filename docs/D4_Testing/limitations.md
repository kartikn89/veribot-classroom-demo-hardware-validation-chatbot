# Known limitations (current state)

1. **Real data missing.** Raj's SBC requirements and Karthik's verification matrix were not available; the demo uses clearly labelled placeholder boards. No quantitative acceptance metric is encoded yet.
2. **Qwen never run by this build.** The adapter is written for the pinned Transformers stack but untested on the A40; response quality, JSON validity rate and latency of Qwen2.5-3B are unknown (E-MODEL-01).
3. **Hybrid retrieval measured only on the small placeholder corpus (`E-RETR-01`).** CPU `sentence-transformers/all-MiniLM-L6-v2` + FTS5/BM25 + RRF(`k=60`) was benchmarked across 18 queries (Recall@5 `0.944`, MRR `0.861` vs BM25-only `0.694` / `0.639` and Dense-only `0.944` / `0.833`), but only over 17 short placeholder records; re-run `evaluation/run_evaluation.py --dense` once the real SBC dataset is imported.
4. **Stand-in interpreter is regex-based** and was authored together with its evaluation prompts; its accuracy says nothing about Qwen or about unseen phrasing.
5. **Defect scope is project-wide** (design finding D-DEFECT-SCOPE): an open MAJOR defect blocks every revision.
6. **No authentication or roles.** Anyone using the app can confirm; the audit "actor" is a session ID.
7. **Single SQLite writer.** Concurrent writers see a retryable "busy" error; load behaviour beyond a classroom demo is untested.
8. **Institutional Linux A40 GPU environment untested locally.** Automated tests (125/125) and CPU hybrid retrieval are verified on Windows 11 (`Python 3.12.12`, SQLite `3.50.4`; `evidence/environment/rajendra_windows11_py312.json`) and Linux (`Python 3.13.18`), but the institutional Linux / PyTorch `2.8.0+cu128` GPU machine still needs `E-ENV-01` and `E-MODEL-01`.
9. **Pending actions and chat context are in memory** and lost on restart (by design).
10. **No retention policy**; history is append-only and grows.
11. **Streamlit shared runtime:** the model/encoder is cached per server process; two users share it.
12. **Embeddings recomputed lazily** at search time, so the first search after many edits is slower.
13. **Institutional GPU UI run pending.** All four Streamlit tabs (`Chat`, `Actions`, `Evidence`, `Search`) and hybrid/semantic search provenance were validated in Google Chrome on Windows 11 (`evidence/screenshots/ui_*.png`), while live Qwen-backed UI testing on the institutional GPU runtime remains pending.
