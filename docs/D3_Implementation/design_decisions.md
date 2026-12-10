# Decisions taken during D3 (items the D2 documents left open)

| ID | Decision | Why | Who should confirm |
|---|---|---|---|
| D-TIE | Equal `executed_at`: the run inserted later (higher SQLite rowid) wins. Runs are append-only, so insertion order is stable. | D2 required a tie-break before D3. Deterministic, testable (`test_gate_03_equal_timestamps_...`). | Karthik |
| D-ACTOR | The audit "actor" is the chat session ID. No users or roles. | Assignment gives no actor model. | Group / faculty |
| D-RETAIN | No deletion paths exist; runs and verification events are append-only (triggers). Retention policy not implemented. | History must be preserved (D2). | Group |
| D-EMB | Embedding model `sentence-transformers/all-MiniLM-L6-v2`, CPU only (cache-first `local_files_only` load), matrix scan over SQLite rows, `k=60`, depth 20. | Measured in `E-RETR-01` on the placeholder corpus: dense retrieval answers paraphrase queries BM25 cannot (Recall@5 0.8 vs 0.0 on Q11-Q15), runs on CPU with no GPU memory, ~0.1-0.2 s to embed 17 records. On the 10 pre-registered queries Hybrid and Dense-only are identical (R@5 1.000, MRR 0.900), so the benefit of RRF over dense alone is **not shown**; hybrid is kept because it is the D2 design and keeps exact-ID matches robust. Re-measure on the real SBC data. | Rajendra (E-RETR-01) |
| D-INVALID | An invalidated run can never become valid again; correct a mistake by recording a new run. | Keeps history trustworthy. | Group |
| D-SIM | "Simulated execution" = `simulate_verification` (dry run). Responses produced by the rule-based stand-in carry a visible "interpreted by stand-in" tag. | Assignment D4 requires success / simulated / failed / pending to be distinguishable. | Group |
| D-STANDIN | A deterministic rule interpreter exists beside Qwen. Default interpreter remains Qwen. | Teammates cannot run the GPU stack locally; evaluators need a reproducible path. It goes through the identical validation/confirmation path. | Karthik (D2 says outage must block NL) |
| D-DEFECT-SCOPE | **Design finding, not changed:** per D2, requirements apply to every revision and defects link only to requirements, so one open MAJOR defect blocks **every** revision of the project (e.g. a Rev B defect also blocks Rev A). Implemented as written. | Possibly surprising to users. | Karthik / faculty: consider an optional `defect.revision_id` |
| D-EVENTS | Every successful verification adds an event; verifying twice records two events. | History not status (D2). | - |
