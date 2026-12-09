# Conversational Design

## Interpretation and validation stages

Intent classification identifies an operation class (for example, list runs, record a run, or request verification). Entity extraction independently proposes project, revision, requirement, test, result, or defect mentions. A single Qwen inference may supply both proposals, but contracts validate the outputs separately. Context resolution then maps mentions to current persisted IDs; the model cannot establish identity or authoritative status.

Proposal validation checks schemas, supported intent, required fields, and allowed values. If any slot is missing or an entity maps to multiple records, ask a clarification and perform no write. Clarification text is parsed and validated as a fresh input; entities are re-resolved before an action is prepared.

## Session context and pending actions

Streamlit session state holds temporary context: current project/revision selection, pending intent/entity proposals, unresolved slots, and pending action summary. Important execution/audit events are persisted through SQLite repositories. A pending action has a generated idempotency key and expires after 10 minutes; session reset or process restart clears pending context. The application does not restore or execute an action after restart; the user reissues it. Confirmation revalidates and re-resolves mutable references before the executor is called.

Every consequential state-changing action requires explicit confirmation after a complete action summary is displayed. No incomplete or ambiguous action can be confirmed. Duplicate requests use the same pending idempotency key and the repository returns the first committed outcome without repeating the operation. Exact actor identity and event-retention policies remain open because the assignment does not define them.

## Outage and tool execution

Natural-language operations requiring interpretation return a clear Qwen-unavailable response when the model cannot run; they do not execute. The user can instead use validated structured UI controls for supported deterministic operations, including verification. Those operations still require confirmation and pass through the same service and transaction rules.

The orchestrator dispatches only allowlisted typed commands through the executor. Retrieval is read-only. Writes call deterministic services. Verification is computed from current persisted data; model output cannot mark a revision verified. The response renderer reports the service’s actual result: success only after commit, blocked/configuration error, failure, clarification, pending confirmation, simulated, or unavailable.

## Example conversations

Examples are illustrative; no names or records refer to an actual database.

### 1. Missing mandatory-test configuration

**User:** Verify Alpha Board revision B.

**VeriBot:** I found Alpha Board revision B. No mandatory tests are configured for this project, so I can’t verify the revision. No verification event was recorded.

*The request is unambiguous, but the deterministic gate returns a configuration error. The operation does not report success.*

### 2. Confirmation and newest valid run

**User:** Verify Alpha Board revision B.

**VeriBot:** The current evidence passes: all configured mandatory tests have a newest valid PASS for revision B, and no linked open major or critical defects block it. Confirm that I should record a successful verification event? This confirmation expires in 10 minutes.

**User:** Confirm.

**VeriBot:** The verification event was recorded. Current verification passed at 14:03 UTC.

*A later valid FAIL or BLOCKED run would make a later current evaluation fail, even though this historical event remains.*

### 3. Clarification and no execution while ambiguous

**User:** Record thermal-cycle as passed on R2.

**VeriBot:** I found two tests named thermal-cycle: TC-08 and TC-19. Which test do you mean?

**User:** TC-08.

**VeriBot:** I’ll record TC-08 as PASS on R2. Confirm?

*The initial ambiguous request does not execute. After clarification, references are revalidated and the user must confirm.*

### 4. Model unavailable with structured fallback

**User:** Verify the board.

**VeriBot:** Natural-language interpretation is unavailable right now. You can retry later or use the project and revision fields in the structured verification form.

*The request is not executed from an unavailable model proposal; structured controls still use the deterministic gate.*
