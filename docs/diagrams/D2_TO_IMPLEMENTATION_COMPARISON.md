# D2 design to implementation comparison

This comparison uses the current source tree as evidence. “Implemented as designed” means the documented behavior is represented in the implementation; “Implemented with adaptation” means the core intent exists but runtime details differ; “Additional implementation detail” means the behavior is present but was not a central D2 design contract; “Not implemented” means no corresponding runtime path was found.

| D2 area | Status | Implementation evidence and differences |
|---|---|---|
| System boundary and deterministic verification | Implemented as designed | `src/veribot/orchestrator.py` routes requests to allowlisted tools; `src/veribot/services/verification.py` derives verification from evidence. The model does not decide the gate. |
| Component responsibilities and interfaces | Implemented with adaptation | Responsibilities are separated across `nlp/intent.py`, `nlp/entities.py`, `nlp/validation.py`, `dialogue/resolution.py`, `tools/executor.py`, and services. Intent and entity validation are separate, while `SingleInference` shares one adapter proposal for the same message/context. |
| Dialogue context and confirmation | Implemented with adaptation | `ConversationContext` and pending actions are managed in Streamlit session state and `dialogue/manager.py`; confirmation is session-bound and expires after 600 seconds. The `conversation_session` schema table is not used by this runtime flow, and chat transcript persistence is not implemented. |
| Qwen interpretation | Implemented with adaptation | `src/veribot/llm/qwen.py` uses Transformers and CUDA with the configured Hugging Face model. This is not an Ollama runtime. Qwen output is parsed and validated before routing; no model-generated user reply is used. |
| Rule-based stand-in and unavailable mode | Additional implementation detail | `src/veribot/llm/rules.py` is selected explicitly as a simulated interpreter; it is not an automatic Qwen fallback. Interpreter `off` returns unavailable for natural-language requests. |
| Retrieval | Implemented as designed | `src/veribot/retrieval/coordinator.py` uses FTS5/BM25, optional Sentence Transformers dense retrieval, and RRF with `k=60`. Search is a distinct read path, not part of verification. Dense failures permit lexical-only results. |
| SQLite entities and relationships | Implemented with adaptation | `src/veribot/repositories/schema.sql` includes project, revision, requirement, test case, requirement-test link, test run, defect, defect-requirement link, verification event, execution log, search documents, and FTS/embedding structures. There is no separate test-definition or measurement engine evident in the runtime. |
| Revision-specific verification gate | Implemented as designed | `VerificationService` uses mandatory tests for the exact revision, latest valid results, blocking statuses, and open/in-progress Major or Critical linked defects. It derives status rather than reading an editable status flag. |
| Transaction safety and idempotency | Implemented as designed | Confirmed writes go through `ToolExecutor` and a `BEGIN IMMEDIATE` unit of work. Verification re-evaluates evidence in that unit of work and records a success event only if the gate passes; idempotency keys are checked and recorded. |
| Seed and import | Additional implementation detail | Runtime seeds `data/seed/placeholder_boards.json` only for an empty catalog. CSV import is a separate importer path. The current placeholder data does not include OpenMotor. |
| D2 local Ollama experiments | Not implemented | No Ollama adapter or runtime invocation was found in `src/veribot/llm/`. Current Qwen execution is through Hugging Face Transformers. |

## Execution path caveats

An illustrative natural-language verification request does not guarantee a particular intent: the selected interpreter proposes the intent, and the rules stand-in has its own limited matching behavior. If the proposal is a status read, the system reports derived status without confirmation. If it is a verification request and the target resolves, the application performs a read-only preflight and asks for confirmation only when the gate passes. It revalidates and reruns the gate inside the write transaction after confirmation. Missing or ambiguous catalog entities prompt clarification. The shipped placeholder seed has no OpenMotor entry.

## Deployment caveats

The source defaults to a Qwen 2.5 3B Hugging Face model and a sentence-transformer embedding model. Qwen requires an available CUDA device; dense embeddings are optional and default to CPU. Source inspection cannot confirm institutional package compatibility, A40 resource limits, model access/cache policy, network access, or the $10 allocation. These need environment-level confirmation before deployment planning is considered complete.
