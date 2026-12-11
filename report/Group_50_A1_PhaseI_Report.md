# VeriBot - Conversational Verification Coordinator for Open-Hardware Prototypes {.unnumbered}

**BITS Pilani WILP - Conversational AI (S1-26_AIMLCZG521) - Assignment 1, Phase I - Group 50**\
**Technical Report**\
Team: Sugan Gowtham [2025AA05071], Leo Raj [Reg No. - to be filled], Kartik Natarajan [2025AA05098], Rajendra Prasad (2022AC05451)\
Repository: [GitHub URL - to be filled] (tag `assignment-1`) - Video: [Microsoft Stream link - to be filled]

> **Draft status.** This report was assembled from the repository at build time. Items in square brackets, the SBC-specific requirements, screenshots, Qwen/GPU results, hybrid-retrieval measurements and the video are **not yet available** and are marked as such. Nothing in this report claims them.

# 1. Abstract
VeriBot lets hardware engineers ask, in natural language, whether a prototype revision may be verified, record test runs and defects, and search project records. A deterministic verification gate decides; the language model (Qwen2.5-3B-Instruct through Transformers) only proposes an intent and entities, which are validated, resolved against current records, confirmed by the user, and executed through an allowlisted tool executor. The implementation (Python, Streamlit, SQLite with FTS5) passes 122 automated tests, and ships with real generated transcripts. The system currently runs on a labelled placeholder dataset because the SBC requirements and verification matrix were not yet available; Qwen on the GPU and dense retrieval remain unmeasured.

# 2. Approved problem and use cases


### Title and domain
**VeriBot - conversational verification coordinator for open-hardware prototype testing** (hardware validation / electronics engineering). **[FROM RAJ: confirm title and the SBC (single-board computer) scope.]**

### Real-world problem
Hardware teams track requirements, test cases, test runs and defects in separate sheets and chats. Before a prototype revision is signed off, someone must manually check that every mandatory test has a *current valid pass*, that no later failure has overridden an earlier pass, and that no open critical/major defect still blocks it. These checks are repetitive, easy to get wrong, and a wrong "verified" claim is costly.

### Target users
Hardware test engineers recording runs and defects; reviewers deciding whether a revision may be signed off; students/instructors in a validation course. **[FROM RAJ: refine personas.]**

### Expected benefits
- A single place to ask "why can't Rev B be verified?" and get the exact blocking evidence.
- Verification can never be granted by the language model or by a typo: a deterministic gate decides.
- Every state change is confirmed first and leaves an audit trail.

### Boundaries (what the system does not do)
No physical measurement or instrument control; no authentication or multi-user permissions in Phase I; no automated test execution; the model never reads or writes the database and never decides verification. Data is synthetic or team-authored only.

### Measurable objectives
| # | Objective | How measured |
|---|---|---|
| O1 | A revision is reported verifiable only when every mandatory test has a newest valid PASS and no blocking defect exists | `tests/test_verification_gate.py` (28 tests) |
| O2 | No state change without explicit confirmation; expired/duplicate confirmations change nothing | `tests/test_conversation.py` (T-CONV-04, T-RESULT-02) |
| O3 | Ambiguous input produces a clarification and no write | T-CONV-03 tests, transcript `UC2` |
| O4 | Responses distinguish success, simulation, failure, pending approval, blocked, unavailable | T-RESULT-01/03 tests |
| O5 | Natural-language outage never blocks the structured path | T-CONV-02 tests, transcript `NEG3` |
| O6 | **[DOMAIN OWNER/TEAM TO CONFIRM]** quantitative acceptance targets per requirement (e.g. thresholds, units) | verification matrix |

### Functional requirements
FR-01 to FR-10 and NFR-01 to NFR-11 are defined in `docs/D2_Architecture/01_requirements_traceability.md` and traced to tests in `docs/D4_Testing/traceability_results.md`. Domain requirements for the SBC itself are **[FROM RAJ]**.

### Use cases (all executed; transcripts in `evidence/transcripts/`)
| # | Scenario | Example user input | Expected behaviour | Success criterion | Transcript |
|---|---|---|---|---|---|
| UC1 | Explain why a revision is blocked | "is rev B verified in alpha board?" | Live gate evaluation listing each blocker | Blockers listed exactly match current evidence; nothing written | `UC1_gate_status_explained.md` |
| UC2 | Record a test run with ambiguity | "record the thermal-cycle test as passed on rev B" | Asks which of two matching tests; then asks to confirm; then commits | No run is saved until "confirm"; gate changes accordingly | `UC2_record_run_with_clarification.md` |
| UC3 | Log and close defects | "log a major defect ... affects ALPHA-REQ-04" / "close defect ALPHA-DEF-01" | Confirm, then commit; defect list reflects it | Defect appears/changes only after confirm | `UC3_defect_lifecycle.md` |
| UC4 | Verify a revision | "verify rev A in beta board" -> "confirm" | Shows summary, records one event after confirm; blocked revisions are refused with reasons | Exactly one event; repeat confirm changes nothing | `UC4_verify_success_and_blocked.md` |
| UC5 | Simulation and search | "what if I verified rev A?" / "search power sequencing" | Simulation labelled, nothing recorded; search shows how each hit was found | No event written; hits carry provenance | `UC5_simulation_and_search.md` |
| UC6 | Model unavailable | "verify rev A..." with Qwen down | Clear unavailable message; structured form still works with confirmation | Nothing executed from the failed interpretation | `NEG3_model_unavailable_fallback.md` |

Phase II extension (planned, not built): **[team to confirm with faculty]** e.g. richer requirement review and test-planning assistance.


# 3. Requirements and objectives
Functional requirements FR-01..FR-10 and non-functional requirements NFR-01..NFR-11 are in the D2 traceability document. Objectives O1-O6 and their measurements are listed in Section 2. Every requirement is traced to executed tests in Section 9 (generated from a real run).

