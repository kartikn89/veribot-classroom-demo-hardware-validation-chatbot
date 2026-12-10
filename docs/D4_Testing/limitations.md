# Known limitations (current state)

1. **Real data missing.** Raj's SBC requirements and Karthik's verification matrix were not available; the demo uses clearly labelled placeholder boards. No quantitative acceptance metric is encoded yet.
2. **Qwen never run by this build.** The adapter is written for the pinned Transformers stack but untested on the A40; response quality, JSON validity rate and latency of Qwen2.5-3B are unknown (E-MODEL-01).
3. **Dense and hybrid retrieval unmeasured.** The embedding model could not be downloaded in the build sandbox. Only BM25 was measured, on 17 short records. Benefit of dense retrieval is unproven (E-RETR-01).
4. **Stand-in interpreter is regex-based** and was authored together with its evaluation prompts; its accuracy says nothing about Qwen or about unseen phrasing.
5. **Defect scope is project-wide** (design finding D-DEFECT-SCOPE): an open MAJOR defect blocks every revision.
6. **No authentication or roles.** Anyone using the app can confirm; the audit "actor" is a session ID.
7. **Single SQLite writer.** Concurrent writers see a retryable "busy" error; load behaviour beyond a classroom demo is untested.
8. **Python 3.12 and Windows 11 untested**; tests ran on Linux, Python 3.13.18.
9. **Pending actions and chat context are in memory** and lost on restart (by design).
10. **No retention policy**; history is append-only and grows.
11. **Streamlit shared runtime:** the model/encoder is cached per server process; two users share it.
12. **Embeddings recomputed lazily** at search time, so the first search after many edits is slower.
13. **UI polish untested by a human**; only a headless Streamlit run was executed.
