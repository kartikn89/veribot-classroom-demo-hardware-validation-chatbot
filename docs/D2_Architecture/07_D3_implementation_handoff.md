# D3 Implementation Handoff

No application implementation is part of D2. Complete the ordering below; all named tests are proposed from the traceability catalogue and are not yet implemented.

| Order | Task | Depends on | Acceptance/evidence |
|---|---|---|---|
| 1 | Confirm tie-break for equal run timestamps; actor/retention policies; embedding candidate and evaluation metric. | Assignment decisions; model-card review | Decisions recorded; assumptions in `06_technology_decisions.md` resolved or accepted. |
| 2 | Define domain types and repository/unit-of-work protocols. | 1 | No SQLite objects in public service/policy contracts; `R-ARCH-01`. |
| 3 | Design schema, composite project FKs, CHECK/unique constraints, FTS/index tables, idempotency/audit tables. | 1, 2 | `T-DATA-01`–`04`; `R-DATA-01`; repeatable schema setup. |
| 4 | Implement repositories, unit-of-work, transaction/error handling. | 3 | SQL confined to repositories; `T-TXN-01`, `T-TXN-02`; rollback and busy handling. |
| 5 | Implement deterministic entity and test/defect services and verification evaluator. | 2–4 | Gate matrix `T-GATE-01`–`08`; exact revision/project scope; dynamic evaluation and success event. |
| 6 | Implement CPU embeddings, FTS/BM25, index lifecycle, and RRF coordinator. | 1, 3, 4 | `T-RETR-01`–`04`; `E-RETR-01` measures hybrid vs BM25 baseline. |
| 7 | Review dependency plan separately for Python 3.12 and 3.13; preserve institutional torch/CUDA. | Environment owner; selected embedding package versions | `R-DEP-01`; dry-run plan clean before any target install. |
| 8 | Implement Qwen Transformers adapter with separate intent/entity outputs and schema validation. | 2, 7; target runtime available | `T-LLM-01`; one controlled `E-MODEL-01`, no repeated GPU runs. |
| 9 | Implement proposal validator, context resolver, dialogue/session state, expiry and confirmation. | 2, 5, 8 | `T-CONV-01`–`04`; restart drops pending action; ambiguous actions never execute. |
| 10 | Implement idempotent allowlisted executor, typed results, audit events and response generator. | 4, 5, 9 | `T-ORCH-01`, `T-BOUNDARY-01`, `T-RESULT-01/02`; success only after commit. |
| 11 | Implement Streamlit conversation plus structured fallback forms. | 5, 9, 10 | `T-CONV-02`; structured path works during model outage and follows confirmation/gate. |
| 12 | Run requirement-linked suite, collect review/environment/evaluation evidence, and reconcile traceability. | 3–11 | Every FR/NFR maps to test or review/environment artifact; `R-DOC-01`; artifacts stored under evidence. |

## Verification test matrix

- `T-GATE-01`: zero mandatory configuration returns configuration error.
- `T-GATE-02`: missing valid run blocks.
- `T-GATE-03`: newest valid PASS passes; newer valid FAIL/BLOCKED blocks.
- `T-GATE-04`: invalid runs are ignored when selecting newest valid run.
- `T-GATE-05`: only same-project mandatory links and exact revision runs count.
- `T-GATE-06`: blocking severity/status/link combinations; nonblocking combinations.
- `T-GATE-07`: reevaluation reflects changed evidence immediately; invalidating the sole valid PASS blocks, while an earlier valid PASS may remain authoritative if it becomes the newest valid run; history stays.
- `T-GATE-08`: success writes event; blocked/configuration error does not.
- `T-TXN-01/02`: atomic event and writer lock behavior.

## Other proposed acceptance tests

- Data and validation: `T-DATA-01`–`04`.
- Model/trust: `T-LLM-01`, `T-BOUNDARY-01`, `T-ORCH-01`.
- Conversation: `T-CONV-01`–`04`, `T-RESULT-01/02`.
- Retrieval: `T-RETR-01`–`04` and benchmark artifact `E-RETR-01`.
- Environment: dependency review `R-DEP-01`, target model evidence `E-MODEL-01`, environment record `E-ENV-01`.

These acceptance references are plans, not test results. Do not claim Python compatibility or successful model/retrieval evaluation until evidence exists.