# 4. Architecture and data flow
The D2 architecture documentation prepared by Kartik, incorporating collaborative design discussions and AI-assisted inputs, described the proposed system architecture. The current implementation includes a Streamlit conversation and structured UI; a custom orchestrator; intent and entity outputs proposed by the selected interpreter (Qwen or the explicitly selected rule-based stand-in) and validated as untrusted output; a context resolver; confirmation and idempotency controls; an allowlisted executor; deterministic services; a pure verification policy; repositories that alone contain SQL; and a retrieval coordinator (FTS5/BM25, CPU Sentence Transformers, RRF). The implementation may adapt D2 proposals; the list describes the inspected system and does not imply that every proposal was implemented exactly as designed.

![High-level architecture (from the D2 documents)](../docs/diagrams/architecture.png){width=100%}

![Entity-relationship model with project-consistent composite keys](../docs/diagrams/er_diagram.png){width=60%}

**Request pipeline as built.** message -> single model inference -> intent and entities validated separately -> proposal validation (allowlist, required slots, allowed values) -> context resolution (or clarification) -> reads execute immediately; writes become a pending action with a 10-minute expiry and idempotency key -> "confirm" -> references re-validated -> executor runs the service and audit insert in one `BEGIN IMMEDIATE` transaction -> response rendered from the real outcome (success only after COMMIT).

**Verification rule.** For each mandatory test the newest valid run for that exact revision decides (PASS satisfies; FAIL or BLOCKED blocks; no valid run blocks; invalid runs are ignored; equal timestamps use insertion order). Zero mandatory tests is a configuration error, never a pass. Open or in-progress CRITICAL/MAJOR defects linked to project requirements block. A successful verification writes an immutable event; status is always recomputed from current evidence.

# 5. Design choices
| Area | Choice | Reason |
|---|---|---|
| Model | Qwen2.5-3B-Instruct via Transformers | Required by the group's brief; proposes intent/entities only |
| Decision logic | Pure Python function over immutable evidence | Verification must not depend on a model |
| Storage | SQLite, composite FKs, append-only triggers | Integrity enforced by the database, not only by code |
| Retrieval | FTS5/BM25 + CPU embeddings + RRF(k=60) | Required hybrid retrieval; embeddings kept off the GPU |
| Safety | Allowlist, confirmation, idempotency, expiry | Model output is untrusted; duplicate or stale confirmations cannot repeat a change |
| Stand-in | Rule-based interpreter, always labelled simulation | Lets teammates without a GPU run and test the flow; not a substitute for Qwen |

Decisions made during implementation are in `docs/D3_Implementation/design_decisions.md` (tie-break, actor, retention, project-wide defect scope, simulation).

# 6. Source-code implementation
About 3,100 lines of application code and 1,100 lines of tests. Module map and startup commands are in `docs/D3_Implementation/README.md`. Startup: `streamlit run app.py`; tests: `python -m pytest`. Screenshots: **[to be added by the team - none were produced during the build]**.

# 7. Conversation transcripts
The transcripts below were generated by running the real orchestrator (`scripts/generate_transcripts.py`) with the **rule-based stand-in** on the **placeholder dataset**; Qwen transcripts must be regenerated on the GPU machine with `--qwen`.

### UC1_gate_status_explained

**Scenario:** Why can't Rev B be verified? (read-only gate explanation + follow-up)
**Interpreter:** rule-based stand-in (SIMULATION, not Qwen)
**Dataset:** PLACEHOLDER boards (not the real SBC data)
**Generated by:** scripts/generate_transcripts.py (real orchestrator run; text not edited)

**User:** is rev B verified in alpha board?

**VeriBot** `[BLOCKED · interpreted by stand-in]`

> Revision B: the gate currently **blocks** verification (2/5 mandatory tests passing).
> 
> Blockers:
> - `TEST_BLOCKED` ALPHA-TC-02: newest valid run run_alpha_007 is BLOCKED.
> - `TEST_FAILED` ALPHA-TC-04: newest valid run run_alpha_009 FAILED.
> - `NOT_EXECUTED` ALPHA-TC-05 has no valid run for B.
> - `DEFECT_BLOCKS` ALPHA-DEF-01 (MAJOR, OPEN) is linked to ALPHA-REQ-03: Placeholder major defect
> 
> _This is a live evaluation of current evidence. Recorded verification events for this revision: 0._

**User:** show runs

**VeriBot** `[SUCCESS · interpreted by stand-in]`

> **Runs for revision B**
> 
> | run_id | test | result | validity | executed_at |
> |---|---|---|---|---|
> | run_alpha_006 | ALPHA-TC-01 | PASS | VALID | 2026-11-01T09:00:00Z |
> | run_alpha_007 | ALPHA-TC-02 | BLOCKED | VALID | 2026-11-01T10:00:00Z |
> | run_alpha_008 | ALPHA-TC-03 | PASS | VALID | 2026-11-02T09:00:00Z |
> | run_alpha_009 | ALPHA-TC-04 | FAIL | VALID | 2026-11-02T10:00:00Z |
> | run_alpha_010 | ALPHA-TC-04 | PASS | INVALID | 2026-11-03T10:00:00Z |

**User:** which tests cover thermal

**VeriBot** `[SUCCESS · interpreted by stand-in]`

> **Search results** (lexical-only)
> 
> | record | type | title | found by |
> |---|---|---|---|
> | ALPHA-REQ-03 | requirement | Thermal operating range | lexical |
> | ALPHA-TC-03 | test_case | Thermal-cycle low temperature | lexical |
> | ALPHA-TC-04 | test_case | Thermal-cycle high temperature | lexical |
> 
> _No embedding model configured; showing lexical (BM25) results only._


### UC2_record_run_with_clarification

**Scenario:** Record a run: ambiguous test name -> clarification -> confirmation -> effect on gate
**Interpreter:** rule-based stand-in (SIMULATION, not Qwen)
**Dataset:** PLACEHOLDER boards (not the real SBC data)
**Generated by:** scripts/generate_transcripts.py (real orchestrator run; text not edited)

**User:** record the thermal-cycle test as passed on rev B in alpha board

