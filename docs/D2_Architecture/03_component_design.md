# Component Design

The layout is a D3 proposal; no implementation modules are created in D2.

| Component | Proposed module | Responsibility |
|---|---|---|
| Streamlit UI | `src/veribot/ui/` | Conversation and structured forms; confirmation controls; render typed outcomes. |
| Orchestrator | `src/veribot/orchestrator.py` | Control request lifecycle; no SQL or business policy. |
| Intent classifier | `src/veribot/nlp/intent.py` | Return typed intent proposal from message/context. |
| Entity extractor | `src/veribot/nlp/entities.py` | Return typed entity mentions and ambiguity data; may share inference with classifier. |
| Model adapter | `src/veribot/llm/qwen.py` | Run Qwen2.5-3B-Instruct via Transformers; validate output shape; map outage/timeout. |
| Proposal validator | `src/veribot/nlp/validation.py` | Check schemas, supported intents, required slots, allowed values. |
| Context resolver | `src/veribot/dialogue/resolution.py` | Resolve entity mentions through repository interfaces; detect ambiguity/stale references. |
| Dialogue manager | `src/veribot/dialogue/` | Session context, unresolved slots, pending action, confirmation and expiry. |
| Domain types | `src/veribot/domain/` | Entities, commands, result states, verification decisions, repository protocols; no SQL/UI imports. |
| Application services | `src/veribot/services/` | Validate and execute deterministic use cases. |
| Verification policy | `src/veribot/services/verification.py` | Evaluate domain evidence; no SQLite connection or SQL. |
| Repositories/unit-of-work | `src/veribot/repositories/` | All SQLite SQL, constraints, FTS5, embedding index, idempotency, transactions. |
| Retrieval coordinator | `src/veribot/retrieval/` | Request lexical/dense candidates, apply RRF, return source IDs; encoder on CPU. |
| Tool executor | `src/veribot/tools/` | Allowlist typed commands, check confirmation/idempotency, invoke service. |
| Response generator | `src/veribot/responses.py` | Accurately render model-unavailable, clarification, pending, blocked, failure, committed success. |
| Configuration | `src/veribot/config.py` | Validate paths/runtime settings; protect credentials. |

## Proposed application contracts

Contracts separate responsibilities; data classes are D3 work. No public interface accepts a raw database connection.

```python
def classify_intent(message: str, context: ConversationContext) -> IntentProposal: ...
def extract_entities(message: str, context: ConversationContext) -> EntityProposal: ...
def validate_proposal(intent: IntentProposal, entities: EntityProposal) -> ValidatedProposal | Clarification: ...
def resolve_context(proposal: ValidatedProposal, repositories: ReadRepositories) -> ResolvedCommand | Clarification: ...
def execute_tool(command: ConfirmedCommand, idempotency_key: str, services: Services) -> OperationResult: ...
def evaluate_verification(evidence: VerificationEvidence) -> VerificationDecision: ...
def verify_revision(revision_id: RevisionId, unit_of_work: VerificationUnitOfWork) -> VerificationResult: ...
def generate_response(result: ConversationResult) -> UserResponse: ...
```

`verify_revision` asks the unit-of-work to begin `BEGIN IMMEDIATE`, load same-project requirements/tests/runs/defects, call the evaluator, insert a verification event only on success, and commit. The unit-of-work owns rollback and busy handling. The evaluator receives immutable evidence, not SQL/connection objects. Structured UI inputs use the same validation, resolution, confirmation, execution, service, and response stages without model interpretation.

## Pending action contract

A pending action contains validated command summary/payload, idempotency key, creation/expiry time, and session binding. Confirmation is valid for 10 minutes in the same Streamlit session. Reset/restart clears pending state; there is no command to resume. Confirmation re-resolves mutable references and revalidates. The repository records the idempotency outcome with the operation transaction so duplicate keys return the prior outcome without repeating the change.

## Error ownership and dependency direction

- UI displays typed outcomes; no policy or SQL.
- Model adapter returns typed unavailable/timeout/malformed results; no database access.
- Validator/resolver stop ambiguity and stale references before confirmation.
- Services enforce domain invariants; evaluator consumes deterministic evidence.
- Repository/unit-of-work own SQL, transactions, rollback, FK/uniqueness, FTS, and persistence failures.
- Executor rejects unallowlisted, unconfirmed, expired, or duplicate operations safely.
- Response generator reflects committed result state; it cannot infer success from model wording.
- UI/adapters depend inward on orchestrator/application/domain protocols. Domain/policy do not depend on Streamlit, Transformers, or SQLite internals.
