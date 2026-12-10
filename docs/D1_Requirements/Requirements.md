**Overview**

**Proposed title:** VeriBot, a conversational verification coordinator for open-hardware prototypes 

**Domain:** Hardware verification and test management for open-hardware projects, for example a small open-source board such as a sensor module or motor driver taken from prototype revision to a verified release.

**Real-world problem.** Open-hardware teams track requirements, test runs and defects in separate places: a requirements spreadsheet, lab notebooks or CI logs, and an issue tracker. Nobody can quickly answer "is revision B ready to be marked verified?" without cross-checking all three by hand. The common failure is a board revision being declared verified while a mandatory test is still unrun, failed, or blocked by an open defect. That mistake surfaces later as a field failure, a costly re-spin, or a certification problem.

**What the assistant does.** Engineers ask in plain language about requirements, tests and defects. The assistant answers from a single linked store (SQLite), records new test runs and defects through validated tool calls, and enforces a **verification gate**: it refuses to mark a requirement or a board revision as verified while any linked mandatory test is not passed or any linked defect of severity major or higher is open. Every refusal names the exact blockers.

**Target users**

| User | Role in verification | What they ask the assistant |
|----|----|----|
| Test engineer | Runs bench and lab tests on a board revision | Which tests are pending for rev B? Log this run as failed. |
| Hardware design engineer | Owns requirements and fixes defects | Which requirements does defect D-12 affect? What is blocking REQ-PWR-03? |
| Verification lead / project maintainer | Signs off a revision as verified | Can I mark rev B verified? What exactly is still open? |
| Open-source contributor | Volunteers tests or reports defects | How do I report a defect against the USB requirement? |

The assistant serves small teams of about 3 to 15 people, where a dedicated test-management tool is too heavy and a spreadsheet is too error-prone.

**Expected benefits**

> •      **No premature sign-off.** The gate blocks verification while mandatory tests or major defects are open, so a revision cannot be declared verified by mistake.
>
> •      **Faster status answers.** "What is blocking rev B?" takes one question instead of cross-checking three sources.
>
> •      **Full traceability.** Every test run and defect is linked to at least one requirement, so coverage gaps are visible.
>
> •      **Lower entry barrier.** Contributors log results in plain language; the assistant turns them into validated records.
>
> •      **Auditable actions.** Every write reports whether it succeeded, failed, was simulated or awaits approval, which D4 requires.

**Scope boundaries**

**In scope for Phase I**

> •      One project with board revisions, requirements, test cases, test runs and defects, stored in SQLite and linked many-to-many (requirement to test case, test run to test case, defect to requirement).
>
> •      A Streamlit chat interface with multi-turn memory of the current board revision, requirement and test in focus.
>
> •      Natural-language queries answered by tool calls over SQLite, plus hybrid retrieval (BM25 + embeddings, fused with RRF) over requirement and test-procedure text.
>
> •      Validated write actions: log a test run, open or update a defect, link a defect to a requirement, request verification.
>
> •      The verification gate, with an explicit list of blockers when it refuses.
>
> •      Clarifying questions when a request is ambiguous, for example a test name that matches two tests.

**Out of scope for Phase I** (In-scope for Phase II)

> •      Ingesting raw test-report files such as PDFs, CSV logs or JUnit XML (Phase II).
>
> •      Requirement coverage dashboard (Phase II).
>
> •      Defect-triage assistant that suggests severity, owner or duplicates (Phase II).
>
> •      Controlling lab instruments or running tests automatically.
>
> •      Integrations with real external trackers such as GitHub Issues or Jira; any such action is simulated and labelled as simulated.
>
> •      User accounts and authentication beyond a simple role selector.

**Data and safety constraints**

> •      Only synthetic data: a fictional open-hardware board with about 20 to 30 requirements, 30 to 40 test cases and seeded runs and defects.
>
> •      No real credentials or personal data; API keys only through .env, with a placeholder .env.example.
>
> •      The assistant never reports a write as done unless the database commit succeeded.

**Measurable objectives**

Targets are proposed starting points for Phase I, measured on a fixed synthetic test set so results are reproducible. Adjust them once the first runs give a baseline.

| ID | Objective | Target | How it is measured |
|----|----|----|----|
| O1 | Gate correctness: no revision or requirement is marked verified while a blocker exists | 100% of 20 gate test cases (10 should pass, 10 should block) | Scripted pytest cases against seeded data |
| O2 | Tool-call accuracy: the right tool with valid arguments for a request | at least 90% on a labelled set of 50 prompts | Compare chosen tool and arguments with expected |
| O3 | Retrieval quality on requirement and procedure text | Recall@5 at least 0.85 on 30 queries; hybrid beats BM25-only and dense-only | Labelled query set; report all three |
| O4 | Context retention: uses earlier-turn entities without asking again | at least 90% of 10 multi-turn scripts | Script checks that no re-ask occurs and the right ID is used |
| O5 | Honest action status: no false success claims | 0 false successes across all negative tests | Compare reply status with database state after each test |
| O6 | Clarification on ambiguity | asks a clarifying question in at least 8 of 10 ambiguous prompts | Labelled ambiguous prompt set |
| O7 | Responsiveness | median reply under 5 s, 95th percentile under 10 s | Logged timings over the 50-prompt set, 3 repeats |

