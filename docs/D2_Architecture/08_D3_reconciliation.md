# D3 reconciliation (added after implementation)

The eight D2 documents are unchanged. This file records where the code differs from them or settles items they left open.

| D2 statement | As built | Reason |
|---|---|---|
| Qwen is the only interpreter; outage => NL unavailable | Qwen adapter is the default. A **rule-based stand-in** can be selected (`VERIBOT_INTERPRETER=rules`), always labelled simulation, sharing the same validation/confirmation path. With Qwen down and no stand-in selected, NL is refused exactly as D2 says. | Laptops without GPU; reproducible evaluation |
| Index updated transactionally with source | FTS5 rows are written in the source transaction. **Embeddings are recomputed lazily** on the next search (changed text invalidates the row in the same transaction). | Avoids loading a model inside write transactions |
| "Simulation" response state | `simulate_verification` dry-run intent; stand-in output is tagged | D4 requires simulated vs real distinction |
| Tie-break for equal timestamps open | Insertion order (see `docs/D3_Implementation/design_decisions.md`) | Required before D3 |
| Actor identity open | Session ID | No actor model supplied |
| Defects block "revisions to which the requirements apply" | Implemented literally: a linked open MAJOR/CRITICAL defect blocks all revisions of the project | Flagged as a design finding (D-DEFECT-SCOPE) |
| `docs/D1_Requirements` to be populated | Placeholder data + CSV importer; real SBC data pending | Raj's requirements not yet pushed |
| ToolExecutionLog | Table `tool_execution_log`; committed outcomes written in the operation's transaction; rejected/failed outcomes written afterwards; retryable BUSY failures are not logged | Idempotency + audit |