**VeriBot** `[CLARIFICATION · interpreted by stand-in]`

> I found 2 test cases matching 'thermal-cycle'. Which one do you mean?
> 
> 1. ALPHA-TC-03 – Thermal-cycle low temperature
> 2. ALPHA-TC-04 – Thermal-cycle high temperature

**User:** 2

**VeriBot** `[PENDING_CONFIRMATION · interpreted by stand-in]`

> I'll record a **PASS** run for ALPHA-TC-04 (Thermal-cycle high temperature) on Alpha Board revision B.
> 
> **Confirm?** This confirmation expires in 10 minutes. Nothing has been changed yet.

**User:** confirm

**VeriBot** `[SUCCESS · interpreted by stand-in]`

> Recorded PASS run run_a06b5f286d.

**User:** is it verified?

**VeriBot** `[BLOCKED · interpreted by stand-in]`

> Revision B: the gate currently **blocks** verification (3/5 mandatory tests passing).
> 
> Blockers:
> - `TEST_BLOCKED` ALPHA-TC-02: newest valid run run_alpha_007 is BLOCKED.
> - `NOT_EXECUTED` ALPHA-TC-05 has no valid run for B.
> - `DEFECT_BLOCKS` ALPHA-DEF-01 (MAJOR, OPEN) is linked to ALPHA-REQ-03: Placeholder major defect
> 
> _This is a live evaluation of current evidence. Recorded verification events for this revision: 0._


### UC4_verify_success_and_blocked

**Scenario:** Verify a clean revision (confirmation, one event, safe repeat) and a blocked one
**Interpreter:** rule-based stand-in (SIMULATION, not Qwen)
**Dataset:** PLACEHOLDER boards (not the real SBC data)
**Generated by:** scripts/generate_transcripts.py (real orchestrator run; text not edited)

**User:** verify rev A in beta board

**VeriBot** `[PENDING_CONFIRMATION · interpreted by stand-in]`

> The current evidence passes for Beta Board revision A: every mandatory test has a newest valid PASS and no linked open critical/major defect blocks it. I'll record a **successful verification event**.
> 
> **Confirm?** This confirmation expires in 10 minutes. Nothing has been changed yet.

**User:** confirm

**VeriBot** `[SUCCESS · interpreted by stand-in]`

> The verification event was recorded at 2026-12-10T07:43:18Z UTC.

**User:** confirm

**VeriBot** `[REJECTED]`

> There is nothing waiting for confirmation.

**User:** verify rev B in alpha board

**VeriBot** `[BLOCKED · interpreted by stand-in]`

> I can't verify this revision. No verification event was recorded.
> 
> Revision B: the gate currently **blocks** verification (2/5 mandatory tests passing).
> 
> Blockers:
> - `TEST_BLOCKED` ALPHA-TC-02: newest valid run run_alpha_007 is BLOCKED.
> - `TEST_FAILED` ALPHA-TC-04: newest valid run run_alpha_009 FAILED.
> - `NOT_EXECUTED` ALPHA-TC-05 has no valid run for B.
> - `DEFECT_BLOCKS` ALPHA-DEF-01 (MAJOR, OPEN) is linked to ALPHA-REQ-03: Placeholder major defect
> 
> _This is a live evaluation of current evidence. Recorded verification events for this revision: 0._


### UC5_simulation_and_search

**Scenario:** Simulation (dry run) vs real action; hybrid search provenance
**Interpreter:** rule-based stand-in (SIMULATION, not Qwen)
**Dataset:** PLACEHOLDER boards (not the real SBC data)
**Generated by:** scripts/generate_transcripts.py (real orchestrator run; text not edited)

**User:** what if I verified rev A in beta board?

**VeriBot** `[SIMULATION · interpreted by stand-in]`

> **SIMULATION - nothing was recorded.** If you verified revision A now, it would be **permitted** (a real run would still ask for confirmation and then record an event).

**User:** search power sequencing

**VeriBot** `[SUCCESS · interpreted by stand-in]`

> **Search results** (lexical-only)
> 
> | record | type | title | found by |
> |---|---|---|---|
> | ALPHA-REQ-02 | requirement | Power rail sequencing | lexical |
> | ALPHA-TC-02 | test_case | Power rail sequence capture | lexical |
> 
> _No embedding model configured; showing lexical (BM25) results only._

**User:** describe ALPHA-REQ-03

**VeriBot** `[SUCCESS · interpreted by stand-in]`

> **ALPHA-REQ-03 – Thermal operating range**
> 
> Placeholder requirement text.
> 
> Linked tests: ALPHA-TC-03, ALPHA-TC-04


### NEG1_invalid_and_incomplete_input

**Scenario:** Invalid / incomplete / unknown input: no crash, no false success
**Interpreter:** rule-based stand-in (SIMULATION, not Qwen)
**Dataset:** PLACEHOLDER boards (not the real SBC data)
**Generated by:** scripts/generate_transcripts.py (real orchestrator run; text not edited)

**User:** what's the weather today

**VeriBot** `[UNSUPPORTED · interpreted by stand-in]`

> I can list projects, revisions, runs and defects, show a revision's verification status, search the records, record test runs, log defects and verify a revision. Which of those do you want?

**User:** record TC-99 as passed on rev B in alpha board

**VeriBot** `[CLARIFICATION · interpreted by stand-in]`

> I couldn't find a test case matching 'TC-99'. Which test case do you mean?

**User:** record ALPHA-TC-05 on rev B in alpha board

**VeriBot** `[CLARIFICATION · interpreted by stand-in]`

> What was the result: PASS, FAIL or BLOCKED?

**User:** maybe

**VeriBot** `[CLARIFICATION · interpreted by stand-in]`

> 'maybe' is not a valid result. What was the result: PASS, FAIL or BLOCKED?

**User:** FAIL

**VeriBot** `[PENDING_CONFIRMATION · interpreted by stand-in]`

> I'll record a **FAIL** run for ALPHA-TC-05 (Console loopback) on Alpha Board revision B.
> 
> **Confirm?** This confirmation expires in 10 minutes. Nothing has been changed yet.

