# VeriBot — Group 50 Assignment 1, Phase I Final Report

**Project:** Conversational verification coordinator for hardware validation
**Group:** 50
**Submission phase:** Phase I
**Evidence snapshot:** 11 December 2026

> This report describes the implementation and evidence in this repository at the snapshot date. The project uses a fictional placeholder board dataset. It does not claim institutional GPU validation or production readiness.

## 1. Executive summary

VeriBot is a Streamlit application for recording and reviewing hardware requirements, test cases, revision-specific test runs, and defects. Its central safety feature is a deterministic verification gate: a revision may be recorded as verified only when every mandatory test applicable to that exact revision has a latest valid passing run and no linked open or in-progress Major or Critical defect blocks it. The language model proposes an intent and entities; Python validation, application services, and repositories control all reads and writes. Writes require explicit confirmation and are revalidated inside a transaction.

The checked-in JUnit evidence reports **126 tests, 0 failures, 0 errors, and 0 skips**. Scenario transcripts cover five core workflows and negative cases. Retrieval was measured on CPU using 17 placeholder records and 18 queries; on the 10 queries labelled before retrieval runs, dense-only and hybrid both achieved Recall@5 1.000 and MRR 0.900. This small, partly post-hoc benchmark does not establish production retrieval quality or a reliable advantage for fusion. Conversation harness results use a deterministic rule-based stand-in, not Qwen. The institutional RunPod/A40 Qwen smoke test was not completed because the team reports that institutional lab slots were unavailable during the final submission period.

## Project and Demonstration Links

