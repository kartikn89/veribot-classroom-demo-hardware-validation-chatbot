# System Architecture

## Design overview

The UI offers conversational entry and validated structured controls. Qwen2.5-3B-Instruct via Hugging Face Transformers in the institutional runtime interprets natural language and proposes intent/entities. It cannot access SQLite, invoke services, or decide business rules. A custom orchestrator controls interpretation, validation, context resolution, explicit confirmation, tool execution, and response generation. Deterministic services enforce policy. Repository implementations alone own SQL; a unit-of-work owns transactions. Verification policy is independent of Streamlit and model interfaces.

```mermaid
flowchart TD
    U[User] --> UI[Streamlit conversation and structured UI]
    UI --> ORCH[Custom orchestrator]
    ORCH <--> DLG[Session context and pending actions]
    ORCH --> INT[Intent classifier]
    ORCH --> ENT[Entity extractor]
    INT --> LLM[Qwen adapter / Transformers]
    ENT --> LLM
    LLM -->|untrusted proposal| VAL[Proposal validator]
    INT --> VAL
    ENT --> VAL
    VAL --> CTX[Context and entity resolver]
    CTX -->|clarify or validated action| ORCH
    ORCH --> CONF[Confirmation and idempotency gate]
    CONF --> EXEC[Allowlisted tool executor]
    EXEC --> SVC[Deterministic services]
    SVC --> VP[Verification policy]
    SVC --> UOW[Repository / unit-of-work]
    VP --> UOW
    UOW <--> DB[(SQLite source of truth)]
    ORCH --> RET[Retrieval coordinator]
    RET --> SEARCH[Search repository: FTS5/BM25]
    RET --> DENSE[Sentence Transformer CPU encoder]
    DENSE --> IDX[SQLite embedding index]
    SEARCH --> DB
    IDX --> DB
    RET --> RRF[Reciprocal Rank Fusion]
    RRF --> ORCH
    UOW --> AUD[Audit and execution events]
    EXEC --> UOW
    ORCH --> RESP[Outcome-aware response generator]
    RESP --> UI
```

## Request pipeline and outage behavior

1. Streamlit accepts natural-language messages or structured form inputs. Temporary dialogue context is held in Streamlit session state.
2. Separate classifier and extractor contracts produce intent and entity proposals. They may share an inference call, but outputs are separately typed and validated. Model output is untrusted.
3. Proposal validation checks schema, supported intent, required slots, and allowed values. Context resolution matches entity mentions against current repository data. Ambiguity or missing slots results in clarification without execution.
4. Consequential state changes are shown as a pending action summary. Execute only after explicit confirmation within 10 minutes in the same session. Reset, expiry, or process restart drops pending actions; the user must reissue the request. Clarifications are validated before a new summary is built.
5. Confirmed typed commands pass an idempotency gate and allowlisted executor into deterministic services. Model text never reaches SQL or bypasses service policy.
6. Retrieval uses FTS5/BM25 and CPU dense embeddings, combines ranks with RRF, and returns source IDs. Retrieval is read-only.
7. Responses distinguish success, rejection/block, failure, clarification, pending confirmation, simulation, and model unavailability. Success is reported only after commit.

If Qwen is unavailable, natural-language operations requiring its interpretation receive a clear unavailable message and do not execute. Validated structured UI inputs can still invoke supported deterministic operations, including verification, with the same confirmation, service validation, and transaction rules.

## Verification policy and lifecycle

Project-level requirements apply to every revision in their project. `requirement_test.is_mandatory` determines mandatory tests. Only same-project links and tests applicable to the selected revision count. For each mandatory test, the newest valid run for that exact revision is authoritative: PASS satisfies it; FAIL or BLOCKED prevents verification. INVALID runs are ignored. No valid run is incomplete and blocks. Zero configured mandatory tests returns a configuration error, never a pass.

Defect severity is CRITICAL, MAJOR, or MINOR; status is OPEN, IN_PROGRESS, RESOLVED, or CLOSED. OPEN/IN_PROGRESS CRITICAL and MAJOR defects linked through applicable requirements block only revisions to which those requirements apply. MINOR, RESOLVED, and CLOSED defects do not block.

Verification is calculated dynamically from current persisted evidence. `Revision.status` is not authoritative verification state. A `BEGIN IMMEDIATE` unit-of-work loads evidence and, on success, writes a verification event before commit. The transaction reserves the SQLite writer so another writer cannot change evidence before event recording. Later evaluations see new defects/run validity changes immediately. Historical events are audit records, not a guarantee of current status.

## Data flow and trust boundaries

- Streamlit renders, accepts structured input, and holds temporary context; it does not enforce policy.
- The LLM proposes intent/entities only; it has no database handle, SQL tools, or status authority.
- The orchestrator controls validation, resolution, confirmation, tool selection, and response lifecycle.
- Application services execute deterministic use cases through repository/unit-of-work interfaces.
- Verification policy evaluates domain evidence supplied through an interface, not raw SQL or a SQLite connection.
- Repository implementations alone own SQL and transaction details, including FTS5 and embedding persistence.
- Audit/execution events are persisted through repositories without secrets or unnecessary prompt content.

## Failure behavior

Unavailable/malformed model output cannot trigger a write. Ambiguous requests stop for clarification. Expired/reset pending actions cannot execute. Validation and policy failures return explicit reasons. `BEGIN IMMEDIATE` busy/locked failures return an explicit retryable failure; no success event is written. Event-write errors roll back. Responses claim success only after commit.