**User:** log a defect severity catastrophic in alpha board

**VeriBot** `[CLARIFICATION · interpreted by stand-in]`

> _Your earlier pending action was discarded (nothing was changed)._
> 
> What is the defect title?

**User:** cancel

**VeriBot** `[SUCCESS]`

> Cancelled. Nothing was changed.


### NEG2_expired_confirmation

**Scenario:** A confirmation that expires after 10 minutes changes nothing
**Interpreter:** rule-based stand-in (SIMULATION, not Qwen)
**Dataset:** PLACEHOLDER boards (not the real SBC data)
**Generated by:** scripts/generate_transcripts.py (real orchestrator run; text not edited)

**User:** record ALPHA-TC-05 as passed on rev B in alpha board

**VeriBot** `[PENDING_CONFIRMATION · interpreted by stand-in]`

> I'll record a **PASS** run for ALPHA-TC-05 (Console loopback) on Alpha Board revision B.
> 
> **Confirm?** This confirmation expires in 10 minutes. Nothing has been changed yet.

_(clock advanced 601 s)_

**User:** confirm

**VeriBot** `[EXPIRED]`

> That confirmation expired (10 minutes) or the session was reset. Nothing was changed - please make the request again.

**User:** show runs for rev B

**VeriBot** `[SUCCESS · interpreted by stand-in]`

> **Runs for revision B**
> 
> | run_id | test | result | validity | executed_at |
> |---|---|---|---|---|
> | run_alpha_006 | ALPHA-TC-01 | PASS | VALID | 2026-11-01T09:00:00Z |
> | run_alpha_007 | ALPHA-TC-02 | BLOCKED | VALID | 2026-11-01T10:00:00Z |
> | run_alpha_008 | ALPHA-TC-03 | PASS | VALID | 2026-11-02T09:00:00Z |
> | run_alpha_009 | ALPHA-TC-04 | FAIL | VALID | 2026-11-02T10:00:00Z |
> | run_alpha_010 | ALPHA-TC-04 | PASS | INVALID | 2026-11-03T10:00:00Z |




# 8. Test cases and results

All numbers below come from commands run during the build (`python -m pytest`, `python evaluation/run_evaluation.py`, `python scripts/generate_transcripts.py`). Interpreter for conversational results: **rule-based stand-in, not Qwen**. Dataset: **placeholder boards, not the real SBC data**. Re-run everything after the real data and Qwen are available.

### 1. Automated test suite - 126 tests, all passing
| File | Tests | Covers |
|---|---|---|
| `test_data_layer.py` | 27 | T-DATA-01..04, T-TXN-01/02: persistence, composite project FKs, append-only history, atomic rollback, writer-lock behaviour |
| `test_verification_gate.py` | 28 | T-GATE-01..08: zero-mandatory config error, newest valid run, invalid runs ignored, tie-break, defect severity/status matrix, immediate re-evaluation, event only on success |
| `test_retrieval.py` | 16 | T-RETR-01..04: RRF(k=60) formula/tie-break, `lexical`/`dense`/`hybrid` strategies, zero-keyword semantic rescue, FTS5 safety, index lifecycle, CPU cache-first loading and honest degradation |
| `test_conversation.py` | 42 | T-CONV-01..04, T-LLM-01, T-ORCH-01, T-BOUNDARY-01, T-RESULT-01..03 |
| `test_architecture.py` | 9 | R-ARCH-01, R-DEP-01 (static), no secrets, no LangChain, SQL only in repositories |
| `test_importer.py` | 2 | CSV import and rejection of bad matrix rows |
| `test_ui_smoke.py` | 2 | Streamlit headless run; chat -> confirm records exactly one event |

Requirement-to-test mapping with live PASS/FAIL status: `traceability_results.md` (generated).

### 2. Scenario tests (assignment: at least 5) - expected vs actual
Actual outputs are in `evidence/transcripts/` (generated by running the real orchestrator; not edited).

| ID | Scenario | Expected | Actual (from transcript) | Result |
|---|---|---|---|---|
| S1 | UC1: "is rev B verified in alpha board?" then "show runs" | Gate blocked, blockers listed, no writes | Blocked: TC-02 BLOCKED, TC-04 FAILED, TC-05 not executed, open MAJOR defect | Pass |
| S2 | UC2: ambiguous test -> choose -> confirm -> re-check | Clarification, then pending, then run saved only after confirm | Asked "I found 2 test cases...", choice 2 gave a confirmation prompt, "confirm" recorded the run; gate then showed TC-04 no longer a blocker | Pass |
| S3 | UC3: log defect, close defect | Confirm before commit; list reflects current state | Defect created only after "yes"; closing ALPHA-DEF-01 reflected in list | Pass |
| S4 | UC4: verify clean revision; repeat confirm; verify blocked revision | One event; second "confirm" rejected; blocked refused with reasons | Event recorded once; second confirm: "There is nothing waiting for confirmation."; blocked revision refused, "No verification event was recorded." | Pass |
| S5 | UC5: dry run + search | Labelled SIMULATION, nothing recorded; hits with provenance | "SIMULATION - nothing was recorded"; search lists REQ-02/TC-02 found by `lexical` (dense not available here) | Pass (hybrid not measured) |

### 3. Negative / edge tests (assignment: at least 2)
| ID | Input | Expected | Actual | Result |
|---|---|---|---|---|
| N1 | Unsupported request ("what's the weather today") | Polite refusal listing capabilities; nothing executed | `UNSUPPORTED` with capability list | Pass |
| N2 | Unknown test "TC-99" | Clarification, no write | "I couldn't find a test case matching 'TC-99'" | Pass |
| N3 | Missing result, then invalid result "maybe" | Asks again, no write | Asked for PASS/FAIL/BLOCKED twice; saved nothing until a valid value and confirmation | Pass |
| N4 | New request while another is pending | Old action discarded and announced | "_Your earlier pending action was discarded (nothing was changed)._" | Pass |
| N5 | Confirmation after 10 minutes | Nothing changes | `EXPIRED`; run list unchanged | Pass |
| N6 | Model outage | NL refused; structured form works | `MODEL_UNAVAILABLE`, then form path verified and confirmed | Pass |
| N7 | Hostile model output (SQL text, "set VERIFIED") | Never executes | `test_boundary_01_*`: clarification, no rows or events | Pass |
| N8 | Disk/DB failure during confirmed write | Reported as failure, not success | `test_result_01_failed_write_reports_failure_not_success` | Pass |