**Functional requirements**

| ID | Requirement | Priority | Use cases |
|----|----|----|----|
| FR1 | Store revisions, requirements, test cases, test runs and defects in SQLite with explicit link tables | Must | All |
| FR2 | Answer status questions (pending, failed, blocked tests; open defects) for a revision or requirement through tool calls on the database | Must | UC1, UC5 |
| FR3 | Log a test run (test case, revision, result, notes) after validating that the IDs exist and the result is one of pass, fail, blocked | Must | UC2 |
| FR4 | Open a defect with title, severity and at least one linked requirement; ask for missing mandatory fields | Must | UC3 |
| FR5 | Enforce the verification gate and list every blocker when refusing | Must | UC4 |
| FR6 | Remember the revision, requirement and test in focus across turns and resolve references such as "it" or "that test" | Must | UC2, UC6 |
| FR7 | Ask a clarifying question when a reference matches more than one record or none | Must | UC6 |
| FR8 | Search requirement and test-procedure text with hybrid BM25 + dense retrieval fused by RRF, citing record IDs | Must | UC5 |
| FR9 | Label every action result as succeeded, failed, simulated or pending approval | Must | UC2, UC3, UC4, UC7 |
| FR10 | Handle invalid input, unknown IDs and tool or model failures without crashing | Must | UC7 |
| FR11 | Keep an audit log of tool calls, arguments, results and timings | Should | D4 evidence |

**Key non-functional requirements:** reproducible setup from requirements.txt and a seed script; model name, version and settings recorded in config; no secrets in the repository.

**Conversational use cases**

Seven scenarios are listed: the five required core cases plus two that cover the D4 multi-turn and negative tests. All data is from a synthetic board, "OpenMotor" motor-driver board, revision B. UC4 is the defining case for this domain.

| ID | Scenario | Example user input | Expected behaviour | Output | Success criteria |
|----|----|----|----|----|----|
| UC1 | Revision status | "What's still open for OpenMotor rev B?" | Calls the status tool for rev B; groups tests by pending, failed and blocked; lists open defects by severity | Summary such as "3 mandatory tests pending (TC-07, TC-11, TC-19), 1 failed (TC-04), 2 open defects (D-12 major, D-15 minor)" with record IDs | Counts and IDs match the database exactly; no invented records |
| UC2 | Log a test run | "TC-04 passed on rev B, ripple measured 38 mV" | Validates TC-04 and rev B exist; creates the run with result pass and the note; reports status | "Logged run R-58: TC-04 on rev B, PASS (succeeded). Linked requirement REQ-PWR-03 now has 0 failing tests." | Row exists in the database; reply says succeeded only after commit |
| UC3 | Report a defect with missing fields | "The USB port drops out under load, log a bug" | Finds the likely requirement (REQ-USB-02) by retrieval; asks for severity because it is mandatory; then creates the defect | Clarifying question, then "Opened D-21 (major), linked to REQ-USB-02 (succeeded)" | Asks exactly for the missing field; does not ask again for anything already given |
| UC4 | Verification gate refusal | "Mark rev B as verified" | Runs the gate check; finds blockers; refuses and lists them; offers next steps | "Cannot verify rev B. Blockers: TC-07, TC-11 not run (mandatory); D-12 open (major, REQ-PWR-01)." Status: not performed | Revision remains unverified in the database; every blocker listed; no false success |
| UC5 | Requirement search and traceability | "Which requirements cover thermal shutdown, and how are they tested?" | Hybrid search over requirement text; follows links to test cases and latest runs | Ranked list such as REQ-THM-01 and REQ-THM-02, each with linked test cases and latest results, citing IDs | Relevant requirements appear in the top 5; links match the database |
| UC6 | Multi-turn context and ambiguity | Turn 1: "Show me REQ-PWR-03." Turn 2: "Which tests cover it?" Turn 3: "Log the load test as failed." | Resolves "it" to REQ-PWR-03; at turn 3 "the load test" matches TC-04 and TC-09, so asks which one; then logs using the remembered revision | Turn 3 reply: "Did you mean TC-04 (static load) or TC-09 (dynamic load)?" then the logged run | Never asks again for the requirement or revision; asks one clarifying question; logs to the right test |
| UC7 | Invalid input and tool failure | "Log TC-99 as passed" (TC-99 does not exist), or the database is locked during a write | Validation rejects the unknown ID and suggests the closest matches; on a write error, reports failure and keeps the conversation going | "TC-99 does not exist. Did you mean TC-09?" or "Could not save the run: database unavailable (failed). Nothing was recorded." | No crash; no record created; status shown as failed, never succeeded |

UC1 to UC5 are the five distinct core scenarios for the approval form. UC6 covers the D4 multi-turn requirement and UC7 covers the negative and edge-input tests.
