# D1 - Problem Definition and Use Cases (DRAFT)

> Sections marked **[FROM RAJ]** depend on the SBC requirements document, which was not available when this draft was written. Replace them; do not submit placeholder text.

## Title and domain
**VeriBot - conversational verification coordinator for open-hardware prototype testing** (hardware validation / electronics engineering). **[FROM RAJ: confirm title and the SBC (single-board computer) scope.]**

## Real-world problem
Hardware teams track requirements, test cases, test runs and defects in separate sheets and chats. Before a prototype revision is signed off, someone must manually check that every mandatory test has a *current valid pass*, that no later failure has overridden an earlier pass, and that no open critical/major defect still blocks it. These checks are repetitive, easy to get wrong, and a wrong "verified" claim is costly.

## Target users
Hardware test engineers recording runs and defects; reviewers deciding whether a revision may be signed off; students/instructors in a validation course. **[FROM RAJ: refine personas.]**

## Expected benefits
- A single place to ask "why can't Rev B be verified?" and get the exact blocking evidence.
- Verification can never be granted by the language model or by a typo: a deterministic gate decides.
- Every state change is confirmed first and leaves an audit trail.

## Boundaries (what the system does not do)
No physical measurement or instrument control; no authentication or multi-user permissions in Phase I; no automated test execution; the model never reads or writes the database and never decides verification. Data is synthetic or team-authored only.

## Measurable objectives
| # | Objective | How measured |
|---|---|---|
| O1 | A revision is reported verifiable only when every mandatory test has a newest valid PASS and no blocking defect exists | `tests/test_verification_gate.py` (28 tests) |
| O2 | No state change without explicit confirmation; expired/duplicate confirmations change nothing | `tests/test_conversation.py` (T-CONV-04, T-RESULT-02) |
| O3 | Ambiguous input produces a clarification and no write | T-CONV-03 tests, transcript `UC2` |
| O4 | Responses distinguish success, simulation, failure, pending approval, blocked, unavailable | T-RESULT-01/03 tests |
| O5 | Natural-language outage never blocks the structured path | T-CONV-02 tests, transcript `NEG3` |
| O6 | **[FROM RAJ/KARTHIK]** quantitative acceptance targets per requirement (e.g. thresholds, units) | verification matrix |

## Functional requirements
FR-01 to FR-10 and NFR-01 to NFR-11 are defined in `docs/D2_Architecture/01_requirements_traceability.md` and traced to tests in `docs/D4_Testing/traceability_results.md`. Domain requirements for the SBC itself are **[FROM RAJ]**.

## Use cases (all executed; transcripts in `evidence/transcripts/`)
| # | Scenario | Example user input | Expected behaviour | Success criterion | Transcript |
|---|---|---|---|---|---|
| UC1 | Explain why a revision is blocked | "is rev B verified in alpha board?" | Live gate evaluation listing each blocker | Blockers listed exactly match current evidence; nothing written | `UC1_gate_status_explained.md` |
| UC2 | Record a test run with ambiguity | "record the thermal-cycle test as passed on rev B" | Asks which of two matching tests; then asks to confirm; then commits | No run is saved until "confirm"; gate changes accordingly | `UC2_record_run_with_clarification.md` |
| UC3 | Log and close defects | "log a major defect ... affects ALPHA-REQ-04" / "close defect ALPHA-DEF-01" | Confirm, then commit; defect list reflects it | Defect appears/changes only after confirm | `UC3_defect_lifecycle.md` |
| UC4 | Verify a revision | "verify rev A in beta board" -> "confirm" | Shows summary, records one event after confirm; blocked revisions are refused with reasons | Exactly one event; repeat confirm changes nothing | `UC4_verify_success_and_blocked.md` |
| UC5 | Simulation and search | "what if I verified rev A?" / "search power sequencing" | Simulation labelled, nothing recorded; search shows how each hit was found | No event written; hits carry provenance | `UC5_simulation_and_search.md` |
| UC6 | Model unavailable | "verify rev A..." with Qwen down | Clear unavailable message; structured form still works with confirmation | Nothing executed from the failed interpretation | `NEG3_model_unavailable_fallback.md` |

Phase II extension (planned, not built): **[team to confirm with faculty]** e.g. richer requirement review and test-planning assistance.