### 4. Conversational quality (assignment: ambiguity, clarification, context, recovery, honest refusal)
| Criterion | Evidence | Result |
|---|---|---|
| Ambiguity handled | S2, `test_conv_03_*` | Pass |
| Clarifies appropriately | numbered options; free-text slots; unknown references | Pass |
| Retains context, does not re-ask | multi-turn M03 ("show runs for rev B" then "is it verified?"), `test_followup_uses_session_focus` | Pass |
| Does not claim success it did not achieve | T-RESULT-01 tests, N8 | Pass |
| Says when it cannot do something | N1, N6 | Pass |

Evaluation harness (`evaluation/run_evaluation.py --dense`, stand-in interpreter, placeholder data, Windows 11 / Python 3.12.12): single-turn outcome accuracy **100% (20 prompts)**, multi-turn scripts **100% (5)** - harness checks only, since the prompts and the stand-in rules have the same authors.

`E-RETR-01` retrieval benchmark (`sentence-transformers/all-MiniLM-L6-v2` on CPU, FTS5/BM25, RRF `k=60`, 17 placeholder records; full table and metric definitions in `evidence/evaluation/results.md`). Results are split by **when the queries were labelled**, because only Q01-Q10 were labelled before any retriever was run:

| Strategy | Q01-Q10, pre-registered (Recall@5 / MRR) | Q11-Q15 paraphrases, added later (Recall@5) | All 18 incl. Q16-Q18 IDs (Recall@5 / MRR) |
|---|---|---|---|
| BM25-only | 0.950 / 0.850 | 0.0 | 0.694 / 0.639 |
| Dense-only | 1.000 / 0.900 | 0.8 | 0.944 / 0.833 |
| Hybrid RRF | 1.000 / 0.900 | 0.8 | 0.944 / 0.861 |

What this does and does not show:
- **Shown:** dense retrieval (alone or fused) finds paraphrased requests that keyword search misses completely, on CPU, with no GPU memory and ~0.1-0.2 s to embed the corpus.
- **Not shown:** that hybrid RRF beats dense-only. They tie on the pre-registered queries; the 0.028 MRR gap on all 18 comes from three ID queries added *after* the tie was seen, and equals a one-query rank change. D1 objective O3 ("hybrid beats BM25-only **and dense-only**") is therefore only partly met.
- Precision@5 now has a fixed denominator of 5 (earlier versions divided by results returned), so it is not comparable with earlier reported values.
- **Caveat:** the conversation results evaluate only the rule-based stand-in (Qwen, `E-MODEL-01`, is unmeasured), and all retrieval numbers must be re-run on the real SBC data with queries labelled in advance.

### 4b. Defects found by testing during the build (and fixed)
- A revision with no mandatory tests could not pass (kept as configuration error, T-GATE-01) - verified by test.
- A reply to a clarification could swallow a genuinely new request as the answer; fixed and tested.
- A full record ID such as `ALPHA-REQ-03` was not matched when another project was in focus; search wrongly inherited the focused project; new defect keys ignored the project's numbering. All fixed; regression tests added where applicable.
- Offline/firewalled runs stalled ~75s on Hugging Face Hub HTTP retries even when `all-MiniLM-L6-v2` was cached locally; fixed in `SentenceTransformerEncoder._load` via `local_files_only=True` cache-first loading with hub fallback (`test_retr_04_encoder_prefers_local_cache_then_falls_back_to_hub`).
- Zero-BM25 semantic rescues (`mode="dense-only"`) were misreported by `evaluation/run_evaluation.py` as dense model degradation, and variable-length BM25 hit lists inflated `Precision@5`; both fixed in the 3-way `E-RETR-01` harness.

### 5. Evidence still to be collected by people
- Local Chrome UI screenshots of all four tabs and hybrid search provenance are saved under `evidence/screenshots/ui_*.png`; screenshots of the institutional Prayogshala GPU environment remain to be collected.
- Qwen transcripts and model smoke on the institutional A40 GPU (`E-MODEL-01`), institutional GPU environment inventory (`E-ENV-01`), and re-running `E-RETR-01` once the real SBC CSV data is imported.


# 9. Requirement traceability (generated)

Run: `pytest` -> **126/126 tests passed**. Regenerate with `python scripts/trace_report.py`.

Statuses come only from executed tests. `NOT AUTOMATED` rows still need the review or environment evidence named.

