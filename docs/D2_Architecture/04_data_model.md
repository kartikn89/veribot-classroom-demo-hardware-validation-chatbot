# Data Model

## Entities and constraints

IDs are stable opaque primary keys and timestamps UTC. Exact SQL types/migrations are D3 work; constraints below are design requirements.

| Entity | Proposed attributes and meaning |
|---|---|
| Project | `project_id` PK, name, optional description, created_at. |
| Revision | `revision_id` PK, `project_id` FK, label, description, created_at. Any lifecycle field is not verification truth. |
| Requirement | `requirement_id` PK, `project_id` FK, project-scoped key, title, description. Requirements apply to every project revision. |
| TestCase | `test_case_id` PK, `project_id` FK, project-scoped key, title, description. No independent mandatory flag. |
| requirement_test | Composite PK (`requirement_id`, `test_case_id`), `is_mandatory` boolean. Same-project refs required. A test is mandatory through a mandatory link. |
| TestRun | `test_run_id` PK, test_case_id, revision_id, result PASS/FAIL/BLOCKED, validity VALID/INVALID, executed_at, optional summary/evidence. Test and revision same project. |
| Defect | `defect_id` PK, `project_id` FK, project-scoped key, title/description, severity CRITICAL/MAJOR/MINOR, status OPEN/IN_PROGRESS/RESOLVED/CLOSED, timestamps. |
| defect_requirement | Composite PK (`defect_id`, `requirement_id`); defect and requirement same project. |
| VerificationEvent | `event_id` PK, `revision_id` FK, timestamp, successful outcome, evidence/decision summary, optional actor. Immutable historical event, not current status. |
| ConversationSession | Supporting ID/timestamps if session metadata persistence is needed. Pending context remains in Streamlit session state and is not resumed after restart. |
| ToolExecutionLog | Idempotency/execution key, operation/target, outcome, safe error code, timestamp, optional session ref. No secrets. |

## Relationships

```mermaid
erDiagram
    PROJECT ||--o{ REVISION : has
    PROJECT ||--o{ REQUIREMENT : defines
    PROJECT ||--o{ TEST_CASE : owns
    PROJECT ||--o{ DEFECT : tracks
    REVISION ||--o{ TEST_RUN : tested_by
    TEST_CASE ||--o{ TEST_RUN : executed_as
    REQUIREMENT ||--o{ REQUIREMENT_TEST : maps
    TEST_CASE ||--o{ REQUIREMENT_TEST : covered_by
    DEFECT ||--o{ DEFECT_REQUIREMENT : affects
    REQUIREMENT ||--o{ DEFECT_REQUIREMENT : affected
    REVISION ||--o{ VERIFICATION_EVENT : records
```

## Integrity and gate rules

- Enable SQLite foreign keys on every connection. Use composite keys to enforce project consistency: requirement-test links reference same-project requirement/test; runs reference same-project test/revision; defect-requirement links reference same-project defect/requirement. Parent tables expose matching unique keys.
- Enforce scoped key uniqueness, link-pair uniqueness, and enum CHECK constraints plus service validation.
- For a `(test_case_id, revision_id)`, choose the greatest `executed_at` among VALID runs. PASS satisfies; a later valid FAIL/BLOCKED overrides earlier PASS; INVALID runs are ignored. A tie-break for identical timestamps must be fixed before D3.
- Project requirements apply to every revision. Mandatory applicability comes from `requirement_test.is_mandatory` and same-project membership. Zero mandatory tests is a configuration error, not a pass.
- Only linked applicable requirements determine defect blocking. CRITICAL/MAJOR OPEN/IN_PROGRESS block; MINOR/RESOLVED/CLOSED do not.
- Verification is dynamic; no mutable `Revision.status` is authoritative. Successful verification writes an immutable VerificationEvent. Evidence changes affect the next current evaluation immediately without erasing event history.
- Verification reads and event insertion use one `BEGIN IMMEDIATE` unit-of-work. Block/configuration errors write no success event. Preserve run, defect, and verification history; general retention policy remains open.

## Verification evaluation sequence

Within the unit-of-work: validate revision; load same-project mandatory links and tests; return configuration error if none; select newest VALID run for the exact revision per test; reject missing/non-PASS evidence; find blocking linked defects; if clear, insert success event and commit. The deterministic evaluator receives immutable evidence; repository code owns SQL and transaction handling.
