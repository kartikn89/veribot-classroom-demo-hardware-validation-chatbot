# Final VeriBot architecture notes

These notes describe the current repository implementation, rather than an intended future design. The Mermaid diagrams in this directory summarize the system context, component dependencies, and a conditional conversational flow.

## Runtime boundary

- `app.py` adds `src/` to the import path and delegates to `veribot.ui.app.main`.
- `src/veribot/bootstrap.py` builds the SQLite database access, optional retrieval encoder, retrieval coordinator, selected interpreter, and orchestrator.
- Streamlit owns presentation and session state. `ConversationContext` and the rendered chat are held in `st.session_state`; the schema's `conversation_session` table is not used by the current UI flow.
- The orchestrator controls interpretation, context resolution, allowed tool calls, confirmation, and response selection. SQL remains in `src/veribot/repositories/`.
- Qwen proposes intent and entities as JSON. It does not choose verification outcomes or write to the database. Proposal parsing and validation are deterministic. `responses.py` renders user-facing messages from application results.
- `rules` is a manually selected rule-based simulation stand-in, not an automatic Qwen fallback. `off` leaves natural-language interpretation unavailable; structured UI actions remain separate.

## Verification behavior

`VerificationService.evaluate_verification` derives a decision from stored evidence. It considers mandatory tests for the exact target revision, selects the newest valid run per mandatory test, and blocks on missing, failed, or blocked mandatory results. Open or in-progress Critical and Major defects linked to requirements in the project block verification. No mandatory tests is a configuration error. A mutable verification-status flag is not the source of truth.

The executor wraps confirmed writes in a `BEGIN IMMEDIATE` unit of work and checks the idempotency key. `verify_revision` loads and evaluates current evidence inside that same unit of work; it records an immutable verification event only when the gate passes. A preflight check is read-only and does not replace the transactional recheck. Search and the LLM are not part of the verification decision.

## Retrieval and model loading

`RetrievalCoordinator` combines SQLite FTS5/BM25 lexical rankings with optional dense rankings using reciprocal rank fusion (RRF, `k=60`). Dense retrieval is controlled by configuration (enabled by default) and the sentence-transformer encoder runs on CPU; dense failures degrade to lexical-only retrieval. Retrieval is used by the Search tab and search read intent, not as an implicit prerequisite for verification or ordinary catalog resolution.

The Qwen adapter uses Hugging Face Transformers and requires CUDA. It loads the configured model lazily with `device_map="auto"`, FP16, deterministic decoding, and a bounded generation time. The local configuration defaults to `Qwen/Qwen2.5-3B-Instruct`. Model availability, GPU memory sufficiency, institutional model access, and cache/download policy depend on the deployment environment and are not proven by source inspection.

## Data and seed implications

Repositories enforce foreign keys and project/revision scope constraints in SQLite. Requirement-to-test and defect-to-requirement associations are many-to-many. Test runs are associated with a revision and remain append-only. The schema also has immutable verification events and tool-execution idempotency records.

The runtime seeds `data/seed/placeholder_boards.json` only when there are no projects. That placeholder seed contains Alpha Board and Beta Board, not OpenMotor. The sequence uses a generic project/revision example because the actual Qwen intent proposal is not guaranteed; if a requested project or revision is absent or ambiguous, the resolver asks for clarification without executing a verification.

## Environment notes

`Config` defaults to a file-backed SQLite database at `data/veribot.sqlite3`, an optional local/downloadable embedding model, and the Qwen model noted above. The source does not establish that every dependency is installable or compatible in both Python 3.13.7 local and Python 3.12 institutional environments. It also does not establish institutional A40 availability, network/cache access, or the operational meaning of the stated $10 allocation. Confirm those deployment facts before treating model loading or dense retrieval as guaranteed.

## Important implementation boundaries

- `conversation_session` is present in the schema, but active dialogue state is in Streamlit session state rather than persisted there.
- CSV import is available through a separate importer path; the current runtime seed is the placeholder JSON catalog.
- No Ollama adapter is present in the current implementation.
- `test_case` and `test_run` store test catalog and execution records; source inspection does not show a separate test execution/measurement engine.
- Rules-based simulation is explicitly distinct from a successful Qwen-backed action. Responses and the UI should preserve that distinction.

## Architecture Documentation Freeze

These diagrams and notes document the implementation inspected as of the final review date, 2026-12-11. Future architecture changes should be reflected in the diagrams and notes alongside the corresponding implementation changes. This documentation freeze does not claim that the implementation itself is frozen or that the system is production-ready.