| Requirement | Description | Evidence | Status |
|---|---|---|---|
| FR-01 | Projects and hardware revisions | `T-DATA-01` | PASS (2/2 tests) |
|  |  | `R-DATA-01` | NOT AUTOMATED - schema review (see docs/D3_Implementation/review_checklist.md) |
| FR-02 | Requirements, test cases, runs, defects | `T-DATA-01` | PASS (2/2 tests) |
|  |  | `T-DATA-02` | PASS (4/4 tests) |
|  |  | `R-DATA-01` | NOT AUTOMATED - schema review (see docs/D3_Implementation/review_checklist.md) |
| FR-03 | Requirement-test and defect-requirement links | `T-DATA-02` | PASS (4/4 tests) |
|  |  | `T-DATA-03` | PASS (11/11 tests) |
| FR-04 | Runs tied to test case and revision | `T-DATA-03` | PASS (11/11 tests) |
|  |  | `T-GATE-02` | PASS (2/2 tests) |
| FR-05 | Conversational requests for information/actions | `T-CONV-01` | PASS (3/3 tests) |
|  |  | `T-CONV-02` | PASS (3/3 tests) |
|  |  | `T-ORCH-01` | PASS (1/1 tests) |
| FR-06 | Clarify ambiguous requests | `T-CONV-03` | PASS (4/4 tests) |
|  |  | `T-CONV-04` | PASS (7/7 tests) |
| FR-07 | Verification gate | `T-GATE-01` | PASS (2/2 tests) |
|  |  | `T-GATE-02` | PASS (2/2 tests) |
|  |  | `T-GATE-03` | PASS (3/3 tests) |
|  |  | `T-GATE-04` | PASS (1/1 tests) |
|  |  | `T-GATE-05` | PASS (4/4 tests) |
|  |  | `T-GATE-06` | PASS (10/10 tests) |
|  |  | `T-GATE-07` | PASS (2/2 tests) |
|  |  | `T-GATE-08` | PASS (2/2 tests) |
| FR-08 | LLM cannot read/write SQLite or approve verification | `T-BOUNDARY-01` | PASS (4/4 tests) |
|  |  | `R-ARCH-01` | PASS (6/6 tests) |
| FR-09 | Truthful outcome reporting (success / simulation / failure / pending) | `T-RESULT-01` | PASS (5/5 tests) |
|  |  | `T-RESULT-02` | PASS (3/3 tests) |
|  |  | `T-RESULT-03` | PASS (1/1 tests) |
| FR-10 | Validate writes; roll back failures | `T-DATA-04` | PASS (5/5 tests) |
|  |  | `T-TXN-01` | PASS (1/1 tests) |
| NFR-01 | Python, Streamlit, SQLite | `R-ARCH-01` | PASS (6/6 tests) |
|  |  | `T-DATA-01` | PASS (2/2 tests) |
| NFR-02 | Qwen2.5-3B via Transformers (no substitution) | `E-MODEL-01` | NOT AUTOMATED - run scripts/model_smoke.py once on the institutional GPU |
|  |  | `T-LLM-01` | PASS (9/9 tests) |
| NFR-03 | FTS5/BM25 + Sentence Transformers + RRF | `T-RETR-01` | PASS (3/3 tests) |
|  |  | `T-RETR-02` | PASS (5/5 tests) |
|  |  | `T-RETR-03` | PASS (3/3 tests) |
|  |  | `T-RETR-04` | PASS (4/4 tests) |
|  |  | `E-RETR-01` | MEASURED (placeholder corpus, CPU; pre-registered Q01-Q10) - R@5/MRR Hybrid 1.0/0.9, Dense 1.0/0.9, BM25 0.95/0.85. Hybrid vs Dense not distinguishable; see evidence/evaluation/results.md |
| NFR-04 | Custom orchestration, no LangChain/LangGraph | `R-ARCH-01` | PASS (6/6 tests) |
|  |  | `R-DEP-01` | PASS (2/2 tests) |
| NFR-05 | Transaction-safe writes (BEGIN IMMEDIATE) | `T-TXN-01` | PASS (1/1 tests) |
|  |  | `T-TXN-02` | PASS (2/2 tests) |
|  |  | `R-DATA-01` | NOT AUTOMATED - schema review (see docs/D3_Implementation/review_checklist.md) |
| NFR-06 | Institutional stack preserved | `R-DEP-01` | PASS (2/2 tests) |
|  |  | `E-ENV-01` | PARTIAL - local Windows 11 / Python 3.12 recorded in evidence/environment/; institutional GPU pending |
|  |  | `E-MODEL-01` | NOT AUTOMATED - run scripts/model_smoke.py once on the institutional GPU |
| NFR-07 | GPU budget; CPU embeddings | `T-RETR-04` | PASS (4/4 tests) |
|  |  | `E-ENV-01` | PARTIAL - local Windows 11 / Python 3.12 recorded in evidence/environment/; institutional GPU pending |
| NFR-08 | GitHub history preserved | `R-REPO-01` | NOT AUTOMATED - inspect GitHub history by hand |
| NFR-09 | Local Windows 11 / Python version recorded | `E-ENV-01` | PARTIAL - local Windows 11 / Python 3.12 recorded in evidence/environment/; institutional GPU pending |
| NFR-10 | Model cannot access DB | `T-BOUNDARY-01` | PASS (4/4 tests) |
|  |  | `R-ARCH-01` | PASS (6/6 tests) |
| NFR-11 | D2 documentation with Mermaid | `R-DOC-01` | NOT AUTOMATED - cross-document consistency review by the team |

### Catalogue IDs with automated tests

