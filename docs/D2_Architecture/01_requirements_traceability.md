# Requirements Traceability

## Scope

This trace uses requirements and environment facts supplied in the assignment prompts. FR/NFR IDs are documentation IDs. Tests are proposed, not implemented or passed. Review and environment evidence IDs identify planned evidence, not evidence already collected. No additional product requirement is implied by a proposed test.

## Functional requirements

| ID | Requirement | Acceptance criterion | Component | Proposed verification evidence |
|---|---|---|---|---|
| FR-01 | Represent projects and hardware revisions. | Each revision is stored under exactly one project and retrieved by stable ID. | Domain, revision service, repository | `T-DATA-01`; `R-DATA-01` |
| FR-02 | Represent requirements, test cases, runs, and defects. | Entities persist with required references and controlled values. | Domain, services, repositories | `T-DATA-01`, `T-DATA-02`; `R-DATA-01` |
| FR-03 | Link requirements to tests and defects to affected requirements. | Link pairs are unique, project-consistent, and preserve `requirement_test.is_mandatory`. | Link services/repository | `T-DATA-02`, `T-DATA-03` |
| FR-04 | Associate runs with test cases and revisions. | A run identifies one same-project test/revision pair, PASS/FAIL/BLOCKED result, explicit validity, and timestamp. | Test-run service/repository | `T-DATA-03`, `T-GATE-02` |
| FR-05 | Accept conversational requests for information and actions. | Supported requests route to typed read/write operations; unsupported requests do not execute. | UI, orchestrator, model adapter, executor | `T-CONV-01`, `T-CONV-02`, `T-ORCH-01` |
| FR-06 | Clarify ambiguous requests. | Ambiguous/incomplete requests cause no write; clarified actions are revalidated before confirmation/execution. | Dialogue manager, context resolver | `T-CONV-03`, `T-CONV-04` |
| FR-07 | Enforce the verification gate. | Current verification passes only with configured mandatory tests, newest valid PASS per applicable test/revision, and no applicable blocking defect. | Verification service, unit-of-work, repositories | `T-GATE-01`–`T-GATE-08` |
| FR-08 | Prevent the LLM from reading/writing SQLite or approving verification. | Only allowlisted validated commands reach services; model output cannot mutate data or set verification. | Adapter, validator, orchestrator, executor | `T-BOUNDARY-01`; `R-ARCH-01` |
| FR-09 | Report outcomes truthfully. | Responses distinguish success, failure, simulation, clarification, unavailable model, and pending confirmation; success follows commit only. | Result types, response renderer | `T-RESULT-01`, `T-RESULT-02` |
| FR-10 | Validate state-changing operations and handle errors. | Invalid references/values cause no write; failed multi-row operations roll back and return failure. | Services, repositories | `T-DATA-04`, `T-TXN-01` |

## Non-functional requirements and constraints

| ID | Requirement / constraint | Acceptance criterion | Component | Proposed evidence |
|---|---|---|---|---|
| NFR-01 | Python, Streamlit, SQLite. | Streamlit is the UI; SQLite is the source of truth; boundaries appear in architecture review. | UI, persistence | `R-ARCH-01`; `T-DATA-01` |
| NFR-02 | Mandatory Qwen2.5-3B-Instruct via Transformers. | Institutional adapter loads this model through Transformers, without substitution. | Model adapter | `E-MODEL-01`; mocked `T-LLM-01` |
| NFR-03 | SQLite FTS5/BM25 plus Sentence Transformers dense retrieval. | Retrieval merges lexical/dense ranked lists with RRF and returns source IDs. | Retrieval, search repository | `T-RETR-01`–`T-RETR-04`; `E-RETR-01` |
| NFR-04 | Custom orchestration; no LangChain/LangGraph. | Dependency/architecture review finds neither framework in use. | Orchestrator | `R-ARCH-01`; `R-DEP-01` |
| NFR-05 | SQLite source of truth and transaction-safe writes. | Verification uses `BEGIN IMMEDIATE`; evidence read and successful event are one transaction; failures roll back. | Unit-of-work/repository | `T-TXN-01`, `T-TXN-02`; `R-DATA-01` |
| NFR-06 | Institutional Linux/Python 3.12/A40/CUDA/PyTorch 2.8.0+cu128; preserve stack. | Controlled setup leaves supplied stack unchanged and records target smoke results. | Environment/setup | `R-DEP-01`; `E-ENV-01`, `E-MODEL-01` |
| NFR-07 | GPU budget $10; storage persistence unconfirmed. | Routine embeddings/retrieval use CPU; model smoke is limited; persistence is not assumed. | Retrieval, adapter, deployment | `T-RETR-04`; `E-ENV-01` |
| NFR-08 | GitHub and preserve history; no init commit/push. | Existing history remains; changes stay uncommitted unless separately requested. | Repository workflow | `R-REPO-01` |
| NFR-09 | Local Windows 11; inspect Python. | Observed local 3.13.7 is distinct from target Python 3.12. | Environment documentation | `E-ENV-01` |
| NFR-10 | Model cannot access DB; deterministic logic decides. | Review confirms SQL only in repository implementations and no DB handle in model adapter. | Architecture boundaries | `T-BOUNDARY-01`; `R-ARCH-01` |
| NFR-11 | Professional D2 documentation with Mermaid. | D2 includes architecture/ER diagrams, traceability, decisions, and handoff. | Documentation | `R-DOC-01` |