- **GitHub repository:** [VeriBot — Group 50](https://github.com/kartikn89/veribot-classroom-demo-hardware-validation-chatbot)
- **Video demonstration:** [Google Drive link](https://drive.google.com/drive/folders/1Jag3rE9IVNle1Wc_QlwGR7tQ7HchJ_Q4?usp=sharing)

## 2. Problem, users, and scope

Hardware teams may keep requirements, test results, and defects in separate spreadsheets, logs, and issue trackers. A reviewer then has to reconcile them before deciding whether a prototype revision can be signed off. A missing run, a newer failure, or an open serious defect can make an apparently passing revision unsafe to approve.

VeriBot targets test engineers who record results, design engineers who manage requirements and defects, and verification leads who review release readiness. Phase I demonstrates a small, single-project workflow using SQLite and synthetic data. It supports catalog queries, status explanations, recording runs and defects, explicit confirmation, dry-run simulation, search, and verification-event history.

Out of scope are physical measurements, instrument control, automatic test execution, external tracker writes, authentication and multi-user authorization, and ingestion of raw test-report documents. No actual SBC-specific requirements or approved hardware verification matrix were available in the checked-in evidence; the seeded Alpha/Beta boards are placeholders, not the target SBC.

## 3. Requirements and use cases

The functional scope is captured in D2 traceability documentation and the D4 live trace report. In brief, the system stores project/revision and verification records (FR-01–04), supports conversational reads and clarification (FR-05–06), enforces the gate (FR-07), prevents the model from reading/writing SQLite or approving verification (FR-08), reports action outcomes accurately (FR-09), and validates writes and failures (FR-10). The key quality requirements cover the Python/Streamlit/SQLite stack, Qwen integration, hybrid search, custom orchestration, transaction safety, environment constraints, auditability, and model/database separation (NFR-01–11).

| Requirement | Responsible component(s) | Acceptance evidence and current result |
|---|---|---|
| FR-01: projects and revisions | Domain, revision service, repositories | `T-DATA-01` passes; schema review remains listed as not automated. |
| FR-02: requirements, tests, runs, defects | Domain, services, repositories | `T-DATA-01/02` pass; schema review remains listed as not automated. |
| FR-03: requirement-test and defect-requirement links | Link services/repositories | `T-DATA-02/03` pass. |
| FR-04: runs tied to a test and exact revision | Run service/repository | `T-DATA-03`, `T-GATE-02` pass. |
| FR-05: conversational reads/actions | UI, orchestrator, adapter, executor | `T-CONV-01/02`, `T-ORCH-01` pass; model outage is covered. |
| FR-06: clarification and revalidation | Dialogue manager, context resolver | `T-CONV-03/04` pass. |
| FR-07: deterministic verification gate | Verification service, unit of work, repositories | `T-GATE-01..08` pass. |
| FR-08: model cannot access data or approve | Adapter, validator, orchestrator, executor | `T-BOUNDARY-01`, `R-ARCH-01` pass. |
| FR-09: truthful action outcomes | Result types, response renderer | `T-RESULT-01..03` pass. |
| FR-10: validated writes and rollback | Services, repositories | `T-DATA-04`, `T-TXN-01` pass. |
| NFR-01: Python/Streamlit/SQLite | UI, persistence | `R-ARCH-01`, `T-DATA-01` pass. |
| NFR-02: Qwen2.5-3B via Transformers | Model adapter | Adapter contract tests pass; institutional `E-MODEL-01` is not run. |
| NFR-03: FTS5/BM25 + dense + RRF | Retrieval coordinator/repository | `T-RETR-01..04` pass; `E-RETR-01` measured only on placeholder data. |
| NFR-04: custom orchestration | Orchestrator | `R-ARCH-01`, `R-DEP-01` pass. |
| NFR-05: transaction-safe writes | Unit of work/repositories | `T-TXN-01/02` pass; schema review remains not automated. |
| NFR-06: institutional stack preserved | Environment/setup | Dependency review passes; target inventory and model smoke remain partial/pending. |
| NFR-07: $10 GPU limit and unconfirmed persistence | Retrieval, adapter, deployment | CPU embedding behaviour tested; institutional budget/access remains unverified. |
| NFR-08: preserve GitHub history | Repository workflow | Manual repository-history review is listed as not automated. |
| NFR-09: local Windows/Python recorded | Environment documentation | Evidence records Windows/Python 3.12.12, while D2 also notes local 3.13.7; profiles need consistent reconciliation. |
| NFR-10: model/database separation | Architecture boundaries | `T-BOUNDARY-01`, `R-ARCH-01` pass. |
| NFR-11: professional D2 documentation/Mermaid | Documentation | `R-DOC-01` is a manual consistency review, not an automated pass. |

The names and acceptance references above follow `docs/D2_Architecture/01_requirements_traceability.md`; status details are from `docs/D4_Testing/traceability_results.md`. The environment-dependent and manual-review rows remain open even when related local unit tests pass.

| Scenario | Demonstrated behaviour | Evidence |
|---|---|---|
| Explain blocked revision | Lists exact test and defect blockers without writing | `evidence/transcripts/UC1_gate_status_explained.md` |
| Record a run | Resolves ambiguous test through clarification; saves only after confirmation | `evidence/transcripts/UC2_record_run_with_clarification.md` |
| Defect lifecycle | Confirms defect creation/update and shows resulting gate impact | `evidence/transcripts/UC3_defect_lifecycle.md` |
| Verify revision | Records a success event once for an eligible revision; refuses blocked revision | `evidence/transcripts/UC4_verify_success_and_blocked.md` |
| Simulate and search | Labels simulation; search returns record IDs and provenance | `evidence/transcripts/UC5_simulation_and_search.md` |
| Model outage | Natural-language interpretation reports unavailable; structured actions remain available | `evidence/transcripts/NEG3_model_unavailable_fallback.md` |

## 4. Architecture and implementation

The application separates the Streamlit interface, orchestrator, intent/entity validation, dialogue and context resolution, allowlisted tool executor, domain services, repositories, and SQLite. The Qwen adapter has no database handle. It returns a constrained proposal which is parsed and validated; deterministic response rendering and business rules decide what happens. The rules interpreter is an explicitly selected simulated stand-in, not an automatic Qwen fallback. If no interpreter is configured or inference fails, natural-language interpretation reports unavailable; structured UI actions remain usable.

The orchestrator routes controlled reads and confirmed writes. SQL access is contained in the repository layer. Verification is a pure deterministic decision over loaded evidence and is independent of Streamlit and model inference. Search is a separate read path. Dense retrieval is optional and runs on CPU; SQLite FTS5/BM25 remains available when dense encoding is unavailable.

![Implemented VeriBot architecture](diagrams/architecture.png)

The original D2 architecture image is retained as design context. The implementation-specific Mermaid sources are [system context](diagrams/final_system_context.mmd), [component architecture](diagrams/final_component_architecture.mmd), and [verification response sequence](diagrams/final_user_response_sequence.mmd). See [D2-to-implementation comparison](diagrams/D2_TO_IMPLEMENTATION_COMPARISON.md) for adaptations. In particular, conversation state is held in Streamlit session state rather than persisted through the proposed conversation-session table, and the current seed does not contain OpenMotor or the actual SBC dataset.

## 5. Data model

The schema models projects and hardware revisions; requirements and test cases; requirement-to-test links; revision-specific test runs; defects and defect-to-requirement links; verification events; and tool-execution audit records. Search documents, FTS5 rows, and optional embedding rows support retrieval. Link tables provide the many-to-many relationships. Primary/foreign keys, scoped uniqueness, checks, and project-consistency constraints are enforced in schema and service validation. Test runs identify both a test case and a specific revision.

![VeriBot entity relationship diagram](diagrams/er_diagram.png)

The gate is computed from current evidence, not an independently editable verification flag. For each mandatory test applicable to a revision, the latest valid run for that exact revision determines standing. Missing, failed, and blocked runs block; invalid runs are ignored. An open or in-progress Major or Critical defect linked to a requirement blocks verification. A project with no mandatory tests is a configuration error. Successful verification inserts an immutable event; it does not turn the derived status into a manually maintained flag. A project-level defect-to-requirement relationship can affect every revision in that project; the D3 decision log identifies this scope as a design decision for the team/faculty to confirm.

## 6. Conversational workflow and safe writes

Intent classification and entity extraction have separate validation responsibilities, while one adapter proposal is reused for a message. Dialogue context tracks the current project, revision, test, and intent in the user session. Missing, unknown, or ambiguous references trigger clarification instead of guessing. Write actions produce a pending summary and require explicit confirmation; pending actions expire after ten minutes and are revalidated before execution. A new request, restart, expiry, or invalid confirmation cannot silently execute the old action.

Outcomes distinguish success after commit, failure, simulation, pending confirmation, blocked verification, and model unavailable. The rule interpreter is visibly labelled as simulated. The model cannot bypass the allowlisted executor, confirmation requirement, or deterministic gate.

## 7. Retrieval and evaluation

Search combines SQLite FTS5/BM25 lexical retrieval with optional Sentence Transformers dense retrieval. The coordinator ranks each result list and uses reciprocal rank fusion (RRF) with `k=60`; a record contributes `1/(k + rank)` for each list in which it appears, and deterministic ID ordering resolves ties. Dense vectors are stored in SQLite and generated on CPU. For this small seeded corpus, the measured latency/corpus cost does not by itself establish that Sentence Transformers is necessary; its benefit is an experimental question for real data and deployment constraints.

`E-RETR-01` used `all-MiniLM-L6-v2`, 17 placeholder records, and 18 queries. Only Q01–Q10 were labelled before any retriever was run; Q11–Q15 and Q16–Q18 were added after earlier results were observed.

| Strategy | Recall@5 | HitRate@5 | Precision@5 | MRR | Warm median |
|---|---:|---:|---:|---:|---:|
| BM25-only | 0.694 | 0.722 | 0.211 | 0.639 | 12.48 ms |
| Dense-only (CPU) | 0.944 | 0.944 | 0.311 | 0.833 | 46.74 ms |
| Hybrid BM25 + dense + RRF | 0.944 | 0.944 | 0.311 | 0.861 | 59.63 ms |

On the pre-registered Q01–Q10 subset, BM25 scored Recall@5/MRR 0.950/0.850; Dense and Hybrid both scored 1.000/0.900. The full-set Hybrid MRR difference from Dense is only 0.028 and is not meaningful evidence on this small dataset. These numbers are not production-scale results and must be repeated on real, approved SBC records with queries labelled in advance. The separate conversation harness reports 100% outcome-kind accuracy for 20 prompts and 5/5 multi-turn scripts, but it measures the same-author rule stand-in, not Qwen quality.

## 8. Verification and test evidence

The authoritative checked-in `evidence/test_results/junit.xml` records 126 tests, zero failures, zero errors, and zero skips. D4 breaks these down as follows:

| Test area | Count | Main coverage |
|---|---:|---|
| Data layer | 27 | Persistence, foreign keys, link constraints, history, rollback |
| Verification gate | 28 | Exact-revision evidence, latest valid run, blocker matrix, event rules |
| Retrieval | 16 | FTS5 safety, dense/lexical/hybrid modes, RRF, cache and degradation |
| Conversation/orchestration | 42 | Parsing, context, clarification, confirmation, outcome honesty, boundaries |
| Architecture | 9 | Dependency boundaries, SQL location, architecture constraints |
| Importer | 2 | CSV import and invalid matrix rows |
| UI smoke | 2 | Headless startup and confirmed verification path |
| **Total** | **126** | **0 failed, 0 errors, 0 skipped** |

The suite covers FR-01–FR-10 and multiple NFRs; `docs/D4_Testing/traceability_results.md` maps requirement IDs to tests and separately labels review-only or environment-dependent evidence. Passing tests validate the local code paths and synthetic data. They do not establish domain correctness for an unavailable hardware matrix or validate the institutional runtime. The JUnit artifact is the count source because some older narrative documents still contain 122 or 125.

## 9. Runtime and deployment

The implementation uses Streamlit, Python, SQLite, Transformers for Qwen, and optional Sentence Transformers for CPU embeddings. The design inventory distinguishes local Python 3.13.7 from a brief-supplied institutional Linux/RunPod Python 3.12 and NVIDIA A40 profile. These are not equivalent environments. The institutional stack versions and GPU details were supplied as constraints, not independently inspected. The team reports that lab slots were unavailable during final submission; consequently, Qwen on the institutional A40 was **not validated**, and no institutional GPU screenshot or smoke transcript is claimed. The $10 GPU allocation remains a deployment constraint; dense embeddings are configured for CPU.

The checked-in runtime evidence includes CPU-only Windows 11/Python 3.12.12 and a CPU-only build sandbox. It does not establish Python 3.13 dependency compatibility, A40 driver/package compatibility, institutional cache/network/persistence behaviour, or the cost/time of a model download. No packages were installed for preparation of this report.

## 10. Limitations and next work

1. Replace placeholder boards and records with approved SBC-specific requirements, test procedures, test results, and a versioned verification matrix; have the domain owner confirm quantitative thresholds and units.
2. Obtain institutional access and record the actual Python 3.12, CUDA/driver, package, storage, and network details; run the Qwen smoke test within the GPU budget and retain evidence.
3. Re-run retrieval against real data using a query set labelled before experiments; report metrics separately for pre-registered and exploratory queries.
4. Confirm the project-wide defect scope with the domain owner and decide whether defects need revision-specific scope.
5. Resolve stale test totals in older documentation and update environment/retrieval status consistently before final archival.
6. Confirm the institution’s AI-assistance disclosure requirements and complete member-specific demonstration timestamps and any missing attribution evidence.

## 11. Individual contributions

The descriptions below follow the current committed contribution record and distinguish design/planning from implementation. The latest contribution table lists Leo as “S Lourdu Leo”; the report uses the requested name **Leo Raj** and supplied ID **2025ab05281**. This identity/name mapping should be confirmed by the team before submission.

| Member / institute ID | Recorded contribution |
|---|---|
| KARTIK NATARAJAN LALITHA . — 2025AA05098 | Initial repository setup and D2 technical planning: requirements traceability; system, component, data, and conversational design; environment/dependency considerations; and D2-to-D3 handoff. The contribution record describes Patshala/A10 reconnaissance and an initial Qwen 3B feasibility trial. This is not a claim of A40 validation, comparative benchmarking, or authorship of final application code, schema, or tests. D2 documentation included collaborative discussions and AI-assisted inputs. Commits recorded: `35b77a6`, `930c1c9`, `cf1e617`, `7b8d3de`. |
| S LOURDU LEO — 2025ab05281 | D1 problem definition, project scope, personas/use cases, expected outcomes, and data-model/requirements-data/importer contribution as listed in the committed contribution record. That record lists files but no verified commit hashes or demonstration timestamps; no additional code ownership is inferred here. |
| RAJENDRA PRASAD J . — 2022AC05451 | Retrieval, evaluation, and testing contribution, including retrieval coordinator/strategies, RRF, evaluation data and harness, trace reporting, and D4 evidence. Recorded commits: `206d4b6`, `7d9a58c`, `60af2a5`, plus a PR #2 review-fix commit noted in the contribution record. |
| SUGAN GOWTHAM S R . — 2025AA05071 | Conversational workflow integration, verification integrity, and quality engineering, including orchestrator/dialogue/tool execution and verification/test paths as detailed in the committed contribution record. Recorded commit: `03b2c68`. |

Video timestamps are placeholders in the contribution record and are not supplied here. The individual contribution claims are attribution statements from that record; they are not independently verified by this report.

## 12. Conclusion

The repository demonstrates a modular prototype with deterministic, revision-specific verification; transaction-protected confirmed writes; explicit model boundaries; and a tested local conversational, data, and retrieval workflow. Its current evidence supports a Phase I software demonstration on placeholder data. It does not yet support a claim that an actual SBC meets quantitative acceptance criteria, that Qwen runs on the institutional A40, or that retrieval generalizes to operational data. Those claims require the hardware matrix, institutional execution evidence, and a pre-registered evaluation on real records.

## References and evidence

- Project README: [README.md](../README.md)
- Requirements: [D1 problem and use cases](D1_Requirements/D1_problem_and_use_cases.md), [requirements](D1_Requirements/Requirements.md)
- Design: [D2 architecture](D2_Architecture/02_system_architecture.md), [data model](D2_Architecture/04_data_model.md), [traceability](D2_Architecture/01_requirements_traceability.md)
- Implementation comparison and decisions: [D2-to-implementation comparison](diagrams/D2_TO_IMPLEMENTATION_COMPARISON.md), [D3 decisions](D3_Implementation/design_decisions.md)
- Test results: [D4 test plan and results](D4_Testing/test_plan_and_results.md), [traceability results](D4_Testing/traceability_results.md), [JUnit XML](../evidence/test_results/junit.xml)
- Retrieval results: [benchmark report](../evidence/evaluation/results.md), [benchmark JSON](../evidence/evaluation/results.json)
- Scenario evidence: [transcript index](../evidence/transcripts/README.md)
- Screenshots: [chat and gate](../evidence/screenshots/ui_chat_hybrid_and_gate.png), [search](../evidence/screenshots/ui_search_hybrid.png), [evidence](../evidence/screenshots/ui_evidence_tab.png), [actions](../evidence/screenshots/ui_actions_tab.png)
- External technical references: [SQLite FTS5](https://www.sqlite.org/fts5.html), [Reciprocal Rank Fusion (Cormack, Clarke, and Buettcher, 2009)](https://doi.org/10.1145/1571941.1572114), [Qwen2.5 model collection](https://huggingface.co/collections/Qwen/qwen25-66e81a666513e518adb90d9e), [Sentence Transformers documentation](https://www.sbert.net/), [Streamlit documentation](https://docs.streamlit.io/).