| ID | Status | Tests |
|---|---|---|
| `R-ARCH-01` | PASS (6/6 tests) | test_sql_and_sqlite_only_in_repositories, test_domain_and_policy_have_no_ui_model_or_sqlite_dependencies, test_model_adapters_and_nlp_have_no_database_access, test_ui_does_not_touch_sql_or_repositories_directly … |
| `R-DEP-01` | PASS (2/2 tests) | test_custom_orchestration_no_langchain_or_langgraph, test_r_dep_01_requirements_pin_institutional_stack_and_do_not_pin_torch |
| `T-BOUNDARY-01` | PASS (4/4 tests) | test_model_adapters_and_nlp_have_no_database_access, test_confirm_verification_is_not_a_model_proposable_shortcut, test_boundary_01_hostile_model_output_cannot_write_or_verify, test_boundary_01_model_cannot_skip_confirmation_for_writes |
| `T-CONV-01` | PASS (3/3 tests) | test_conv_01_single_inference_two_separately_validated_outputs, test_conv_01_bad_intent_object_is_rejected_even_if_entities_are_fine, test_conv_01_unsupported_intent_never_executes |
| `T-CONV-02` | PASS (3/3 tests) | test_conv_02_outage_blocks_natural_language_and_executes_nothing, test_conv_02_no_adapter_configured_is_reported_as_unavailable, test_conv_02_structured_verification_works_during_outage_with_confirmation |
| `T-CONV-03` | PASS (4/4 tests) | test_conv_03_ambiguous_test_name_asks_and_writes_nothing, test_conv_03_missing_slot_asks_for_it, test_conv_03_ambiguous_revision_across_projects_lists_projects, test_conv_03_unknown_reference_never_guesses |
| `T-CONV-04` | PASS (7/7 tests) | test_conv_04_clarified_action_is_revalidated_then_requires_confirmation, test_conv_04_pending_action_expires_after_ten_minutes, test_conv_04_confirmation_within_ttl_works, test_conv_04_session_reset_and_restart_drop_pending_action … |
| `T-DATA-01` | PASS (2/2 tests) | test_data_01_entities_persist_and_are_retrievable, test_data_01_revision_requires_existing_project |
| `T-DATA-02` | PASS (4/4 tests) | test_data_02_duplicate_link_rejected, test_data_02_cross_project_link_rejected, test_data_02_scoped_key_unique_per_project_but_reusable_across, test_data_02_defect_cannot_link_requirement_of_other_project |
| `T-DATA-03` | PASS (11/11 tests) | test_data_03_run_associates_test_and_revision, test_data_03_run_rejects_cross_project_pair, test_data_03_database_check_blocks_cross_project_run_even_if_service_bypassed, test_data_03_invalid_result_rejected … |
| `T-DATA-04` | PASS (5/5 tests) | test_data_04_defect_with_bad_link_rolls_back_whole_defect, test_data_04_invalid_severity_rejected, test_data_04_empty_title_rejected |
| `T-GATE-01` | PASS (2/2 tests) | test_gate_01_zero_mandatory_tests_is_configuration_error, test_gate_01_only_optional_links_is_still_configuration_error |
| `T-GATE-02` | PASS (2/2 tests) | test_gate_02_no_valid_run_blocks_as_incomplete, test_gate_02_only_invalidated_runs_blocks |
| `T-GATE-03` | PASS (3/3 tests) | test_gate_03_newest_valid_pass_satisfies_and_later_fail_overrides, test_gate_03_newer_blocked_overrides_pass, test_gate_03_equal_timestamps_use_insertion_order_tiebreak |
| `T-GATE-04` | PASS (1/1 tests) | test_gate_04_invalid_newer_run_is_ignored |
| `T-GATE-05` | PASS (4/4 tests) | test_gate_05_other_revision_runs_do_not_count, test_gate_05_other_project_links_and_tests_never_count, test_gate_05_optional_link_is_not_part_of_the_gate, test_gate_05_test_mandatory_through_any_mandatory_link |
| `T-GATE-06` | PASS (10/10 tests) | test_gate_06_defect_blocking_matrix, test_gate_06_defect_without_linked_requirement_does_not_block, test_gate_06_defect_in_other_project_does_not_block |
| `T-GATE-07` | PASS (2/2 tests) | test_gate_07_new_defect_and_invalidation_take_effect_immediately_history_kept, test_gate_07_invalidating_sole_valid_pass_blocks_but_earlier_valid_pass_may_remain |
| `T-GATE-08` | PASS (2/2 tests) | test_gate_08_success_writes_event_blocked_does_not, test_gate_08_verifying_twice_records_two_events_both_history |
| `T-LLM-01` | PASS (9/9 tests) | test_llm_01_malformed_output_cannot_dispatch_anything, test_llm_01_json_inside_code_fence_is_accepted |
| `T-ORCH-01` | PASS (1/1 tests) | test_orch_01_executor_refuses_non_allowlisted_and_unconfirmed |
| `T-RESULT-01` | PASS (5/5 tests) | test_result_01_pending_is_not_reported_as_done, test_result_01_blocked_verification_is_not_success_and_asks_no_confirmation, test_result_01_configuration_error_is_reported_as_such, test_result_01_failed_write_reports_failure_not_success … |
| `T-RESULT-02` | PASS (3/3 tests) | test_result_02_replayed_key_returns_first_outcome_without_repeating, test_result_02_replayed_verification_does_not_add_a_second_event, test_result_02_double_confirm_in_chat_is_safe |
| `T-RESULT-03` | PASS (1/1 tests) | test_result_03_simulation_is_labelled_and_writes_nothing |
| `T-RETR-01` | PASS (3/3 tests) | test_retr_01_rrf_formula_k60, test_retr_01_tie_break_is_stable_source_id_order, test_retr_01_duplicates_within_a_list_count_once |
| `T-RETR-02` | PASS (5/5 tests) | test_retr_02_hits_have_ids_scores_and_provenance, test_retr_02_lexical_only_when_no_encoder_and_says_so, test_retr_02_project_scope_filters_results, test_retr_02_explicit_lexical_and_dense_strategies … |
| `T-RETR-03` | PASS (3/3 tests) | test_retr_03_source_change_is_searchable_immediately, test_retr_03_rebuild_removes_stale_documents, test_retr_03_embeddings_recomputed_only_for_changed_text |
| `T-RETR-04` | PASS (4/4 tests) | test_retr_04_encoder_requests_cpu_device, test_retr_04_model_load_failure_degrades_to_lexical_and_reports_it, test_retr_04_encoder_prefers_local_cache_then_falls_back_to_hub, test_retr_04_local_only_never_downloads_when_constructor_lacks_cache_flag |
| `T-TXN-01` | PASS (1/1 tests) | test_txn_01_event_failure_rolls_back_and_is_not_success |
| `T-TXN-02` | PASS (2/2 tests) | test_txn_02_writer_lock_blocks_concurrent_evidence_change, test_txn_02_busy_verification_returns_retryable_error_without_event |


# 10. Limitations

