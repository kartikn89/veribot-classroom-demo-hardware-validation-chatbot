# D3 - Working implementation

Implements the 12-step handoff in `docs/D2_Architecture/07_D3_implementation_handoff.md`. Test status is generated in `docs/D4_Testing/traceability_results.md`.

## Run it
```
python -m venv .venv && .venv\Scripts\activate          # Windows;  source .venv/bin/activate on Linux
pip install -r requirements.txt                          # LOCAL laptop only - see installation_and_environment.md for the GPU machine
python scripts/seed_db.py --reset                        # creates data/veribot.sqlite3 with the placeholder boards
set VERIBOT_INTERPRETER=rules                            # laptop without GPU (labelled simulation); default is qwen
streamlit run app.py
python -m pytest                                         # 122 tests
```
Interpreter modes: `qwen` (default; needs the institutional GPU runtime), `rules` (deterministic stand-in, every answer is labelled simulation), `off` (structured forms only). Set `VERIBOT_DENSE=off` to skip loading the embedding model.

## Module map (D2 layout -> files)
| Handoff step | Module | Notes |
|---|---|---|
| 2 domain types and protocols | `src/veribot/domain/types.py` | frozen dataclasses, enums, outcome kinds; no SQL/UI/model imports (tested) |
| 3 schema | `src/veribot/repositories/schema.sql` | composite project FKs, CHECKs, append-only triggers, FTS5 + embedding tables, idempotency/audit table |
| 4 repositories, unit of work | `repositories/db.py`, `sqlite_repos.py` | the only SQL in the project; `BEGIN IMMEDIATE` for writes; typed errors |
| 5 services, evaluator | `services/{catalog,runs,defects,verification}.py` | `evaluate_verification` is a pure function; `verify_revision` loads evidence, evaluates and inserts the event in one transaction |
| 6 retrieval | `retrieval/{lexical,dense,rrf,coordinator}.py` | FTS5/BM25 + CPU Sentence Transformers + RRF(k=60); honest lexical-only degradation |
| 8 Qwen adapter | `llm/qwen.py`, `nlp/prompt.py` | Transformers, lazy load, JSON proposal only; **not run in the build sandbox** |
| 9 validator, resolver, dialogue | `nlp/validation.py`, `dialogue/{resolution,manager,state}.py` | separate intent/entity validation; clarification; 10-minute pending action |
| 10 executor, responses | `tools/executor.py`, `responses.py` | allowlist, idempotency in the same transaction, success only after COMMIT |
| 11 UI | `ui/app.py`, `app.py` | chat + structured forms + evidence + search |
| composition | `bootstrap.py`, `config.py`, `seed.py`, `importer.py` | |
| stand-in model | `llm/rules.py` | **not Qwen**; used for laptops and tests; always labelled simulation |

## Request pipeline (as built)
message -> `SingleInference` (one adapter call) -> `classify_intent` and `extract_entities` validated **separately** -> `validate_proposal` (allowlist, required slots, values) -> `ContextResolver` (mentions -> current IDs, or clarification) -> read: execute and render; write: summarise + **pending action (10 min, idempotency key)** -> "confirm" -> re-validate references -> executor (`BEGIN IMMEDIATE`, idempotency check, service call, audit row, COMMIT) -> response rendered from the real result.

## Where the build differs from the D2 text (see also `docs/D2_Architecture/08_D3_reconciliation.md`)
Embeddings are recomputed lazily on the next search instead of inside the source transaction; a rule-based stand-in interpreter exists beside Qwen; a dry-run `simulate_verification` intent provides the "simulated execution" state; defects are numbered in the project's own scheme.
