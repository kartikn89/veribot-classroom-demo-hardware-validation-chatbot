# Known limitations (current state)

1. **Real data missing.** Raj's SBC requirements and Karthik's verification matrix were not available; the demo uses clearly labelled placeholder boards. No quantitative acceptance metric is encoded yet.
2. **Qwen never run by this build.** The adapter is written for the pinned Transformers stack but untested on the A40; response quality, JSON validity rate and latency of Qwen2.5-3B are unknown (E-MODEL-01).
3. **Retrieval quality measured only on a tiny placeholder corpus, partly with post-hoc queries (`E-RETR-01`).** 17 records, 18 queries; Q11-Q18 were written after earlier results were seen. On the 10 pre-registered queries Hybrid and Dense-only tie (Recall@5 1.000, MRR 0.900) and BM25-only reaches 0.950 / 0.850. The value of RRF over dense-only retrieval is therefore unproven. Re-run `evaluation/run_evaluation.py --dense` with queries labelled in advance from the real SBC requirements.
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