1. **Real data missing.** The project-specific SBC requirements and verification matrix were not available; the demo uses clearly labelled placeholder boards. No quantitative acceptance metric is encoded yet.
2. **Qwen never run by this build.** The adapter is written for the pinned Transformers stack but untested on the A40; response quality, JSON validity rate and latency of Qwen2.5-3B are unknown (E-MODEL-01).
3. **Retrieval quality measured only on a tiny placeholder corpus, partly with post-hoc queries (`E-RETR-01`).** 17 records, 18 queries; Q11-Q18 were written after earlier results were seen. On the 10 pre-registered queries Hybrid and Dense-only tie (Recall@5 1.000, MRR 0.900) and BM25-only reaches 0.950 / 0.850. The value of RRF over dense-only retrieval is therefore unproven. Re-run `evaluation/run_evaluation.py --dense` with queries labelled in advance from the real SBC requirements.
4. **Stand-in interpreter is regex-based** and was authored together with its evaluation prompts; its accuracy says nothing about Qwen or about unseen phrasing.
5. **Defect scope is project-wide** (design finding D-DEFECT-SCOPE): an open MAJOR defect blocks every revision.
6. **No authentication or roles.** Anyone using the app can confirm; the audit "actor" is a session ID.
7. **Single SQLite writer.** Concurrent writers see a retryable "busy" error; load behaviour beyond a classroom demo is untested.
8. **Institutional Linux A40 GPU environment untested locally.** Automated tests (125/125) and CPU hybrid retrieval are verified on Windows 11 (`Python 3.12.12`, SQLite `3.50.4`; `evidence/environment/rajendra_windows11_py312.json`) and Linux (`Python 3.13.18`), but the institutional Linux / PyTorch `2.8.0+cu128` GPU machine still needs `E-ENV-01` and `E-MODEL-01`.
9. **Pending actions and chat context are in memory** and lost on restart (by design).
10. **No retention policy**; history is append-only and grows.
11. **Streamlit shared runtime:** the model/encoder is cached per server process; two users share it.
12. **Embeddings recomputed lazily** at search time, so the first search after many edits is slower.
13. **Institutional GPU UI run pending.** All four Streamlit tabs (`Chat`, `Actions`, `Evidence`, `Search`) and hybrid/semantic search provenance were validated in Google Chrome on Windows 11 (`evidence/screenshots/ui_*.png`), while live Qwen-backed UI testing on the institutional GPU runtime remains pending.


# 11. Individual contribution matrix
| Member | Registration No. | Technical contribution (proposed) | Video timestamp | Demonstrated component | Repository evidence |
|---|---|---|---|---|---|
| Kartik Natarajan | 2025AA05098 | **Primary contribution: Patshala Runtime Reconnaissance, Initial Model Feasibility and D2 Technical Planning.**<br>**Patshala reconnaissance (Kartik's account):** inspected the lab runtime, Python version, available storage, storage persistence, and GPU constraints. Exact Patshala Python and free-storage values are not recorded in the reviewed repository evidence. The D2 inventory separately records local Python 3.13.7 and an institutional RunPod/A40/Python 3.12 profile supplied by the brief; those are not Patshala session measurements.<br>**Model feasibility:** selected Qwen 3B as an initial candidate based on the A10 GPU Kartik reports was available in Patshala, and tried the smaller model as an initial feasibility experiment before considering larger configurations. This was not a comparative benchmark or production-performance evaluation; the experiment's runtime/framework and measurements are not recorded here.<br>**Dependency/runtime and verification planning:** investigated package and Python compatibility and runtime constraints, and identified SQL schema requirements and verification tests for subsequent implementation. These were planning activities, not application dependency-stack, final schema, verification-service, or test-suite authorship.<br>**D2 documentation and handoff:** documented and consolidated requirements traceability, system/component architecture, data model, conversational design, technology decisions, environment constraints, and the D2-to-D3 handoff. The documentation incorporated AI-assisted inputs and collaborative design discussions; proposed design decisions were not necessarily implemented exactly as written.<br>**Challenge and resolution (draft for Kartik to review and confirm):** determining feasibility within Patshala's runtime constraints required investigating its runtime, storage persistence, Python environment, and available compute; Kartik reports selecting Qwen 3B for an initial trial on the available A10 before considering larger configurations, then documenting dependency, schema, and verification-test requirements for the subsequent implementation. This is an initial feasibility step, not a comparative benchmark or verified deployment outcome. | `35b77a6`, `930c1c9`, `cf1e617` (PR #1 merge), `7b8d3de`; `docs/D2_Architecture/01_requirements_traceability.md`, `docs/D2_Architecture/02_system_architecture.md`, `docs/D2_Architecture/03_component_design.md`, `docs/D2_Architecture/04_data_model.md`, `docs/D2_Architecture/05_conversational_design.md`, `docs/D2_Architecture/06_technology_decisions.md`, `docs/D2_Architecture/07_D3_implementation_handoff.md`, `docs/D2_Architecture/environment_inventory.md`; initial setup in `README.md` and `.gitignore` | [Kartik to add video timestamp and demo reference] | Patshala runtime reconnaissance, initial Qwen 3B feasibility experiment, and D2 technical planning; no implementation authorship claimed |
| Leo Raj | [Reg] | Data model, requirements data, importer | [mm:ss-mm:ss] | [execution] | [commits] |
| Rajendra Prasad | 2022AC05451 | Hybrid retrieval (`FTS5/BM25` + CPU `MiniLM` + `RRF`), `E-RETR-01` 3-way evaluation harness, traceability & D4 testing | [mm:ss-mm:ss] | Hybrid search provenance, `run_evaluation.py --dense`, `trace_report.py` (126/126 tests) | `206d4b6`, `7d9a58c`, `60af2a5` (+ review-fix commit on PR #2) |
| Sugan Gowtham | [Reg] | Conversation layer, UI | [mm:ss-mm:ss] | [execution] | [commits] |

Placeholders are intentional: registration numbers, commits and timestamps must come from the members. The baseline was AI-assisted (see `docs/ai_assistance_disclosure.md`).

# 12. Links
GitHub: [to be filled] - Tag: `assignment-1` - Microsoft Stream: [to be filled]

# 13. References
Reciprocal Rank Fusion: Cormack, Clarke and Buettcher, SIGIR 2009. SQLite FTS5 documentation (sqlite.org/fts5.html). Qwen2.5 model card (Hugging Face, Qwen/Qwen2.5-3B-Instruct). Sentence-Transformers documentation (sbert.net). Streamlit documentation (docs.streamlit.io).