## Proposed test and evidence catalogue

- `T-DATA-01`: entity persistence, IDs, required FKs, retrieval.
- `T-DATA-02`: link uniqueness and rejection of cross-project relationships.
- `T-DATA-03`: run result/validity constraints and run-to-revision association.
- `T-DATA-04`: invalid commands/constraint errors leave no partial writes.
- `T-GATE-01`: zero configured mandatory tests returns configuration error.
- `T-GATE-02`: no valid run or only invalidated runs blocks as incomplete.
- `T-GATE-03`: newest valid PASS satisfies; newer valid FAIL/BLOCKED overrides earlier PASS.
- `T-GATE-04`: invalidated newer runs are ignored when choosing newest valid run.
- `T-GATE-05`: only same-project mandatory links and selected-revision runs enter the gate.
- `T-GATE-06`: linked applicable CRITICAL/MAJOR OPEN/IN_PROGRESS blocks; MINOR/RESOLVED/CLOSED does not.
- `T-GATE-07`: next evaluation uses current evidence after a blocking defect opens or a run is invalidated; if invalidating the only valid PASS leaves no valid run, it blocks, while an earlier valid PASS remains authoritative if it is now the newest valid run. Event history remains.
- `T-GATE-08`: successful evaluation writes an audit event; blocked/configuration error is not success.
- `T-TXN-01`: `BEGIN IMMEDIATE` evaluation/event are atomic; event failure rolls back.
- `T-TXN-02`: concurrent evidence writer cannot change evidence inside the verification unit-of-work; check busy handling.
- `T-CONV-01`: classifier and extractor return separately validated outputs.
- `T-CONV-02`: Qwen outage blocks natural-language interpretation clearly; structured UI remains usable.
- `T-CONV-03`: ambiguity/incompleteness asks clarification without write.
- `T-CONV-04`: clarification is validated; pending action expires after 10 minutes or session reset; restart discards it.
- `T-ORCH-01`: only allowlisted typed commands reach services.
- `T-BOUNDARY-01`: model output cannot access SQL or set verification.
- `T-RESULT-01`: response matches committed result, including failure and pending confirmation.
- `T-RESULT-02`: idempotency replay does not repeat consequential changes.
- `T-RETR-01`: lexical/dense lists combine by documented RRF formula and tie-break.
- `T-RETR-02`: hits include source IDs and retrieval provenance/scores.
- `T-RETR-03`: index updates/rebuilds follow source changes and exclude stale/deleted records.
- `T-RETR-04`: embeddings run on CPU; compare quality/cost against BM25 baseline.
- `T-LLM-01`: output schema validation; malformed/timeout output cannot dispatch writes.
- `R-ARCH-01`: review dependency direction, database/LLM boundary, verification independence.
- `R-DATA-01`: review schema, project-consistency constraints, transaction boundary.
- `R-DEP-01`: review controlled dependency plan for Python 3.12/3.13 and protected package preservation; plan review only until tested.
- `R-REPO-01`: inspect history/status; no commit/push in this phase.
- `R-DOC-01`: consistency review across all eight D2 documents.
- `E-ENV-01`: record observed local and supplied/observed target environment separately.
- `E-MODEL-01`: one controlled institutional model smoke with version/device/resource details.
- `E-RETR-01`: fixed-query corpus evaluation comparing RRF hybrid and BM25-only relevance/CPU cost.

## Remaining assumptions and decisions

The assignment gives no numeric retrieval corpus size or quality threshold, actor/authorization model, audit retention period, or tie-break for equal run timestamps. The 10-minute confirmation lifetime is a proposed policy value for review. The embedding model and demo corpus estimate are provisional planning assumptions, not supplied requirements.
