# VeriBot — Codebase Analysis

This document analyzes the VeriBot codebase as implemented today: a Python/Streamlit/SQLite conversational verification coordinator for open-hardware prototype testing, with Qwen2.5-3B-Instruct (via Hugging Face Transformers) for natural-language interpretation and a deterministic Python core enforcing a "verification gate."

It follows a documentation template originally written for a Spring/Java REST service. That template's sections (API endpoints, Maven dependencies, IntelliJ setup, Spring profiles, hexagonal design) have been reinterpreted for what this project actually is — there is no REST API, no JVM, and no Spring profiles. VeriBot's "interface" is a Streamlit chat + structured-form app backed by an internal, allowlisted intent dispatcher; its "subsystems" are in-process (an LLM adapter, SQLite repositories, a hybrid retrieval coordinator), not external services; and its "profiles" are two real runtime configurations (local, GPU-less vs. institutional, GPU-backed) rather than Spring deployment profiles.

Every claim below was produced by reading the actual source in this repository — `src/veribot/`, `app.py`, `tests/`, `docs/`, `evidence/` — not by re-stating the earlier D1/D2 design docs, which in places have been superseded by the real implementation (noted explicitly where that happened). File and line references (`file_path:line`) are given throughout so claims can be checked directly against the code.

## Contents

1. [Development Prerequisites](#1-development-prerequisites)
2. [Conversational Interface Overview](#2-conversational-interface-overview)
3. [Subsystem Interactions](#3-subsystem-interactions)
4. [Database Schema Analysis](#4-database-schema-analysis)
5. [Sequence Diagrams (PlantUML)](#5-sequence-diagrams-plantuml)
6. [C4 Diagram (PlantUML)](#6-c4-diagram-plantuml)
7. [Endpoint Flow and Hexagonal Design](#7-endpoint-flow-and-hexagonal-design)
8. [Configuration Analysis](#8-configuration-analysis)
9. [Recommendations for Improvement](#9-recommendations-for-improvement)
10. [Subsystem Invocation Table](#10-subsystem-invocation-table)
11. [Cross-Cutting Findings](#11-cross-cutting-findings)

---

## 1. Development Prerequisites

VeriBot is a Python 3 project (Streamlit UI, SQLite persistence, Qwen2.5-3B-Instruct via Hugging Face Transformers). There is no Maven/Gradle build and no IntelliJ project — setup is `pip`/`venv` based.

### Two distinct runtime profiles

The repository explicitly documents **two separate environments** and warns against conflating them (`docs/D2_Architecture/environment_inventory.md`, `docs/D3_Implementation/installation_and_environment.md`):

**Local development profile (no GPU)**
- Observed locally on Windows 11 with `Python 3.13.7` (`environment_inventory.md:11`); the build that produced the "122 tests pass" claim in `README.md:7` actually ran on **Linux, Python 3.13.18** per `installation_and_environment.md:6`.
- No GPU/CUDA required. The LLM interpreter is set to the deterministic stand-in via `VERIBOT_INTERPRETER=rules` (README.md:15, 19), so Qwen is never loaded.
- Dense (embedding) retrieval runs CPU-only regardless of profile (`VERIBOT_DENSE=off` can disable it entirely if the sandbox cannot reach the Hugging Face hub — `installation_and_environment.md:11,14`).
- `pytest` is the only dev-only dependency (`requirements.txt:11`); 126 tests (per `evidence/test_results/junit.xml`, see §9) run with no GPU and no network.

**Institutional GPU profile (the one that can actually run Qwen)**
- Linux container on RunPod, **Python 3.12** virtual environment, **NVIDIA A40** GPU, **PyTorch 2.8.0+cu128 preinstalled** (`environment_inventory.md:19-23`).
- Transformers 4.51.3 / Accelerate 1.7.0 / Hugging Face Hub 0.30.2 / Safetensors 0.5.3 are the versions actually present on that machine and are the ones pinned in `requirements.txt` (see below).
- The venv **shares system packages**, and the GPU budget is a limited $10 shared with a future assignment (`environment_inventory.md:29-30`) — this is why the setup doc insists on a reviewed, dry-run install rather than a blind `pip install -r requirements.txt` (`installation_and_environment.md:16-23`).
- Embeddings are deliberately kept **off the GPU**: the Sentence-Transformers encoder is constructed with `device="cpu"` (`installation_and_environment.md:23`; confirmed in `src/veribot/retrieval/dense.py` per `test_retr_04_encoder_requests_cpu_device`), reserving the A40 for Qwen only.
- As of the current state of the repo, Qwen has **never actually been run** — `README.md:27` and `installation_and_environment.md:9-10` both say the adapter is implemented but unverified against the pinned Transformers stack, and the model smoke test (`scripts/model_smoke.py`) has not been executed.

### What is genuinely required vs. optional
- Required everywhere: Python ≥3.12 (3.12 institutional / 3.13 observed locally — compatibility across both is explicitly **not yet verified**, `environment_inventory.md:36`), `pip`/`uv`, SQLite3 with FTS5 (bundled with CPython's `sqlite3` module; confirmed in use via `PRAGMA` calls in `src/veribot/repositories/db.py:45-47`).
- Required only on the institutional machine: CUDA-capable GPU, the exact pinned `transformers`/`accelerate`/`huggingface-hub`/`safetensors` versions, and care not to disturb the preinstalled torch build.
- Optional: `sentence-transformers` download of `all-MiniLM-L6-v2` for dense retrieval (requires network access the sandbox used for the "122/126 tests pass" claim did **not** have — `installation_and_environment.md:11`); `HF_TOKEN` for gated models (not needed for Qwen2.5-3B-Instruct, which is public).

### Dependencies

`requirements.txt` (repo root) is deliberately split into pinned and unpinned packages:

```
streamlit                       # unpinned
transformers==4.51.3            # pinned
accelerate==1.7.0               # pinned
huggingface-hub==0.30.2         # pinned
safetensors==0.5.3              # pinned
sentence-transformers           # unpinned
numpy                           # unpinned
pytest                          # unpinned, dev dependency
```

The four pinned packages are pinned **because they must match the institutional machine's already-installed versions exactly** (`docs/D2_Architecture/06_technology_decisions.md:21`, `environment_inventory.md:36`). `streamlit`, `sentence-transformers`, `numpy`, and `pytest` are left unpinned because they have no version coupling to the protected CUDA/PyTorch stack — but `sentence-transformers` is the real risk: it depends transitively on PyTorch, and an unconstrained resolver run on the institutional box could try to upgrade/replace the preinstalled `torch==2.8.0+cu128` (`06_technology_decisions.md:31`, `installation_and_environment.md:16-20`).

`constraints/institutional-py312.txt` exists precisely to neutralize that risk — it is **not** a second requirements file to install from, but a resolver *constraint* file:
```
torch==2.8.0
transformers==4.51.3
accelerate==1.7.0
huggingface-hub==0.30.2
safetensors==0.5.3
```
The documented procedure is `uv pip install --dry-run -r requirements.txt -c constraints/institutional-py312.txt`, reviewing the plan, and rejecting it if it proposes touching torch/CUDA packages at all (`installation_and_environment.md:17-21`). This constraints file is also explicitly flagged in its own header as unverified against the real `pip list` on the target and must be checked before use (`constraints/institutional-py312.txt:6-7`). `tests/test_architecture.py` even has an automated guard for this intent — `test_r_dep_01_requirements_pin_institutional_stack_and_do_not_pin_torch` (confirmed present in `evidence/test_results/junit.xml`) — which statically checks that `requirements.txt` pins the institutional stack but does **not** pin `torch` itself (so the resolver never has grounds to touch it).

### Code setup (actual steps that work today)

From `README.md:12-18`, the real quick start on a laptop with no GPU is:
```bash
pip install -r requirements.txt
python scripts/seed_db.py --reset
export VERIBOT_INTERPRETER=rules   # Linux/macOS; `set VERIBOT_INTERPRETER=rules` on Windows
streamlit run app.py
python -m pytest
```
- `app.py` (repo root) is a 9-line Streamlit launcher that puts `src/` on `sys.path` and calls `veribot.ui.app.main()` (`app.py:1-9`). There is no separate build step — Streamlit executes this file directly.
- `scripts/seed_db.py` creates/refreshes the SQLite database from the placeholder seed JSON (`data/seed/placeholder_boards.json`); it is idempotent and supports `--reset` to delete the DB file (and its WAL/SHM files) first (`scripts/seed_db.py:1-9,21-23`).
- `VERIBOT_INTERPRETER` has three values actually read by `config.py`: `qwen` (default, needs the GPU/Transformers stack), `rules` (deterministic simulated interpreter, used for local demo/dev), and `off` (no NL interpretation at all — structured-form only) (`README.md:19`, `src/veribot/config.py:45`).
- Tests run with plain `python -m pytest`; `pytest.ini` sets `pythonpath = src` so no editable install (`pip install -e .`) is required (`pytest.ini:1-6`).
- There is no `setup.py`/`pyproject.toml` packaging step — `src/veribot` is imported purely via the `pythonpath` mechanism (pytest) or the manual `sys.path.insert` (app.py, scripts/*).

**Editor recommendation:** the project brief and `environment_inventory.md:10` call for **VS Code** (with Codex), not IntelliJ — there is no Java/Maven tooling anywhere in this repository, so IntelliJ's project model does not apply. VS Code with the Python extension (for `pytest` test discovery against `pytest.ini`, and the Python interpreter picker for switching between the local 3.13 venv and an institutional-style 3.12 venv) is the natural fit here.

### Project structure (actual repository map)

```
veribot-classroom-demo-hardware-validation-chatbot/   (repo root)
├── app.py                        Streamlit entry point (`streamlit run app.py`)
├── requirements.txt              Pinned institutional stack + unpinned local deps
├── constraints/
│   └── institutional-py312.txt   Resolver constraint file for the GPU machine (not for direct install)
├── pytest.ini                    pythonpath=src, testpaths=tests, `slow` marker
├── .env.example                  Optional local config template (no secrets committed)
├── data/
│   ├── .gitkeep
│   └── seed/placeholder_boards.json   Synthetic "Alpha/Beta Board" seed data
├── src/
│   └── veribot/
│       ├── __init__.py
│       ├── bootstrap.py          Wires Database + Services + Orchestrator for app/scripts
│       ├── common.py             Clock, id generation, timestamp parsing helpers
│       ├── config.py             Settings dataclass + load_settings() (env/.env driven)
│       ├── errors.py             Typed exception hierarchy (see §8/§9)
│       ├── importer.py           CSV importer for real requirements/matrix data
│       ├── orchestrator.py       Interpret -> validate -> resolve -> confirm -> execute -> respond
│       ├── responses.py          Renders OperationResult/VerificationDecision into chat text
│       ├── seed.py               build_database(): schema init + seed-JSON loader
│       ├── dialogue/             manager.py (confirmation/TTL), resolution.py (context/ambiguity),
│       │                          state.py (ConversationContext, PendingClarification)
│       ├── domain/                types.py — frozen dataclasses/enums (OutcomeKind, RunResult, etc.)
│       ├── llm/                  base.py (LLMAdapter/ModelUnavailable), qwen.py (HF Transformers
│       │                          adapter), rules.py (deterministic "rules" stand-in interpreter)
│       ├── nlp/                  entities.py, intent.py, prompt.py, validation.py — model-output
│       │                          parsing/validation (never touches the DB)
│       ├── repositories/         db.py (Database/UnitOfWork, all SQLite connection + txn logic),
│       │                          schema.sql, sqlite_repos.py (all SQL lives here), __init__.py
│       ├── retrieval/            coordinator.py, dense.py (Sentence-Transformers, CPU), lexical.py
│       │                          (FTS5/BM25), rrf.py (Reciprocal Rank Fusion)
│       ├── services/             catalog.py, defects.py, indexing.py, runs.py, verification.py
│       │                          (the deterministic gate lives here — see §9)
│       ├── tools/                executor.py — the single allowlisted read/write dispatch point
│       └── ui/                   app.py — the actual Streamlit page/chat UI
├── tests/                        test_architecture.py, test_conversation.py, test_data_layer.py,
│                                   test_importer.py, test_retrieval.py, test_ui_smoke.py,
│                                   test_verification_gate.py, conftest.py
├── scripts/                      seed_db.py, import_csv.py, env_inventory.py, model_smoke.py,
│                                   generate_transcripts.py, build_report.py, trace_report.py
├── evaluation/                   run_evaluation.py, datasets/{conversation_prompts,multi_turn,
│                                   retrieval_queries}.json
├── evidence/                     environment/*.json, evaluation/{results.json,results.md},
│                                   test_results/{pytest_summary.txt,junit.xml}, transcripts/*.md,
│                                   screenshots/*.png
├── report/                       Group_50_A1_PhaseI_Report.{md,pdf}, report_template.md, report.css
└── docs/
    ├── D1_Requirements/           Requirements.md, D1_problem_and_use_cases.md, templates/*.csv
    ├── D2_Architecture/           01_requirements_traceability.md … 08_D3_reconciliation.md,
    │                               environment_inventory.md
    ├── D3_Implementation/        installation_and_environment.md, design_decisions.md,
    │                               review_checklist.md, PUBLISH_MANIFEST.md
    ├── D4_Testing/                test_plan_and_results.md, traceability_results.md, limitations.md
    └── diagrams/                  architecture.{mmd,png}, er_diagram.{mmd,png}
```
This map was produced from an actual `find` over the repository root, not inferred from docs.

### Configuration needed to set up this project

There is **no `config/` directory**. Configuration is code-based: `src/veribot/config.py` defines a `Settings` dataclass and a `load_settings()` function that reads environment variables (optionally pre-loaded from a root-level `.env` file). `.env.example` (repo root) is the template:
```
VERIBOT_DATABASE_PATH=data/veribot.sqlite3
HF_HOME=hf_cache
HF_TOKEN=
```
To set the project up for local (no-GPU) development, the only configuration actually needed is:
1. Copy `.env.example` to `.env` if you want to override the DB path or HF cache location (neither is required — defaults work out of the box).
2. Set `VERIBOT_INTERPRETER=rules` (env var, not `.env`-loaded by default unless you add it to `.env` yourself — `config.py` reads `VERIBOT_INTERPRETER` the same way as the other vars) to avoid needing Qwen/GPU at all.
3. Optionally set `VERIBOT_DENSE=off` to skip the Sentence-Transformers download entirely in network-restricted sandboxes.

Full detail on every setting is in §8.

---

## 2. Conversational Interface Overview

VeriBot has no REST API. Its interface is a Streamlit app (`src/veribot/ui/app.py`) with four tabs — **Chat**, **Actions**, **Evidence**, **Search** — all backed by a single `Orchestrator` (`src/veribot/orchestrator.py`) that both the chat box and the structured forms call. There is one allowlisted `ToolExecutor` (`src/veribot/tools/executor.py`) that is the only code permitted to touch the database on behalf of a conversation turn. The "endpoints" below are therefore **intents**: the fixed set the system recognizes, enumerated in `src/veribot/domain/types.py:198-203` as `READ_INTENTS` / `WRITE_INTENTS` (together `SUPPORTED_INTENTS`), and allowlisted a second time in `ToolExecutor.ALLOWED_READS` / `ALLOWED_WRITES` (`src/veribot/tools/executor.py:20-21`). Anything the model or a form produces outside this allowlist is rejected with `OutcomeKind.UNSUPPORTED` / `NOT_ALLOWLISTED` (`src/veribot/tools/executor.py:28-30,122-124`) before it reaches any service.

Two front doors feed the same pipeline:
- **Chat** (`_chat_tab`, `src/veribot/ui/app.py:57-69`) calls `rt.orchestrator.handle_message(ctx, prompt)` — free text goes through NL interpretation.
- **Actions** (`_actions_tab`, `src/veribot/ui/app.py:72-123`) builds `slots` from Streamlit widgets and calls `rt.orchestrator.handle_structured(ctx, intent, slots)` — no model is involved, but validation, resolution, confirmation and execution are identical (`Orchestrator.handle_structured`, `src/veribot/orchestrator.py:44-47`).

### 2.1 Pipeline (how a request is actually handled)

`Orchestrator._process` (`src/veribot/orchestrator.py:108-124`) is the single pipeline both front doors funnel into:

1. **Interpretation** (chat only) — `Orchestrator._interpret_and_process` (`src/veribot/orchestrator.py:91-105`) shares one model inference between `classify_intent` (`src/veribot/nlp/intent.py:8-12`) and `extract_entities` (`src/veribot/nlp/entities.py:8-10`) via `SingleInference` (`src/veribot/nlp/entities.py:13-25`), which caches the adapter's raw `propose()` output so intent and entities are extracted from the *same* generation rather than two separate calls.
2. **Untrusted-output validation** — `nlp/validation.py`: `extract_json_object` (`:18-40`) strips code fences and extracts the first balanced `{...}`; `validate_intent_object` (`:43-52`) coerces any intent not in `SUPPORTED_INTENTS` to `"unknown"`; `validate_entities_object` (`:55-76`) drops any slot name not in `SLOTS` (`src/veribot/nlp/prompt.py:8-9`) and rejects non-string values. Any failure raises `MalformedModelOutput`, caught in the orchestrator and turned into a `CLARIFICATION`, never a dispatch (`src/veribot/orchestrator.py:101-104`).
3. **Proposal validation** — `v.validate_proposal` (`src/veribot/nlp/validation.py:137-153`): normalizes `result`/`severity`/`status` (`normalise_value`, `:104-113`) and checks each intent's `REQUIRED_SLOTS` (`:80-87`); a missing/invalid slot returns a `Clarification` with a canned `SLOT_QUESTIONS` prompt (`:88-95`), never a half-formed command.
4. **Resolution** — `ContextResolver.resolve` (`src/veribot/dialogue/resolution.py:101-252`) turns untrusted text mentions ("thermal-cycle", "rev B") into real row IDs by querying the catalog/defects services (read-only) via `_choose` (`:68-98`), which does exact-ID, exact-key, then fuzzy-token matching and returns a `Clarification` with up to 8 disambiguation `options` on multiple matches, or "I couldn't find a `{kind}` matching…" on zero matches.
5. **Branch** — reads go straight to `ToolExecutor.execute_read`; writes go to `Orchestrator._prepare_write` (`:126-141`), which requests confirmation instead of executing.
6. **Confirmation lifecycle** (writes only) — see §2.4.
7. **Execution** — `ToolExecutor.execute_write` (`src/veribot/tools/executor.py:121-148`), inside one `unit_of_work(write=True)` transaction, idempotency-checked, then dispatched to `_w_<intent>`.
8. **Response rendering** — `responses.render_read` / `render_write` (`src/veribot/responses.py:36-107`) map the actual `OperationResult.kind` to text; the UI badge (`BADGE`, `:9-14`) is keyed off that same enum, so the model's wording can never imply success that didn't happen (FR-09, stated in the module docstring, `responses.py:1-3`).

### 2.2 Capabilities (the real allowlisted intents)

| Intent | Kind | Trigger (NL / form) | Handler(s) | Required slots (`REQUIRED_SLOTS`) |
|---|---|---|---|---|
| `list_projects` | read | "list projects" | `ToolExecutor._r_list_projects` (`executor.py:40-43`) | none |
| `list_revisions` | read | "what revisions are there" | `_r_list_revisions` (`:45-50`) | none |
| `show_revision_status` | read | "is rev B verified?" / "why can't we verify rev B" | `_r_show_revision_status` (`:52-64`) → `VerificationService.current_decision` | `revision` |
| `list_runs` | read | "show runs" / "show runs for rev B" | `_r_list_runs` (`:74-81`) | `revision` |
| `list_defects` | read | "what defects are open" | `_r_list_defects` (`:83-89`) | none |
| `show_requirement` | read | "describe ALPHA-REQ-03" | `_r_show_requirement` (`:91-100`) | `requirement` |
| `show_test_case` | read | "what is ALPHA-TC-04" | `_r_show_test_case` (`:102-111`) | `test` |
| `search` | read | "search power sequencing" / Search tab | `_r_search` (`:113-118`) → `RetrievalCoordinator.search` | `query` |
| `simulate_verification` | read (dry run) | "what if I verified rev A?" | `_r_simulate_verification` (`:66-72`) | `revision` |
| `record_run` | **write** | "record the thermal-cycle test as passed on rev B" / Actions form | `_w_record_run` (`:159-163`) → `RunsService.record_run` | `test`, `revision`, `result` |
| `invalidate_run` | **write** | "invalidate run run_alpha_010 because…" / Actions form | `_w_invalidate_run` (`:165-168`) → `RunsService.invalidate_run` | `run`, `reason` |
| `create_defect` | **write** | `log a major defect "Console drops characters" affects ALPHA-REQ-04` / Actions form | `_w_create_defect` (`:170-174`) → `DefectsService.create_defect` | `title`, `severity` |
| `update_defect_status` | **write** | "close defect ALPHA-DEF-01" | `_w_update_defect_status` (`:176-179`) → `DefectsService.update_status` | `defect`, `status` |
| `verify_revision` | **write** | "verify rev A" | `_w_verify_revision` (`:181-188`) → `VerificationService.verify_revision` | `revision` |

Slot validation rules actually enforced (`src/veribot/nlp/validation.py`):
- `result` must normalize to `PASS`/`FAIL`/`BLOCKED` via `_RESULT_WORDS` or an exact match (`:97-98,104-107`); anything else (e.g. "maybe") is rejected with `'maybe' is not a valid result...'` (seen verbatim in `evidence/transcripts/NEG1_invalid_and_incomplete_input.md:30`).
- `severity` must be `CRITICAL`/`MAJOR`/`MINOR` (`:108-109`).
- `status` must normalize to `OPEN`/`IN_PROGRESS`/`RESOLVED`/`CLOSED` via `_STATUS_WORDS` (`:99-101,110-112`).
- Entity values from the model are capped at `MAX_VALUE_LEN = 300` chars and any slot not in the fixed `SLOTS` list is silently dropped (`:11,63-64`).
- References (`revision`, `test`, `defect`, `run`, `requirement`, `project`) are resolved to current DB rows by `ContextResolver`, not trusted as IDs — except values already prefixed `@id:` (from a clarification choice or a structured form, `ID_PREFIX`, `resolution.py:17`).

### 2.3 Response shapes

The actual outcome enum is `OutcomeKind` (`src/veribot/domain/types.py:40-52`): `SUCCESS, BLOCKED, CONFIG_ERROR, REJECTED, FAILED, CLARIFICATION, PENDING_CONFIRMATION, MODEL_UNAVAILABLE, SIMULATION, EXPIRED, UNSUPPORTED`. Every chat/form turn returns a `ConversationResult` (`src/veribot/responses.py:17-26`):

```python
@dataclass
class ConversationResult:
    kind: OutcomeKind
    text: str
    options: list[dict] = []        # clarification choices
    pending_summary: str | None = None
    interpreter: str = ""           # "qwen" | "rules" | "structured" | ""
    simulated: bool = False         # produced via the rule-based stand-in
    data: dict = {}
    committed: bool = False         # True only after a successful COMMIT of a write
```

Internally, reads/writes against the executor return an `OperationResult` (`domain/types.py:189-194`: `kind`, `message`, `data`, `error_code`), which `responses.render_read`/`render_write` turn into the `ConversationResult.text` shown in the UI. Representative real examples, quoted from the recorded transcripts in `evidence/transcripts/` (generated by `scripts/generate_transcripts.py` against the real orchestrator, rule-based interpreter):

**BLOCKED** (`show_revision_status`) — `evidence/transcripts/UC1_gate_status_explained.md:8-20`:
> User: `is rev B verified in alpha board?`
> VeriBot `[BLOCKED · interpreted by stand-in]`
> "Revision B: the gate currently **blocks** verification (2/5 mandatory tests passing). Blockers: `TEST_BLOCKED` ALPHA-TC-02…, `TEST_FAILED` ALPHA-TC-04…, `NOT_EXECUTED` ALPHA-TC-05…, `DEFECT_BLOCKS` ALPHA-DEF-01…"

The underlying `OperationResult.data` for this (`_r_show_revision_status`, `executor.py:52-64`) looks like:
```json
{"revision": {"label": "B", "revision_id": "rev_alpha_b"}, "permitted": false, "configuration_error": false,
 "blockers": [{"code": "TEST_BLOCKED", "message": "ALPHA-TC-02: newest valid run run_alpha_007 is BLOCKED."}, "..."],
 "standings": [{"test": "ALPHA-TC-01", "status": "PASS"}, "..."],
 "passed": 2, "total": 5, "last_event": null, "event_count": 0}
```

**CLARIFICATION** (ambiguous entity, then invalid slot value) — `evidence/transcripts/UC2_record_run_with_clarification.md:8-16` and `evidence/transcripts/NEG1_invalid_and_incomplete_input.md:20-30`:
> "I found 2 test cases matching 'thermal-cycle'. Which one do you mean? 1. ALPHA-TC-03 – Thermal-cycle low temperature 2. ALPHA-TC-04 – Thermal-cycle high temperature"
> ... "'maybe' is not a valid result. What was the result: PASS, FAIL or BLOCKED?"

**UNSUPPORTED** (out-of-scope intent) — `evidence/transcripts/NEG1_invalid_and_incomplete_input.md:8-12`:
> User: `what's the weather today` → `[UNSUPPORTED · interpreted by stand-in]` "I can list projects, revisions, runs and defects, show a revision's verification status, search the records, record test runs, log defects and verify a revision. Which of those do you want?"

**PENDING_CONFIRMATION → SUCCESS** (write) — `evidence/transcripts/UC4_verify_success_and_blocked.md:8-20`:
> "The current evidence passes for Beta Board revision A... I'll record a **successful verification event**. **Confirm?** This confirmation expires in 10 minutes. Nothing has been changed yet." → (`confirm`) → `[SUCCESS]` "The verification event was recorded at 2026-12-10T07:43:18Z UTC."

**EXPIRED** — `evidence/transcripts/NEG2_expired_confirmation.md:8-22`: after the clock is advanced 601s past the pending action, `confirm` yields `[EXPIRED]` "That confirmation expired (10 minutes) or the session was reset. Nothing was changed - please make the request again." (checked against `cmd.expires_at` in `ToolExecutor.execute_write`, `executor.py:127-129`, and independently in `DialogueManager.confirm`, `dialogue/manager.py:45-47`).

**SIMULATION** (dry run, nothing recorded) — `evidence/transcripts/UC5_simulation_and_search.md:8-12`:
> User: `what if I verified rev A in beta board?` → `[SIMULATION · interpreted by stand-in]` "**SIMULATION - nothing was recorded.** If you verified revision A now, it would be **permitted**…" — produced by `_r_simulate_verification` (`executor.py:66-72`), which calls the *same* `VerificationService.current_decision` as a real verify but is in `READ_INTENTS`, so it never opens a write transaction.

**MODEL_UNAVAILABLE** (natural language refused, forms still work) — `evidence/transcripts/NEG3_model_unavailable_fallback.md:8-20`: with Qwen simulated-unavailable, chat input for `verify_revision` returns `[MODEL_UNAVAILABLE]` "Natural-language interpretation is unavailable right now (simulated outage for this transcript). Nothing was executed. You can retry later, or use the **structured forms**…", then the *same* intent submitted via the Actions tab (`handle_structured`) proceeds normally through `PENDING_CONFIRMATION` → `SUCCESS`. This demonstrates `Orchestrator._interpret_and_process` returning `MODEL_UNAVAILABLE` whenever `self.adapter is None` or `ModelUnavailable` is raised (`orchestrator.py:92-93,99-100`), while `handle_structured` never touches `self.adapter` at all.

**Idempotent replay** — if `confirm` is somehow invoked twice for the same `idempotency_key` (e.g. a retried request), `ToolExecutor.execute_write` finds the prior `tool_execution_log` row and returns the original outcome with `data["replayed"] = True` without re-executing (`executor.py:132-136`), surfaced in `render_write` as "(this request was already processed; nothing was repeated)" (`responses.py:94`).

### 2.4 Confirmation / pending-action lifecycle (write operations, as actually coded)

State lives only in Streamlit `session_state` via `ConversationContext` (`src/veribot/dialogue/state.py:38-63`) — `pending: PendingAction | None` and `clarification: PendingClarification | None` — and is **never persisted**; a server restart or `Reset session` button drops it (`ConversationContext.reset`, `:50-55`; "Lives in Streamlit session state; never restored after restart," module docstring `:1`).

1. **Propose** — `Orchestrator._prepare_write` (`orchestrator.py:126-141`) calls `DialogueManager.request_confirmation` (`dialogue/manager.py:28-35`), which builds a `PendingAction` (`dialogue/state.py:23-32`: `intent`, fully-resolved `args`, human `summary`, a fresh `idempotency_key` from `new_idempotency_key()` i.e. `idem_<uuid4hex>` (`:70-71`), `created_at`, `expires_at = created_at + TTL_SECONDS` (default 600s, `TTL_SECONDS = 600`, `:10`, overridable via `VERIBOT_CONFIRMATION_TTL_S`), and `session_id`). *A new pending write always replaces any older one* (`:33` comment), and any in-flight clarification is cleared (`:34`).
2. **Pre-check for `verify_revision` specifically** — before even offering confirmation, the orchestrator runs a read-only `current_decision` and, if the gate is blocked or misconfigured, skips confirmation entirely and returns the blocked/config-error explanation immediately (`orchestrator.py:127-135`) — "a blocked / misconfigured gate never reaches confirmation" (code comment).
3. **User confirms or cancels** — the UI renders `_pending_controls` (`ui/app.py:47-54`) with ✅/✖ buttons (chat and Actions tabs both call the same `rt.orchestrator.confirm`/`cancel`); in chat, typing `confirm`/`yes`/`ok`/etc. (regex `_CONFIRM`, `orchestrator.py:21`) or `cancel`/`no`/etc. (`_CANCEL`, `:22`) is also recognized by `Orchestrator._route` (`:76-80`).
4. **Confirm path** — `Orchestrator.confirm` (`:49-68`): `DialogueManager.confirm` (`dialogue/manager.py:37-49`) returns `"none"` (nothing pending → `REJECTED`), `"expired"` (→ `EXPIRED`, pending cleared), or `"ok"` with a `ConfirmedCommand`. On `"ok"`, the orchestrator **revalidates** references via `ContextResolver.revalidate` (`resolution.py:255-276`) — re-checking that the revision/test/defect/run still exist, since time has passed since resolution — and if that fails, discards the pending action and reports "Nothing was changed." without executing (`orchestrator.py:57-59`). Only then does `ToolExecutor.execute_write` run.
5. **Execute** — `ToolExecutor.execute_write` (`executor.py:121-148`) re-checks `confirmed`, re-checks expiry against the clock a *second* time (`:126-129`), then opens `self.s.db.unit_of_work(write=True)`: checks the idempotency key against `tool_execution_log`, dispatches to `_w_<intent>`, and writes the exec-log row inside the **same transaction**, so "reported as success only after COMMIT" (module docstring, `:3-4`).
6. **Clear** — on any outcome except a retryable `BUSY` failure, `ctx.pending` is cleared (`orchestrator.py:62-63`); a `BUSY` failure leaves the pending action (and its idempotency key) intact so the same confirm can be retried safely (`:65-66`, "You can confirm again to retry.").
7. **Discard-on-supersede** — if a *new* unrelated request arrives while something is pending, the old pending action is silently dropped and the response is prefixed "_Your earlier pending action was discarded (nothing was changed)._" (`orchestrator.py:87-88`), reproduced verbatim in `evidence/transcripts/NEG1_invalid_and_incomplete_input.md:44-46`.

The whole lifecycle — propose → (discard-on-supersede |) confirm-with-revalidate → execute-in-one-transaction-with-idempotency → clear, or expire — is exercised end to end in `evidence/transcripts/UC2`, `UC3`, `UC4`, `NEG1`, and `NEG2`.

---

## 3. Subsystem Interactions

VeriBot has **no external network services**. `docs/D1_Requirements/Requirements.md:50-62` lists "Out of scope for Phase I" items including *"Integrations with real external trackers such as GitHub Issues or Jira; any such action is simulated and labelled as simulated"* and *"Controlling lab instruments or running tests automatically"* — there is no requirement for VeriBot to call any outbound service. A repo-wide grep for outbound HTTP/socket clients (`requests`, `urllib`, `socket`, `httpx`, `aiohttp`, `urlopen`) across `src/`, `app.py` and `scripts/` returned **zero matches**. The only network-shaped operations in the codebase are the Hugging Face model loads performed by the `transformers`/`sentence-transformers` libraries themselves — `AutoTokenizer.from_pretrained` / `AutoModelForCausalLM.from_pretrained` in `src/veribot/llm/qwen.py:45-47` (Qwen2.5-3B-Instruct) and the embedding model load inside `src/veribot/retrieval/dense.py`'s `SentenceTransformerEncoder`. VeriBot's own code never issues an HTTP request; everything below is interaction between **internal, in-process subsystems**: `repositories/` (SQLite), `llm/` (Qwen or rule-based interpreter), `retrieval/` (FTS5 + dense + RRF), and the deterministic `services/` core.

A structural finding worth noting up front: the deterministic write path (`catalog.py`, `defects.py`, `runs.py`, `verification.py`) **never calls `llm/` or `retrieval/` directly**. Those services only ever reach into `repositories/` (via `uow.*` repo objects) and into `services/indexing.py` (itself just a thin wrapper over the `search` repository). `retrieval/coordinator.py` is a separate, read-mostly consumer that later reads the `search_doc` / `search_fts` / `search_embedding` tables that `indexing.py` populated — the business-logic core has zero compile-time or runtime dependency on the LLM or on ranking code.

### `src/veribot/domain/types.py` — the shared vocabulary / contract
Defines the frozen dataclasses and `str` enums (`RunResult`, `Validity`, `Severity`, `DefectStatus`, `OutcomeKind`, `Project`, `Revision`, `Requirement`, `TestCase`, `TestRun`, `Defect`, `RequirementTestLink`, `VerificationEvent`, `VerificationEvidence`, `Blocker`, `TestStanding`, `VerificationDecision`, `VerificationResult`, `OperationResult`, `IntentProposal`, `EntityProposal`) plus the intent allowlists `READ_INTENTS` / `WRITE_INTENTS` / `SUPPORTED_INTENTS` (`domain/types.py:198-203`). It calls no other subsystem — its own docstring (`domain/types.py:1-5`) states *"No SQL, Streamlit or Transformers imports are allowed in this package (checked by tests/test_architecture.py, evidence R-ARCH-01)"*. This module **is** the trust boundary's vocabulary: any value crossing from `llm/` into `services/` must first be coerced into one of these enums/dataclasses (e.g. `Severity(str(severity).upper())`), and the enum constructor itself rejects anything outside the fixed value set by raising `ValueError`.

### `src/veribot/common.py` — clock / id helpers
`Clock` (a `Callable[[], str]`), `utc_now()`, `new_id(prefix)` (uuid4-based opaque ids), `parse_ts()` (`common.py:1-21`). No subsystem calls at all — pure functions injected into every service's `__init__` (e.g. `CatalogService(db, clock)`), so time and identity generation are swappable/testable without touching the DB or the model.

### `src/veribot/services/catalog.py` — projects / revisions / requirements / tests / links
Creates/lists `Project`, `Revision`, `Requirement`, `TestCase`, and the `requirement_test` link. Every write method validates non-empty strings with the local `_need()` helper (`catalog.py:11-15`) **before** constructing the domain dataclass, then opens `self.db.unit_of_work()` and checks parent existence explicitly, e.g. `if not uow.projects.get(project_id): raise NotFound(...)` (`catalog.py:33-35, 44-46, 55-57`) before inserting a child row. Subsystems touched: only `repositories/` (`uow.projects/revisions/requirements/tests/links`, all typed repo methods — no SQL appears in this file) and, in the same transaction, `services/indexing.py` (`catalog.py:36,47,58`) to keep the search index in step. `link_requirement_test` deliberately does **no** pre-check of its own — the comment at `catalog.py:63` ("Composite FKs reject a link whose requirement or test is from another project") shows the trust boundary is pushed down to the database's composite foreign keys here, with `db.py`'s `_translate()` turning the resulting `sqlite3.IntegrityError` into `IntegrityRejected`.

### `src/veribot/services/defects.py` — defect lifecycle
`create_defect` validates the title is non-empty and coerces `severity`/`status` into the `Severity`/`DefectStatus` enums inside a `try/except ValueError → ValidationRejected` (`defects.py:19-26`) — invalid free-text severities/statuses never reach the DB. It then generates the next `DEF-NNN` key by scanning existing keys in Python (`defects.py:30-40`) and calls `uow.defects.add(d, ...)` with the comment *"composite FK rejects cross-project requirements"* (`defects.py:43`) — again pushing final cross-project consistency to the DB's composite FKs on `defect_requirement`. `update_status` re-validates the status enum the same way before calling `uow.defects.set_status`. Subsystems touched: only `repositories/` (`uow.defects.*`) and `services/indexing.py` (`defects.py:44,57`) in the same transaction — no `llm/` or `retrieval/` dependency.

### `src/veribot/services/indexing.py` — search-document builder
Pure text-shaping functions (`index_requirement`, `index_test`, `index_defect`, `index_revision`) that concatenate a record's key/title/description and call `uow.search.upsert_doc(...)` (`indexing.py:15-29`). It opens **no transaction of its own** — it is always invoked from inside a caller's `uow` (catalog/defects/retrieval-coordinator), which is exactly how the module docstring describes the boundary: *"FTS5 rows are written in the SAME transaction as the source change"* (`indexing.py:1-4`). It performs no validation itself; it trusts that the `Requirement`/`TestCase`/`Defect`/`Revision` objects it receives were already validated and committed by their owning service.

### `src/veribot/services/runs.py` — test-run recording (append-only)
`record_run` validates `RunResult` and the UTC timestamp format via `parse_ts` (`runs.py:16-24`) **before** touching the database, then loads the test and revision via `uow.tests.get` / `uow.revisions.get` and performs an **application-level** project-consistency check — `if test.project_id != rev.project_id: raise ValidationRejected(...)` (`runs.py:32-33`) — that duplicates (with a friendlier message) what the DB's composite FKs on `test_run` would otherwise enforce only as a generic integrity error. `invalidate_run` requires a non-empty `reason` (`runs.py:39-41`) and rejects a double-invalidate itself (`runs.py:46-47`) in Python, with the database trigger `trg_run_invalid_is_final` (`schema.sql:155-157`) standing as the final, un-bypassable backstop even for callers that skip the service layer. Subsystems touched: `repositories/` only (`uow.tests`, `uow.revisions`, `uow.runs`) — no `llm/`/`retrieval/`.

### `src/veribot/services/verification.py` — the verification gate (the key trust boundary)
`evaluate_verification(ev: VerificationEvidence)` (`verification.py:22`) is explicitly documented as *"Pure function: immutable evidence in, decision out. No SQL, no clock, no model"* (`verification.py:22-23`) — its signature takes only the frozen `VerificationEvidence` dataclass and returns a frozen `VerificationDecision`; there is no `uow`/`conn` parameter anywhere in it, so it is **structurally incapable** of touching `repositories/`, `llm/`, or `retrieval/`. The only function in this module that crosses into `repositories/` is `load_evidence(uow, revision_id)` (`verification.py:71-78`), and it does so exclusively through typed repo methods (`uow.revisions.get`, `uow.links.list`, `uow.tests.list`, `uow.requirements.list`, `uow.runs.list_for_revision`, `uow.defects.list`) — there is no raw SQL in this file (SQL is confined to `sqlite_repos.py`, whose own docstring says *"This is the ONLY module family that contains SQL"*, `sqlite_repos.py:1`). `VerificationService.verify_revision` (`verification.py:90-106`) is the transactional wrapper: it opens `self.db.scope(uow)` (BEGIN IMMEDIATE semantics), calls `load_evidence` + `evaluate_verification` under that writer lock, and only inserts the `verification_event` row if `decision.permitted` — the docstring states *"The writer lock is held from the first read to COMMIT, so no other writer can change runs or defects between evaluation and event insertion"* (`verification.py:93-95`), making the gate evaluation and the audit-event commit atomic with respect to concurrent writers. `current_decision` is a read-only variant that never writes an event, used for "what's my status" queries and the explicit `simulate_verification` read intent.

### `src/veribot/bootstrap.py` — composition root
Wires `Settings → Database → Services.create → (optional) SentenceTransformerEncoder → RetrievalCoordinator → build_adapter(qwen|rules|off) → Orchestrator` (`bootstrap.py:39-53`). `build_adapter` (`bootstrap.py:30-36`) is the single place deciding whether the `llm/` subsystem is `QwenAdapter` (a real model, GPU + Hugging Face weights dependency), `RuleBasedInterpreter` (deterministic, no model), or `None`. If an unrecognised interpreter string is passed, it defaults to `"qwen"` rather than silently degrading to rules (`bootstrap.py:40-42`), so a missing/unavailable model surfaces as `ModelUnavailable` instead of being masked. `build_runtime` calls `db.initialise()` then seeds from JSON only if `services.catalog.list_projects()` is empty (`bootstrap.py:46-47`) — the one place bootstrap crosses into `catalog`/`seed.py` directly.

### `src/veribot/importer.py` — CSV ingestion (offline tool, `scripts/import_csv.py`)
Its docstring states the governing boundary directly: *"Everything goes through the normal services, so project-consistency and validation rules apply exactly as for chat/form input"* (`importer.py:9-11`). It validates CSV shape (required `key`/`title` columns, `mandatory` vocabulary `yes/no/true/false/1/0/...`) in plain Python (`importer.py:50-51,55-56,61-65`) and then calls only `services.catalog.*` methods — it has no SQL and no separate "import subsystem"; any row that passes its own shape checks still has to pass `catalog.py`'s `_need()` validation and the DB's composite FKs.

### `src/veribot/seed.py` — synthetic/demo dataset loader
Same pattern as the importer: `seed_from_json` reads a JSON document and calls only `services.catalog` / `services.runs` / `services.defects` methods (`seed.py:31-49`), relying on the exact same validation and composite-FK checks as any chat-driven write. It is explicitly idempotent at the **service-call** level, not by catching a DB error: it checks `if any(x.project_id == p["project_id"] for x in services.catalog.list_projects()): return {"skipped": 1}` (`seed.py:29-30`) before issuing any writes, so re-running the seed on an already-seeded project never reaches the database at all.

### Supporting boundary (for context): `llm/qwen.py` and `tools/executor.py`
Although not one of the five `services/` modules, `llm/qwen.py`'s docstring makes the model's isolation explicit: *"The model never receives a database handle — only a short context summary"* (`qwen.py:5-6`), and a failed load/timeout/inference becomes `ModelUnavailable` (`qwen.py:49-52,73-74`) rather than propagating a raw exception into the orchestrator. The adapter's `propose()` returns **raw text** — it is not trusted as a command. `tools/executor.py` is where the model's (or rule interpreter's) proposed intent is actually allowed to touch `services/`/`repositories/`: reads are checked against `ALLOWED_READS = frozenset(READ_INTENTS)` before dispatch (`executor.py:20,28-30`), and writes additionally require a `ConfirmedCommand` that is checked for `cmd.confirmed`, not expired (`parse_ts(self.clock()) >= parse_ts(cmd.expires_at)`), and de-duplicated via an idempotency key stored in `tool_execution_log`, all **inside the same transaction** as the actual change (`executor.py:121-140`) — so a write is reported as `SUCCESS` only after `COMMIT` (`executor.py:140`). This is the concrete point where "model output" (untrusted) becomes "allowlisted, confirmed, typed command" (trusted) before it is allowed to reach `services/verification.py`, `services/runs.py`, etc.

---

## 4. Database Schema Analysis

`src/veribot/repositories/schema.sql` defines **13 ordinary tables + 1 FTS5 virtual table (14 `CREATE TABLE`/`CREATE VIRTUAL TABLE` statements total)**, 1 secondary index, and 5 triggers enforcing append-only/immutability rules. Table list, in file order: `project`, `revision`, `requirement`, `test_case`, `requirement_test`, `test_run`, `defect`, `defect_requirement`, `verification_event`, `conversation_session`, `tool_execution_log`, `search_doc`, `search_fts` (virtual), `search_embedding`.

### Connection setup — `src/veribot/repositories/db.py`
- `conn.execute("PRAGMA foreign_keys = ON")` is issued on **every** connection (`db.py:45`), with the comment "every connection (D2 data model)" — this is what makes composite FKs actually enforced (SQLite disables FK enforcement by default).
- `PRAGMA journal_mode = WAL` is set only for file-backed databases, skipped for `:memory:` (`db.py:46-47`).
- Writes open with `BEGIN IMMEDIATE` (reserves the writer lock up front); reads open with a plain `BEGIN` (`db.py:59-68`, dispatched by `unit_of_work(write=True/False)` and the `read()`/`scope()` helpers at `db.py:83-93`). Commit happens on clean exit, rollback on any exception, and `_translate()` (`db.py:15-29`) maps `sqlite3.OperationalError` "locked"/"busy" → `RepositoryBusy`, `IntegrityError` containing "foreign key"/"unique"/"check constraint" → typed `IntegrityRejected` messages, and the trigger `RAISE(ABORT, ...)` text patterns ("append-only", "immutable", "cannot be made valid") → `IntegrityRejected` as well.

### Per-table columns (exactly as implemented)

**`project`** (`schema.sql:6-11`)
| column | type | constraints |
|---|---|---|
| `project_id` | TEXT | PRIMARY KEY |
| `name` | TEXT | NOT NULL, `CHECK (length(trim(name)) > 0)` |
| `description` | TEXT | NOT NULL DEFAULT '' |
| `created_at` | TEXT | NOT NULL |

**`revision`** (`schema.sql:13-21`)
| column | type | constraints |
|---|---|---|
| `revision_id` | TEXT | PRIMARY KEY |
| `project_id` | TEXT | NOT NULL REFERENCES `project(project_id)` |
| `label` | TEXT | NOT NULL, `CHECK (length(trim(label)) > 0)` |
| `description` | TEXT | NOT NULL DEFAULT '' |
| `created_at` | TEXT | NOT NULL |
Uniqueness: `UNIQUE (project_id, label)` and `UNIQUE (revision_id, project_id)` — the second is the "FK target" tuple that lets children enforce project-scoping (see below).

**`requirement`** (`schema.sql:23-32`) — same shape as `revision`: `requirement_id` PK, `project_id` FK→`project`, `req_key`/`title` NOT NULL + non-blank CHECK, `description` default `''`, `created_at`, `UNIQUE (project_id, req_key)`, `UNIQUE (requirement_id, project_id)`.

**`test_case`** (`schema.sql:34-43`) — identical shape: `test_case_id` PK, `project_id` FK→`project`, `test_key`/`title` NOT NULL + non-blank CHECK, `UNIQUE (project_id, test_key)`, `UNIQUE (test_case_id, project_id)`.

**`requirement_test`** (`schema.sql:46-54`, the mandatory-coverage link table)
| column | type | constraints |
|---|---|---|
| `requirement_id` | TEXT | NOT NULL, part of PK |
| `test_case_id` | TEXT | NOT NULL, part of PK |
| `project_id` | TEXT | NOT NULL |
| `is_mandatory` | INTEGER | NOT NULL, `CHECK (is_mandatory IN (0,1))` |
`PRIMARY KEY (requirement_id, test_case_id)` (composite). Two composite FKs: `FOREIGN KEY (requirement_id, project_id) REFERENCES requirement(requirement_id, project_id)` and `FOREIGN KEY (test_case_id, project_id) REFERENCES test_case(test_case_id, project_id)` — this is the mechanism that rejects a link whose requirement and test belong to different projects, exactly as `catalog.py:63` relies on. The code comment above it states: *"A test is mandatory only through a mandatory link (no independent flag on test_case)"* (`schema.sql:45`).

**`test_run`** (`schema.sql:56-70`)
| column | type | constraints |
|---|---|---|
| `test_run_id` | TEXT | PRIMARY KEY |
| `project_id` | TEXT | NOT NULL |
| `test_case_id` | TEXT | NOT NULL |
| `revision_id` | TEXT | NOT NULL |
| `result` | TEXT | NOT NULL, `CHECK (result IN ('PASS','FAIL','BLOCKED'))` |
| `validity` | TEXT | NOT NULL DEFAULT 'VALID', `CHECK (validity IN ('VALID','INVALID'))` |
| `executed_at` | TEXT | NOT NULL, `CHECK (executed_at GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z')` |
| `summary` | TEXT | NOT NULL DEFAULT '' |
| `evidence_ref` | TEXT | NOT NULL DEFAULT '' |
| `invalid_reason` | TEXT | NOT NULL DEFAULT '' |
Composite FKs: `FOREIGN KEY (test_case_id, project_id) REFERENCES test_case(...)`, `FOREIGN KEY (revision_id, project_id) REFERENCES revision(...)`. Index: `CREATE INDEX IF NOT EXISTS ix_run_rev_test ON test_run(revision_id, test_case_id, validity, executed_at)` (`schema.sql:70`) — exactly the shape needed to look up "runs for this test in this revision by validity/time". There is **no PK on `(test_case_id, project_id)` or `(revision_id, project_id)` here** — `test_run` is append-only child history, not itself an FK target for anything.

**`defect`** (`schema.sql:72-84`) — `defect_id` PK, `project_id` FK→`project`, `defect_key`/`title` NOT NULL + non-blank CHECK, `severity` `CHECK (severity IN ('CRITICAL','MAJOR','MINOR'))`, `status` `CHECK (status IN ('OPEN','IN_PROGRESS','RESOLVED','CLOSED'))`, `created_at`/`updated_at`, `UNIQUE (project_id, defect_key)`, `UNIQUE (defect_id, project_id)`.

**`defect_requirement`** (`schema.sql:86-93`) — link table, `PRIMARY KEY (defect_id, requirement_id)`, composite FKs `FOREIGN KEY (defect_id, project_id) REFERENCES defect(...)` and `FOREIGN KEY (requirement_id, project_id) REFERENCES requirement(...)` — same project-scoping pattern as `requirement_test`.

**`verification_event`** (`schema.sql:96-104`) — `event_id` PK, `project_id`/`revision_id` NOT NULL, `occurred_at`/`summary` NOT NULL, `actor` default `''`, composite FK `FOREIGN KEY (revision_id, project_id) REFERENCES revision(...)`. Comment: *"Immutable audit of SUCCESSFUL verifications. It is history, not current status"* (`schema.sql:95`).

**`conversation_session`** (`schema.sql:106-109`) — `session_id` PK, `created_at` NOT NULL. **No FK to anything** — a standalone table.

**`tool_execution_log`** (`schema.sql:112-122`) — `idempotency_key` PK, `session_id` NOT NULL DEFAULT `''` (note: **not** an FK to `conversation_session.session_id` — the relationship is not relationally enforced), `operation`, `target` DEFAULT `''`, `outcome`, `error_code` DEFAULT `''`, `message` DEFAULT `''`, `result_json` DEFAULT `'{}'`, `created_at`. Comment: *"Idempotency record + execution audit. No secrets, no prompt text"* (`schema.sql:111`).

**`search_doc`** (`schema.sql:125-132`) — `source_type`, `source_id`, `project_id`, `text`, `text_hash`, `PRIMARY KEY (source_type, source_id)`. No FK to `project` or to the source tables (`requirement`/`test_case`/`defect`/`revision`) — consistency between `search_doc` and its source record is maintained entirely in application code (`services/indexing.py` + `retrieval/coordinator.py:rebuild_index`), not by the schema.

**`search_fts`** (`schema.sql:133-136`) — `CREATE VIRTUAL TABLE ... USING fts5(text, source_type UNINDEXED, source_id UNINDEXED, project_id UNINDEXED, tokenize = 'porter unicode61')`. An FTS5 virtual table has no declared PK/FK at all; it is kept in sync with `search_doc` purely by `SearchRepo.upsert_doc`/`delete_doc` issuing matching `INSERT`/`DELETE` pairs in Python (`sqlite_repos.py:221-240`) in the same transaction.

**`search_embedding`** (`schema.sql:137-145`) — `source_type`, `source_id`, `model`, `dim`, `text_hash`, `vector` BLOB NOT NULL, `PRIMARY KEY (source_type, source_id, model)` (composite — one row per document **per embedding model**, allowing multiple models' vectors to coexist). No FK to `search_doc`; `SearchRepo.embeddings()` joins to `search_doc` at query time on `(source_type, source_id, text_hash)` to only return embeddings whose text hash still matches the current document (`sqlite_repos.py:266-274`) — staleness is detected by hash comparison, not by a foreign key.

### Append-only / immutability triggers (`schema.sql:148-163`)
- `trg_run_no_delete` — `BEFORE DELETE ON test_run`, aborts with *"test_run is append-only: runs cannot be deleted"*.
- `trg_run_immutable` — `BEFORE UPDATE OF test_run_id, project_id, test_case_id, revision_id, result, executed_at ON test_run`, aborts with *"test_run result/identity is immutable; invalidate instead"*.
- `trg_run_invalid_is_final` — `BEFORE UPDATE OF validity ON test_run WHEN OLD.validity = 'INVALID' AND NEW.validity <> 'INVALID'`, aborts with *"an invalidated run cannot be made valid again"*.
- `trg_event_no_update` / `trg_event_no_delete` — make `verification_event` fully immutable (no UPDATE, no DELETE).

### Repository query patterns of note — `src/veribot/repositories/sqlite_repos.py`
- `RunRepo._SELECT = "SELECT rowid AS seq, * FROM test_run"` (`sqlite_repos.py:114`) exposes SQLite's `rowid` as the `seq` field used for the documented deterministic tie-break ("ties are broken by insertion sequence", `verification.py:8`).
- **Correction to a common assumption**: there is **no SQL query** in `sqlite_repos.py` that computes "the newest valid run per test/revision." `RunRepo.list_for_revision`/`list_for_test` (`sqlite_repos.py:128-139`) only do `SELECT ... WHERE revision_id=? ORDER BY executed_at, rowid` — they return **all** runs (any validity) for the revision/test. The actual "newest VALID run" selection is done in **pure Python** inside `services/verification.py`'s `evaluate_verification`: it filters `valid = [r for r in ev.runs if ... r.validity is Validity.VALID]` and then `newest = max(valid, key=lambda r: (r.executed_at, r.seq))` (`verification.py:41-47`). The gate logic deliberately keeps this out of SQL so it stays a pure, unit-testable function with no database dependency.
- `SearchRepo.fts_query` (`sqlite_repos.py:250-260`) is the one place with an actual ranking query: `SELECT source_type, source_id, bm25(search_fts) AS score FROM search_fts WHERE search_fts MATCH ? [AND project_id = ?] ORDER BY score, source_id LIMIT ?` — note SQLite's `bm25()` is lower-is-better, so ascending order is correct-best-first (comment at `sqlite_repos.py:251`).

### ER diagram — reconstructed from the real schema

```mermaid
erDiagram
    PROJECT ||--o{ REVISION : has
    PROJECT ||--o{ REQUIREMENT : defines
    PROJECT ||--o{ TEST_CASE : owns
    PROJECT ||--o{ DEFECT : tracks
    REVISION ||--o{ TEST_RUN : "tested in"
    TEST_CASE ||--o{ TEST_RUN : "executed as"
    REVISION ||--o{ VERIFICATION_EVENT : records
    REQUIREMENT ||--o{ REQUIREMENT_TEST : maps
    TEST_CASE ||--o{ REQUIREMENT_TEST : "covered by"
    DEFECT ||--o{ DEFECT_REQUIREMENT : affects
    REQUIREMENT ||--o{ DEFECT_REQUIREMENT : "affected by"

    PROJECT {
        TEXT project_id PK
        TEXT name
        TEXT description
        TEXT created_at
    }
    REVISION {
        TEXT revision_id PK
        TEXT project_id FK
        TEXT label
        TEXT description
        TEXT created_at
    }
    REQUIREMENT {
        TEXT requirement_id PK
        TEXT project_id FK
        TEXT req_key
        TEXT title
        TEXT description
        TEXT created_at
    }
    TEST_CASE {
        TEXT test_case_id PK
        TEXT project_id FK
        TEXT test_key
        TEXT title
        TEXT description
        TEXT created_at
    }
    REQUIREMENT_TEST {
        TEXT requirement_id PK_FK
        TEXT test_case_id PK_FK
        TEXT project_id FK
        INTEGER is_mandatory
    }
    TEST_RUN {
        TEXT test_run_id PK
        TEXT project_id FK
        TEXT test_case_id FK
        TEXT revision_id FK
        TEXT result
        TEXT validity
        TEXT executed_at
        TEXT summary
        TEXT evidence_ref
        TEXT invalid_reason
    }
    DEFECT {
        TEXT defect_id PK
        TEXT project_id FK
        TEXT defect_key
        TEXT title
        TEXT description
        TEXT severity
        TEXT status
        TEXT created_at
        TEXT updated_at
    }
    DEFECT_REQUIREMENT {
        TEXT defect_id PK_FK
        TEXT requirement_id PK_FK
        TEXT project_id FK
    }
    VERIFICATION_EVENT {
        TEXT event_id PK
        TEXT project_id FK
        TEXT revision_id FK
        TEXT occurred_at
        TEXT summary
        TEXT actor
    }
    CONVERSATION_SESSION {
        TEXT session_id PK
        TEXT created_at
    }
    TOOL_EXECUTION_LOG {
        TEXT idempotency_key PK
        TEXT session_id
        TEXT operation
        TEXT target
        TEXT outcome
        TEXT error_code
        TEXT message
        TEXT result_json
        TEXT created_at
    }
    SEARCH_DOC {
        TEXT source_type PK
        TEXT source_id PK
        TEXT project_id
        TEXT text
        TEXT text_hash
    }
    SEARCH_EMBEDDING {
        TEXT source_type PK
        TEXT source_id PK
        TEXT model PK
        INTEGER dim
        TEXT text_hash
        BLOB vector
    }
```

Not shown as a relationship edge above: the FTS5 virtual table `search_fts` (no PK/FK of its own — kept in sync with `search_doc` by application code), and the fact that `conversation_session` and `tool_execution_log` have **no FK relationship to `project` or to each other** in the schema at all (their linkage, e.g. `tool_execution_log.session_id`, is informational text, not an enforced foreign key).

### Reconciliation with `docs/diagrams/er_diagram.mmd`
The existing diagram (`docs/diagrams/er_diagram.mmd:1-12`) covers only 9 entities — `PROJECT`, `REVISION`, `REQUIREMENT`, `TEST_CASE`, `DEFECT`, `TEST_RUN`, `REQUIREMENT_TEST`, `DEFECT_REQUIREMENT`, `VERIFICATION_EVENT` — and carries **no column/attribute blocks at all**, only relationship lines. Checked against the real `schema.sql`, its 9 entities and the cardinalities/labels it uses (`has`, `defines`, `owns`, `tracks`, `tested_by`, `executed_as`, `maps`, `covered_by`, `affects`, `affected`, `records`) are all consistent with the implemented composite FKs — no relationship in the diagram is wrong. However, it is **stale/incomplete**: it omits 5 of the 14 real tables — `conversation_session`, `tool_execution_log`, `search_doc`, `search_fts` (virtual), and `search_embedding` — all of which exist in the shipped schema and are actively used by `tools/executor.py` (idempotency/audit log) and `retrieval/coordinator.py` (search index). It also predates the `search_doc`/`search_fts`/`search_embedding` retrieval layer entirely, so a reader relying only on the diagram would not know VeriBot's hybrid retrieval persists any state in SQLite. The per-table column listing and the corrected Mermaid diagram above fold these 5 tables back in.

---

## 5. Sequence Diagrams (PlantUML)

All four diagrams below are traced directly from `src/veribot/orchestrator.py`, `src/veribot/dialogue/manager.py`, `src/veribot/dialogue/resolution.py`, `src/veribot/tools/executor.py`, `src/veribot/services/verification.py`, `src/veribot/repositories/db.py`, `src/veribot/repositories/sqlite_repos.py`, and cross-checked word-for-word against `evidence/transcripts/UC4_verify_success_and_blocked.md` and `evidence/transcripts/NEG3_model_unavailable_fallback.md`. Participant names are the real module/class names found in the source (`Orchestrator`, `DialogueManager`, `ContextResolver`, `ToolExecutor`, `VerificationService`, `Database`/`UnitOfWork`, `QwenAdapter`, `RuleBasedInterpreter`), not invented actors.

### 5.1 Verification request that PASSES

Grounded in: `src/veribot/orchestrator.py:126-141` (`_prepare_write`, `_summary`), `src/veribot/dialogue/manager.py:28-49` (`request_confirmation`, `confirm`), `src/veribot/tools/executor.py:121-148,181-188` (`execute_write`, `_w_verify_revision`), `src/veribot/services/verification.py:90-106` (`verify_revision`), `src/veribot/repositories/db.py:58-81` (`unit_of_work`, `BEGIN IMMEDIATE`/`COMMIT`). Wording matches `evidence/transcripts/UC4_verify_success_and_blocked.md:8-20` ("verify rev A in beta board" → PENDING_CONFIRMATION → confirm → SUCCESS).

```plantuml
@startuml
title UC4 (pass path) - grounded in orchestrator.py, dialogue/manager.py, tools/executor.py, services/verification.py, repositories/db.py

actor User
participant "Orchestrator" as ORCH
participant "ContextResolver" as RES
participant "DialogueManager" as DLG
participant "ToolExecutor" as EXEC
participant "VerificationService" as VSVC
participant "Database / UnitOfWork" as DB

User -> ORCH : handle_message(ctx, "verify rev A in beta board")
ORCH -> ORCH : _interpret_and_process() / classify_intent() + extract_entities()
ORCH -> RES : apply_defaults() + resolve(proposal, ctx)
RES --> ORCH : ResolvedCommand("verify_revision", {revision_id}, labels)
ORCH -> VSVC : current_decision(revision_id)  "// pre-check in _prepare_write"
VSVC -> DB : read()  "// plain BEGIN"
DB --> VSVC : VerificationEvidence
VSVC --> ORCH : VerificationDecision(permitted=True, configuration_error=False)
note right of ORCH
  d.configuration_error is False and d.permitted is True,
  so _prepare_write (orchestrator.py:126-141) proceeds
  to confirmation instead of short-circuiting.
end note
ORCH -> ORCH : _summary(cmd) ->\n"The current evidence passes for Beta Board revision A: ...\nI'll record a **successful verification event**."
ORCH -> DLG : request_confirmation(ctx, cmd, summary, source)
DLG --> ORCH : PendingAction(idempotency_key, expires_at=+600s)
ORCH --> User : ConversationResult(PENDING_CONFIRMATION,\n"... Confirm? This confirmation expires in 10 minutes.\nNothing has been changed yet.")

User -> ORCH : handle_message(ctx, "confirm")
ORCH -> DLG : confirm(ctx)
DLG --> ORCH : ("ok", ConfirmedCommand)
ORCH -> RES : revalidate(intent, args)
RES --> ORCH : None  "// reference still exists"
ORCH -> EXEC : execute_write(ConfirmedCommand)
EXEC -> DB : unit_of_work(write=True)  "// BEGIN IMMEDIATE (db.py:68)"
EXEC -> DB : uow.exec_log.get(idempotency_key)  "// miss: no prior outcome"
EXEC -> VSVC : verify_revision(revision_id, actor=session_id, uow=uow)
VSVC -> DB : load_evidence(uow, revision_id)  "// same transaction, same lock"
VSVC -> VSVC : evaluate_verification(evidence)  "// pure function"
VSVC -> DB : uow.events.add(VerificationEvent)
VSVC --> EXEC : VerificationResult(decision, event, SUCCESS)
EXEC -> DB : uow.exec_log.put(key, ..., "SUCCESS", ...)
DB -> DB : COMMIT  "// db.py:73, only on clean exit"
EXEC --> ORCH : OperationResult(SUCCESS, "Verification event recorded.", {event_id, occurred_at})
ORCH --> User : ConversationResult(SUCCESS,\n"The verification event was recorded at 2026-12-10T07:43:18Z UTC.")
@enduml
```

### 5.2 Verification request that is BLOCKED by open defects / incomplete tests

Grounded in: `src/veribot/orchestrator.py:126-135` (the pre-check short-circuit: `if d.configuration_error or not d.permitted`), `src/veribot/services/verification.py:22-68` (`evaluate_verification` gate rules G1-G3), `src/veribot/tools/executor.py:52-64` (`_r_show_revision_status`), `src/veribot/responses.py:75-89` (`render_gate`). Wording and blocker codes (`TEST_BLOCKED`, `TEST_FAILED`, `NOT_EXECUTED`, `DEFECT_BLOCKS`) match `evidence/transcripts/UC4_verify_success_and_blocked.md:28-42` ("verify rev B in alpha board" → BLOCKED). Note the key divergence from a naive design: **no confirmation is ever offered** for a blocked revision — the gate evaluation happens before `DialogueManager.request_confirmation` is reached at all.

```plantuml
@startuml
title UC4 (blocked path) - grounded in orchestrator.py _prepare_write pre-check, services/verification.py gate rules

actor User
participant "Orchestrator" as ORCH
participant "ContextResolver" as RES
participant "VerificationService" as VSVC
participant "ToolExecutor" as EXEC
participant "Database / UnitOfWork" as DB

User -> ORCH : handle_message(ctx, "verify rev B in alpha board")
ORCH -> RES : resolve(proposal, ctx)
RES --> ORCH : ResolvedCommand("verify_revision", {revision_id=B})
ORCH -> VSVC : current_decision(revision_id)  "// read-only pre-check, orchestrator.py:129"
VSVC -> DB : read()  "// plain BEGIN, no lock held after"
VSVC -> VSVC : evaluate_verification(evidence)
note right of VSVC
  G2 TEST_BLOCKED: ALPHA-TC-02 newest valid run BLOCKED
  G2 TEST_FAILED:  ALPHA-TC-04 newest valid run FAILED
  G1 NOT_EXECUTED: ALPHA-TC-05 has no valid run
  G3 DEFECT_BLOCKS: ALPHA-DEF-01 (MAJOR, OPEN) linked to ALPHA-REQ-03
end note
VSVC --> ORCH : VerificationDecision(permitted=False, configuration_error=False, blockers=[...])
alt d.configuration_error or not d.permitted (orchestrator.py:130)
  ORCH -> EXEC : execute_read("show_revision_status", args)
  EXEC --> ORCH : OperationResult(BLOCKED, ..., {blockers, standings, passed=2, total=5})
  ORCH -> ORCH : render_gate(data, res)  "// responses.py:75-89"
  ORCH --> User : ConversationResult(BLOCKED,\n"I can't verify this revision. No verification event was recorded.\n\nRevision B: the gate currently blocks verification (2/5 mandatory tests passing).\n\nBlockers:\n- TEST_BLOCKED ...\n- TEST_FAILED ...\n- NOT_EXECUTED ...\n- DEFECT_BLOCKS ...")
  note over ORCH, EXEC
    DialogueManager.request_confirmation is NEVER called on this path.
    No PendingAction is created; nothing can later be "confirmed" into existence.
  end note
end
@enduml
```

### 5.3 Qwen-unavailable / fallback path (real implemented behavior)

Grounded in: `src/veribot/llm/qwen.py:33-53` (`QwenAdapter._load()` raises `ModelUnavailable` when no CUDA GPU, load error, or inference failure/timeout), `src/veribot/orchestrator.py:91-105` (`_interpret_and_process` catches `ModelUnavailable`), `src/veribot/responses.py:110-114` (`unavailable_text`), `src/veribot/bootstrap.py:30-53` (`build_adapter`/`build_runtime` — interpreter is chosen **once at process start** from `VERIBOT_INTERPRETER` ∈ {qwen, rules, off}, not switched automatically mid-session), `tests/test_conversation.py:78-97` (`test_conv_02_outage_blocks_natural_language_and_executes_nothing`, `test_conv_02_structured_verification_works_during_outage_with_confirmation`). Wording matches `evidence/transcripts/NEG3_model_unavailable_fallback.md` verbatim.

**Important correction versus any older design-doc assumption:** the real fallback is **not** an automatic runtime hand-off from the `QwenAdapter` to the `RuleBasedInterpreter`. `RuleBasedInterpreter` (`src/veribot/llm/rules.py`) is a separate, deployment-time interpreter choice (used for GPU-less demos/tests) selected once in `build_adapter()`. When the *configured* adapter (Qwen) fails mid-request, the orchestrator does **not** swap adapters — it refuses natural-language interpretation outright (`MODEL_UNAVAILABLE`) and tells the user to use the structured forms, which bypass the LLM adapter entirely (`Orchestrator.handle_structured`, orchestrator.py:44-47) and run through the *same* validation/resolution/confirmation/execution pipeline.

```plantuml
@startuml
title NEG3 - grounded in llm/qwen.py (ModelUnavailable), orchestrator.py _interpret_and_process, bootstrap.py build_adapter, ui/app.py Actions tab

actor User
participant "Orchestrator" as ORCH
participant "QwenAdapter" as QWEN
participant "DialogueManager" as DLG
participant "ToolExecutor" as EXEC

User -> ORCH : handle_message(ctx, "verify rev A in beta board")
ORCH -> ORCH : adapter is not None -> _interpret_and_process()
ORCH -> QWEN : SingleInference(adapter).propose(text, ctx.summary())
QWEN -> QWEN : _load()  "// torch.cuda.is_available() is False"
QWEN --> ORCH : raise ModelUnavailable("no CUDA GPU is visible to PyTorch")
ORCH -> ORCH : except ModelUnavailable (orchestrator.py:99-100)
ORCH --> User : ConversationResult(MODEL_UNAVAILABLE,\nunavailable_text(...) =\n"Natural-language interpretation is unavailable right now\n(simulated outage for this transcript). Nothing was executed.\nYou can retry later, or use the **structured forms** in the\nActions tab (they use the same confirmation and verification rules).")
note right of ORCH
  No swap to RuleBasedInterpreter happens here.
  self.adapter is still the (failing) QwenAdapter for the
  rest of this process's lifetime; only a restart with
  VERIBOT_INTERPRETER=rules (or =off) changes that.
end note

== user falls back to the structured form (bypasses the LLM adapter entirely) ==
User -> ORCH : handle_structured(ctx, "verify_revision", {"revision": "rev_beta_a"})
ORCH -> ORCH : _process(ctx, IntentProposal(..., "structured"), EntityProposal(ents), "structured")
note right of ORCH
  Same validator (nlp/validation.py) + resolver (dialogue/resolution.py)
  + confirmation (dialogue/manager.py) + executor path as natural language -
  only the interpretation step is skipped.
end note
ORCH -> DLG : request_confirmation(...)
ORCH --> User : ConversationResult(PENDING_CONFIRMATION, "... I'll record a **successful verification event**.\n\n**Confirm?** This confirmation expires in 10 minutes. Nothing has been changed yet.")

User -> ORCH : confirm(ctx)
ORCH -> EXEC : execute_write(ConfirmedCommand)
EXEC --> ORCH : OperationResult(SUCCESS, "Verification event recorded.", {occurred_at})
ORCH --> User : ConversationResult(SUCCESS, "The verification event was recorded at 2026-12-10T07:43:18Z UTC.")
@enduml
```

### 5.4 Ambiguous entity resolution to clarification to disambiguated action

Grounded in: `src/veribot/dialogue/resolution.py:68-98` (`ContextResolver._choose`, the generic candidate matcher that returns a `Clarification` with numbered `options` when more than one candidate matches), `src/veribot/orchestrator.py:174-221` (`_clarify`, `_answer_clarification`), `src/veribot/dialogue/state.py:14-20` (`PendingClarification`). Confirmed against `tests/test_conversation.py:101-105` (`test_conv_03_ambiguous_test_name_asks_and_writes_nothing`, options length 2) and `tests/test_conversation.py:129-136` (`test_conv_04_clarified_action_is_revalidated_then_requires_confirmation`, reply `"2"` resolves to `TC-2` and then requires confirmation).

```plantuml
@startuml
title T-CONV-03/04 - grounded in dialogue/resolution.py _choose, orchestrator.py _clarify/_answer_clarification

actor User
participant "Orchestrator" as ORCH
participant "ContextResolver" as RES
participant "DialogueManager" as DLG

User -> ORCH : handle_message(ctx, "record the single byte test as passed on rev A")
ORCH -> ORCH : classify_intent -> "record_run"; extract_entities -> {test:"single byte", revision:"A", result:"passed"}
ORCH -> RES : resolve(proposal, ctx)
RES -> RES : _choose("single byte", tests, kind="test case", ...)
note right of RES
  Two TestCase rows' titles both contain tokens matching
  "single" and "byte" (e.g. TC-1, TC-2) -> len(found) > 1
end note
RES --> ORCH : Clarification("I found 2 test cases matching 'single byte'.\nWhich one do you mean?",\nslot="test", options=[{label:"TC-1 – ...", value:"@id:T1"},\n{label:"TC-2 – ...", value:"@id:T2"}])
ORCH -> ORCH : _clarify(ctx, c, source, simulated)
ORCH -> ORCH : ctx.pending = None  "// any armed action is dropped (orchestrator.py:179)"
ORCH -> ORCH : ctx.clarification = PendingClarification("record_run", {...}, "test", question, options, source)
ORCH --> User : ConversationResult(CLARIFICATION,\n"I found 2 test cases matching 'single byte'. Which one do you mean?\n1. TC-1 – ...\n2. TC-2 – ...", options=[...])

User -> ORCH : handle_message(ctx, "2")
ORCH -> ORCH : _route(): ctx.clarification is set -> _answer_clarification(ctx, "2")
ORCH -> ORCH : cl.options set -> regex finds digit 2 -> value = cl.options[1]["value"] = "@id:T2"
ORCH -> ORCH : ents = {**cl.entities, "test": "@id:T2"}; ctx.clarification = None
ORCH -> ORCH : _process(ctx, IntentProposal("record_run", 1.0, cl.source), EntityProposal(ents), cl.source)\n"// re-enters normal validation + resolution, as FRESH input"
ORCH -> RES : resolve(...)  "// ID_PREFIX '@id:' resolves directly to TC-2, no further ambiguity"
RES --> ORCH : ResolvedCommand("record_run", {test_case_id:"T2", revision_id:"R1", result:"PASS"}, labels)
ORCH -> ORCH : _prepare_write(ctx, cmd, source, simulated)
ORCH -> DLG : request_confirmation(ctx, cmd, summary, source)
ORCH --> User : ConversationResult(PENDING_CONFIRMATION,\n"I'll record a **PASS** run for TC-2 (...) on ...\n\n**Confirm?** ...")
@enduml
```

---

## 6. C4 Diagram (PlantUML)

### 6.1 Context

Actors are the real target-user roles from `docs/D1_Requirements/Requirements.md:13-18` ("Target users" table): Test engineer, Hardware design engineer, Verification lead / project maintainer, Open-source contributor. A repo-wide grep for outbound network calls (`requests.`, `urllib`, `httpx`, `socket.`, literal `http(s)://`) outside of Hugging Face model-identifier strings and comments returned **no matches** in `src/`, confirming there are still no external system integrations for Phase I — VeriBot's only "network" dependency is the one-time Hugging Face Hub download of Qwen2.5-3B-Instruct weights at model-load time (`src/veribot/llm/qwen.py:40-47`, `transformers`/`huggingface_hub`), which is not an integration VeriBot talks to at conversation time.

```plantuml
@startuml
title C4 Context - VeriBot (grounded in docs/D1_Requirements/Requirements.md target-users table; grep confirmed no outbound integrations in src/)
!include <C4/C4_Context>

Person(engineer, "Test engineer", "Runs bench/lab tests on a board revision; logs runs, asks what is pending")
Person(designer, "Hardware design engineer", "Owns requirements, fixes defects; asks what a defect affects / blocks")
Person(lead, "Verification lead / project maintainer", "Signs off a revision as verified; asks what is still open")
Person(contributor, "Open-source contributor", "Volunteers tests or reports defects in plain language")

System(veribot, "VeriBot", "Conversational verification coordinator for open-hardware prototype testing. Enforces the verification gate: a revision cannot be verified while mandatory tests are incomplete or major/critical defects are open.")

Rel(engineer, veribot, "Logs test runs, asks revision status", "chat / structured form")
Rel(designer, veribot, "Logs/updates defects, asks what blocks a requirement", "chat / structured form")
Rel(lead, veribot, "Requests verification, reviews blockers", "chat / structured form")
Rel(contributor, veribot, "Reports defects, searches requirements/tests", "chat / structured form")

note right of veribot
  No external system integrations in Phase I: a repo-wide grep for
  requests./urllib/httpx/socket./http(s):// in src/veribot turned up
  no outbound calls. The only network dependency is the one-time
  Hugging Face Hub download of Qwen2.5-3B-Instruct weights at model
  load (llm/qwen.py), not a runtime integration VeriBot calls per message.
end note
@enduml
```

### 6.2 Container

Grounded in the real module layout: `app.py` (Streamlit entry point) → `src/veribot/ui/app.py` (UI), `src/veribot/orchestrator.py` (Orchestrator), `src/veribot/llm/qwen.py` (Qwen via Transformers), `src/veribot/repositories/db.py` + `src/veribot/repositories/sqlite_repos.py` (SQLite, including the `SearchRepo` FTS5 virtual table and `search_embedding` rows used for dense retrieval via `src/veribot/retrieval/dense.py`).

```plantuml
@startuml
title C4 Container - VeriBot (grounded in app.py, src/veribot/ui/app.py, orchestrator.py, llm/qwen.py, repositories/db.py + sqlite_repos.py)
!include <C4/C4_Container>

Person(user, "VeriBot user", "Test engineer / design engineer / verification lead / contributor")

System_Boundary(veribot, "VeriBot") {
  Container(ui, "Streamlit UI", "Python, Streamlit", "app.py -> src/veribot/ui/app.py. Chat tab + structured Actions forms. Holds no SQL, enforces no policy.")
  Container(orch, "Orchestrator", "Python", "src/veribot/orchestrator.py. Interpretation -> validation -> resolution -> confirmation -> execution -> response pipeline. Contains no SQL and no business policy.")
  Container(qwen, "Qwen2.5-3B-Instruct adapter", "Hugging Face Transformers", "src/veribot/llm/qwen.py. Lazy-loaded; proposes {intent, entities} JSON from one inference. Output is always treated as untrusted text.")
  ContainerDb(db, "SQLite database", "SQLite3, WAL, FTS5", "repositories/db.py + sqlite_repos.py. Source of truth for projects/revisions/requirements/tests/runs/defects/verification_event/tool_execution_log, plus search_fts (BM25) and search_embedding (dense vectors) for retrieval.")
}

Rel(user, ui, "Chats / fills forms", "HTTP (local Streamlit session)")
Rel(ui, orch, "handle_message() / handle_structured() / confirm() / cancel()", "in-process call")
Rel(orch, qwen, "propose(message, context_summary)", "in-process call (lazy model load)")
Rel(orch, db, "reads/writes via Services + ToolExecutor + Database.unit_of_work()", "sqlite3 (BEGIN IMMEDIATE for writes)")
@enduml
```

### 6.3 Component (decomposing the Orchestrator container)

Grounded in the real files imported by `src/veribot/orchestrator.py:1-19` plus the modules they in turn call: `nlp/intent.py`, `nlp/entities.py`, `nlp/validation.py`, `llm/base.py`+`llm/qwen.py`+`llm/rules.py`, `dialogue/manager.py`+`dialogue/resolution.py`+`dialogue/state.py`, `services/*.py`, `repositories/sqlite_repos.py`, `retrieval/coordinator.py`, `tools/executor.py`, `responses.py`, `config.py`/`bootstrap.py`.

```plantuml
@startuml
title C4 Component - Orchestrator container (grounded in orchestrator.py imports, lines 1-19, and the modules they call)
!include <C4/C4_Component>

Container_Boundary(orch, "Orchestrator container") {
  Component(bootstrap, "bootstrap.py / config.py", "Python", "Composition root: build_runtime()/build_adapter() wire Settings -> Services -> RetrievalCoordinator -> adapter -> Orchestrator")
  Component(orchestrator, "orchestrator.py: Orchestrator", "Python", "handle_message / handle_structured / confirm / cancel; _route, _process, _prepare_write, _clarify")
  Component(intent, "nlp/intent.py: classify_intent", "Python", "Validates adapter JSON into IntentProposal")
  Component(entities, "nlp/entities.py: extract_entities, SingleInference", "Python", "Shares one adapter.propose() call between intent+entity extraction")
  Component(validation, "nlp/validation.py", "Python", "extract_json_object, validate_intent_object, validate_entities_object, validate_proposal (required-slot checks)")
  Component(llmbase, "llm/base.py: LLMAdapter (Protocol), ModelUnavailable", "Python", "Adapter port")
  Component(qwen, "llm/qwen.py: QwenAdapter", "Transformers", "Institutional adapter")
  Component(rules, "llm/rules.py: RuleBasedInterpreter", "Python regex", "Deployment-time GPU-less stand-in, flagged simulated=True")
  Component(dlgmanager, "dialogue/manager.py: DialogueManager", "Python", "request_confirmation, confirm, cancel, clear_after_execution")
  Component(resolution, "dialogue/resolution.py: ContextResolver", "Python", "apply_defaults, resolve (ambiguity -> Clarification), revalidate")
  Component(state, "dialogue/state.py: ConversationContext, PendingAction, PendingClarification", "Python", "Per-session dialogue state (Streamlit session_state)")
  Component(services, "services/*.py: CatalogService, RunService, DefectService, VerificationService", "Python", "Application core / use cases")
  Component(executor, "tools/executor.py: ToolExecutor", "Python", "Allowlisted read/write dispatch; idempotency log; ConfirmedCommand only")
  Component(retrieval, "retrieval/coordinator.py: RetrievalCoordinator", "Python + numpy", "Lexical (FTS5/BM25) + dense (Sentence-Transformer CPU) -> RRF fusion")
  Component(repos, "repositories/sqlite_repos.py, repositories/db.py", "sqlite3", "Only module family containing SQL; Database.unit_of_work() = BEGIN IMMEDIATE / COMMIT")
  Component(responses, "responses.py", "Python", "Outcome-aware rendering: render_read, render_write, render_gate, unavailable_text")
}

Rel(bootstrap, orchestrator, "constructs with Services, RetrievalCoordinator, adapter, Clock")
Rel(orchestrator, intent, "classify_intent(shared, text, ctx.summary())")
Rel(orchestrator, entities, "extract_entities(shared, text, ctx.summary())")
Rel(intent, validation, "validate_intent_object")
Rel(entities, validation, "validate_entities_object")
Rel(entities, llmbase, "SingleInference wraps LLMAdapter")
Rel(llmbase, qwen, "implemented by")
Rel(llmbase, rules, "implemented by")
Rel(orchestrator, resolution, "apply_defaults / resolve / revalidate")
Rel(orchestrator, dlgmanager, "request_confirmation / confirm / cancel")
Rel(dlgmanager, state, "reads/writes ConversationContext.pending / .clarification")
Rel(orchestrator, executor, "execute_read / execute_write")
Rel(executor, services, "delegates to Catalog/Run/Defect/VerificationService")
Rel(services, repos, "Database.unit_of_work() / Database.read()")
Rel(executor, retrieval, "search() for the 'search' intent")
Rel(retrieval, repos, "SearchRepo FTS5 queries + embedding rows")
Rel(orchestrator, responses, "render_read / render_write / render_gate / unavailable_text")
@enduml
```

### 6.4 Code-level diagram

Skipped: class-level detail (methods, fields, exact dependency-direction evidence from imports) is covered instead in Section 7, in prose with `file_path:line_number` citations rather than a UML class diagram.

---

## 7. Endpoint Flow and Hexagonal Design

The codebase does not use hexagonal/ports-and-adapters vocabulary explicitly, but the real import graph already enforces that shape, and `tests/test_architecture.py` turns the boundary into an automated check (`test_sql_and_sqlite_only_in_repositories`, `test_domain_and_policy_have_no_ui_model_or_sqlite_dependencies`, `test_model_adapters_and_nlp_have_no_database_access`, `test_ui_does_not_touch_sql_or_repositories_directly`). Below, three real capabilities are traced through the actual classes and import statements.

### 7.1 Verification-gate request (`verify_revision`)

- **Primary/driving adapters:** `src/veribot/ui/app.py` (`_chat_tab`, `_actions_tab`) for the human, and `src/veribot/llm/qwen.py:QwenAdapter` / `src/veribot/llm/rules.py:RuleBasedInterpreter` for natural language — both satisfy the single formal port in this codebase, `LLMAdapter(Protocol)` defined in `src/veribot/llm/base.py:11-17` (`name`, `simulated`, `propose(message, context_summary) -> str`).
- **Application core / use case:** `src/veribot/orchestrator.py:Orchestrator` (`_process`, `_prepare_write`, orchestrator.py:108-141) is the use-case coordinator; `src/veribot/services/verification.py:VerificationService.verify_revision` (lines 90-106) and the pure function `evaluate_verification` (lines 22-68) are the actual domain policy — the gate rules G0-G3 documented in the module docstring (lines 3-9).
- **Ports:** `veribot.llm.base.LLMAdapter` is the only `Protocol`-typed port found in the codebase (checked via grep for `Protocol`/`ABC` across `domain/types.py`, `services/*.py` — none found there). The repository boundary is not a typed `Protocol`; it is the concrete class `src/veribot/repositories/db.py:Database`, whose `unit_of_work()`/`read()`/`scope()` context managers and the `UnitOfWork` bundle it yields act as the de-facto port that `services/*.py` depend on.
- **Secondary/driven adapters:** `src/veribot/repositories/sqlite_repos.py` (`RevisionRepo`, `RunRepo`, `DefectRepo`, `EventRepo`) — the only files in the project allowed to contain SQL (enforced by `tests/test_architecture.py:test_sql_and_sqlite_only_in_repositories`).
- **Dependency-direction evidence (real imports, confirmed by grep):**
  - `src/veribot/services/verification.py:19` — `from veribot.repositories.db import Database`. It imports **only** the `Database`/`UnitOfWork` gateway, never `from veribot.repositories.sqlite_repos import ...` directly. `VerificationService` only calls `uow.revisions`, `uow.links`, `uow.tests`, `uow.requirements`, `uow.runs`, `uow.defects`, `uow.events` as attributes handed to it by `Database.scope()`/`.read()` — it never imports `sqlite_repos` itself.
  - `src/veribot/repositories/db.py:107` — the binding of `UnitOfWork` to concrete `sqlite_repos.*` classes happens with a **local import inside `UnitOfWork.__init__`** (`from veribot.repositories import sqlite_repos as r`), i.e. the dependency arrow is services → `repositories.db.Database` (abstract-ish gateway) → `repositories.sqlite_repos` (concrete adapter), matching ports-and-adapters direction even though `Database` itself is not a `Protocol`.
  - `tests/test_architecture.py:test_domain_and_policy_have_no_ui_model_or_sqlite_dependencies` statically asserts `domain/` and `services/verification.py` never import `sqlite3`, `streamlit`, `transformers`, `torch`, or `sentence_transformers` — i.e., the core is free of driving- and driven-adapter concerns by construction, not just by convention.
  - `src/veribot/services/verification.py:evaluate_verification` (pure function, lines 22-68) takes an immutable `VerificationEvidence` (from `domain/types.py`) and returns a `VerificationDecision` with no I/O at all — confirmed by `tests/test_architecture.py:test_verification_policy_is_a_pure_function_with_no_clock_or_io`, which asserts the function body never references `execute`, `now`, `open`, `connect`, `clock`, `uow`, or `db`.
- **Flow:** UI/LLM adapter (driving) → `Orchestrator._process`/`_prepare_write` (use case) → `ContextResolver.resolve` (resolves revision reference) → `DialogueManager.request_confirmation` (pending-action state) → user confirms → `ToolExecutor.execute_write` → `VerificationService.verify_revision` (domain policy, inside one `Database.unit_of_work(write=True)`, i.e. `BEGIN IMMEDIATE`, `repositories/db.py:68`) → `EventRepo.add` (driven adapter, `repositories/sqlite_repos.py:184-194`) → `COMMIT` (`repositories/db.py:73`) → `responses.render_write`.

### 7.2 Log-a-test-run (`record_run`)

- **Primary/driving adapters:** same as above — UI (chat text or the "Record test run" structured form in `src/veribot/ui/app.py`) and either `QwenAdapter` or `RuleBasedInterpreter` through the `LLMAdapter` port.
- **Application core / use case:** `Orchestrator._process` → `ContextResolver.resolve` (`dialogue/resolution.py:201-207`, matching the test to the revision's project) → `DialogueManager.request_confirmation` → `ToolExecutor._w_record_run` (`tools/executor.py:159-163`) → `src/veribot/services/runs.py:RunService.record_run` (lines 14-36): validates `RunResult` enum membership and ISO-8601 timestamp format (pure validation, no SQL), then writes via `uow.runs.add(run)`.
- **Ports / driven adapters:** `RunService` imports only `from veribot.repositories.db import Database` (`services/runs.py:7`), never `sqlite_repos` directly — same dependency-direction pattern as `VerificationService`. The actual INSERT lives in `src/veribot/repositories/sqlite_repos.py:RunRepo.add` (lines 116-122).
- **Note on append-only history:** `RunService` has no "edit" or "delete" for a run — only `record_run` (insert) and `invalidate_run` (sets `validity='INVALID'`, `sqlite_repos.py:141-144`). `repositories/db.py:_translate` (lines 15-29) explicitly translates any attempt to defeat that into `IntegrityRejected("History is append-only: that record cannot be altered or deleted.")`, so the append-only policy is enforced at the driven-adapter boundary, not just by convention in the service.
- **Transaction boundary:** identical shape to 7.1 — `ToolExecutor.execute_write` opens one `Database.unit_of_work(write=True)` (`BEGIN IMMEDIATE`), passes the same `uow` into `RunService.record_run(..., uow=uow)` (`tools/executor.py:160-161`), writes the idempotency-log row, then commits. A `RepositoryBusy` (SQLite "database is locked") is deliberately **not** logged to `exec_log`, so the same idempotency key stays safely retryable (`tools/executor.py:141-142`).

### 7.3 Requirement/test/defect search (`search` intent — hybrid retrieval)

- **Primary/driving adapters:** same chat/UI/LLM path; the intent is validated by `nlp/validation.py:REQUIRED_SLOTS["search"] = ("query",)`.
- **Application core / use case:** `ToolExecutor._r_search` (`tools/executor.py:113-118`) delegates to `src/veribot/retrieval/coordinator.py:RetrievalCoordinator.search` (lines 87-140), which is read-only with respect to business data (module docstring, lines 1-5) — it runs lexical FTS5/BM25 (`retrieval/lexical.py:match_expression`) and, if an encoder is configured, dense cosine similarity over `search_embedding` rows, fusing both with Reciprocal Rank Fusion (`retrieval/rrf.py:rrf_fuse`).
- **Ports / driven adapters:** `RetrievalCoordinator` imports `from veribot.repositories.db import Database` (`retrieval/coordinator.py:13`) — again, never `sqlite_repos` directly. The FTS5/embedding tables themselves are only reachable through `repositories/sqlite_repos.py:SearchRepo` (`fts_query`, `embeddings`, `put_embedding`, lines 218-280).
- **Graceful degradation is a real, tested branch, not aspirational:** if `self.encoder is None` or dense retrieval raises `DenseUnavailable`, `RetrievalCoordinator.search` sets `degraded=True` and falls back to lexical-only results with an explicit note in the response (`retrieval/coordinator.py:101-124`; surfaced to the user via `responses.render_read`'s `search` branch, `responses.py:57-63`, which appends `d["notes"]` to the rendered table). This mirrors, at the retrieval boundary, the same "never silently guess, always say what actually happened" discipline the gate and the NEG3 model-unavailable path use.
- **Dependency check:** `tests/test_architecture.py:test_model_adapters_and_nlp_have_no_database_access` statically forbids `llm/` and `nlp/` from importing `veribot.repositories`, `veribot.services`, or `sqlite3` — confirming the LLM/NLP layer never reaches the retrieval or persistence adapters directly; it only ever produces untrusted `{intent, entities}` JSON that `Orchestrator` and `ContextResolver` must resolve against real records before anything reaches `ToolExecutor`/`RetrievalCoordinator`.

---

## 8. Configuration Analysis

`src/veribot/config.py` (52 lines) is the entire configuration surface of the project — there is no `config/` folder, no YAML/TOML config files, and no Spring-style profiles. It is intentionally small and documented up front: *"Nothing secret is required for the application; HF_TOKEN is optional and never logged"* (`config.py:3`).

### Mechanics
- `ROOT = Path(__file__).resolve().parents[2]` (`config.py:11`) resolves the repository root from the module's own location (`src/veribot/config.py` → up two parents), so configuration works regardless of the current working directory.
- `_load_dotenv()` (`config.py:14-23`) manually parses a `.env` file at the repo root, line by line, skipping blanks/comments, splitting on the first `=`, and stripping surrounding quotes. It uses `os.environ.setdefault(...)` — meaning **real environment variables always take precedence over `.env` values**, and `.env` is purely a convenience default. No `python-dotenv` dependency is actually required (the docstring at `config.py:1` mentions it as an alternative mechanism, but the code implements its own minimal parser rather than importing it) — `python-dotenv` does not appear in `requirements.txt`.
- `load_settings()` (`config.py:38-51`) is a pure function with no side effects beyond reading env vars; it returns a frozen `Settings` dataclass (`config.py:26-36`), so once loaded, settings cannot be mutated accidentally at runtime.

### Settings defined (`Settings` dataclass, `config.py:26-36`)
| Field | Env var | Default | Purpose |
|---|---|---|---|
| `db_path` | `VERIBOT_DATABASE_PATH` | `data/veribot.sqlite3` (made absolute against `ROOT` if relative) | SQLite file location |
| `seed_path` | `VERIBOT_SEED_PATH` | `data/seed/placeholder_boards.json` | Seed data for `scripts/seed_db.py` / `seed.py` |
| `interpreter` | `VERIBOT_INTERPRETER` | `"qwen"` | Which LLM adapter to wire up: `qwen` \| `rules` \| `off` |
| `qwen_model_id` | `VERIBOT_QWEN_MODEL` | `Qwen/Qwen2.5-3B-Instruct` | HF model ID (overridable, though the brief treats this as fixed — see NFR-02) |
| `embedding_model_id` | `VERIBOT_EMBEDDING_MODEL` | `sentence-transformers/all-MiniLM-L6-v2` | Dense retrieval encoder |
| `confirmation_ttl_s` | `VERIBOT_CONFIRMATION_TTL_S` | `600` (10 minutes) | How long a pending write stays confirmable (matches the orchestrator's "expires in 10 minutes" text, `orchestrator.py:139` / `54`) |
| `busy_timeout_s` | `VERIBOT_BUSY_TIMEOUT_S` | `5` | SQLite connection `timeout=` for `BEGIN IMMEDIATE` writer-lock waits (`repositories/db.py:42`) |
| `dense` | `VERIBOT_DENSE` | `"on"` | Whether dense (embedding) retrieval runs at all; `"off"` forces lexical (BM25)-only search |

### Secrets and paths
- `HF_TOKEN` (from `.env.example`) is the only credential-shaped value in the whole configuration surface, and it is explicitly optional (public model) and, per the module docstring, never logged. `config.py` itself doesn't even expose an `hf_token` field on `Settings` — it's consumed directly from the environment by the Hugging Face libraries themselves, not routed through VeriBot's own config object. `HF_HOME` simply redirects the HF cache directory; neither is a VeriBot-specific secret.
- `db_path` and `seed_path` are resolved to absolute paths at load time (`config.py:42-44`), so the app behaves consistently regardless of the Streamlit/pytest working directory.
- `.gitignore` and the data-constraints section of `docs/D1_Requirements/Requirements.md:68` ("No real credentials or personal data; API keys only through `.env`, with a placeholder `.env.example`") confirm the intended secret-handling policy; `.env.example` itself contains no real token, only an empty placeholder.

### How the two runtime profiles are configured differently
There are no separate "local" vs "institutional" config files — the **same** `config.py` and `.env.example` serve both profiles; the difference is purely which environment variables are set before launch:
- Local/no-GPU: `VERIBOT_INTERPRETER=rules` (or `off`) avoids ever constructing the Qwen adapter; `VERIBOT_DENSE=off` avoids the Sentence-Transformers download.
- Institutional/GPU: `VERIBOT_INTERPRETER` left at its default `qwen`, `VERIBOT_QWEN_MODEL`/`VERIBOT_EMBEDDING_MODEL` left at defaults (the brief mandates Qwen2.5-3B-Instruct, NFR-02 in `01_requirements_traceability.md:27`), and `VERIBOT_DENSE` left `on` but the encoder is still constructed with `device="cpu"` inside `retrieval/dense.py` regardless of the `dense` flag's value — the flag controls whether dense retrieval runs at all, not which device it uses, preserving the GPU exclusively for Qwen (`installation_and_environment.md:23`).

This is a clean, minimal, 12-factor-style configuration design: no secrets required for normal operation, environment-variable driven, sensible defaults, and a frozen dataclass that prevents accidental runtime mutation.

---

## 9. Recommendations for Improvement

### Unit test coverage

The suite is substantial and well-organized by concern: `test_architecture.py` (106 lines, static/structural checks), `test_conversation.py` (353 lines, orchestrator/dialogue flows), `test_data_layer.py` (187 lines, SQLite/transaction integrity), `test_importer.py` (31 lines), `test_retrieval.py` (230 lines), `test_ui_smoke.py` (38 lines), `test_verification_gate.py` (179 lines). Per `evidence/test_results/junit.xml`, the suite reports **126 tests, 0 failures, 0 errors, 0 skipped, 60.5s total**, run on 2026-12-11. Note: `README.md:7` claims "122 automated tests pass" — this is now stale against the actual evidence file (126), a minor but real documentation/evidence mismatch worth fixing before submission (see §11).

**Verification gate (T-GATE-01..08) — genuinely strong, not just thin coverage:** every catalogued gate test ID in `docs/D2_Architecture/01_requirements_traceability.md:44-51` has at least one, and usually several, directly-named tests in `tests/test_verification_gate.py`:
- T-GATE-01 (zero mandatory tests / only-optional-links configuration error): `test_gate_01_zero_mandatory_tests_is_configuration_error`, `test_gate_01_only_optional_links_is_still_configuration_error` (lines 12-26).
- T-GATE-02 (no valid run / only invalidated runs): `test_gate_02_no_valid_run_blocks_as_incomplete`, `test_gate_02_only_invalidated_runs_blocks` (29-39).
- T-GATE-03 (newest valid PASS semantics, FAIL/BLOCKED override, tie-break): three tests including an explicit same-timestamp insertion-order tiebreak case (42-61) — this tie-break edge case is exactly the kind of thing that's easy to skip and it is not skipped here.
- T-GATE-04 (invalidated newer run ignored): `test_gate_04_invalid_newer_run_is_ignored` (64-69).
- T-GATE-05 (project/revision scoping, optional vs mandatory link): four tests (72-96), including a subtle one proving a test is mandatory if *any* link makes it so (93-96).
- T-GATE-06 (severity/status blocking matrix): a single `@pytest.mark.parametrize` table covering all 8 severity×status combinations (99-109) plus unlinked-defect and cross-project-defect cases (112-121) — this is a good compact way to cover a combinatorial requirement.
- T-GATE-07 (re-evaluation after defect/invalidation changes, history retained): two tests (124-146), including the subtle "earlier valid PASS becomes authoritative again" case.
- T-GATE-08 (audit event only on success): two tests (149-163).

Additionally `test_evaluator_is_pure_over_immutable_evidence` (172-179) asserts the gate function is pure (same input → same output) and that the evidence dataclass is frozen (mutation raises) — directly backing the architecture claim that policy has "no clock, no I/O" (also checked separately in `test_architecture.py`'s `test_verification_policy_is_a_pure_function_with_no_clock_or_io`). This is a well-designed test, not boilerplate.

**Thinner areas / concrete suggestions:**
- `test_importer.py` is only 31 lines / 2 tests (`test_import_loads_records_and_mandatory_flags_and_metrics`, `test_import_rejects_unknown_matrix_reference`). `src/veribot/importer.py` raises `ValidationRejected` for four distinct malformed-input cases (missing key/title in requirements.csv, missing key/title in tests.csv, unknown requirement/test reference in matrix.csv, and non-yes/no mandatory flag — `importer.py:51,56,62,65`), but only the "unknown matrix reference" path has a dedicated negative test. Recommend adding tests for the missing-key/title and bad-mandatory-flag paths given this is the path real (non-placeholder) data enters through (per `README.md:9,28`).
- `test_retrieval.py` covers RRF math, FTS5-safety, dense/lexical fallback and semantic rescue well, but all of it is necessarily against the 17-record placeholder corpus — `README.md:29` and `06_technology_decisions.md:25` both flag that the 100/1,000/10,000-record benchmark matrix from the design doc has never been run. This isn't a test *gap* so much as an explicitly-acknowledged, not-yet-done evaluation (tracked in `docs/D4_Testing/limitations.md`), but it's worth repeating here since it bears directly on O3 in `Requirements.md:80`.
- `test_ui_smoke.py` is deliberately small (2 tests: app renders without exceptions, one chat-flow-through-confirmation smoke test) — reasonable for a smoke suite, but it only exercises the verify-with-confirmation path; a quick additional smoke test exercising the `record_run` clarification path (ambiguous test name) through the actual Streamlit `AppTest` harness would catch any UI-layer regressions that the pure-orchestrator tests in `test_conversation.py` can't see (since those bypass Streamlit entirely).
- No coverage percentage is published anywhere in the repo (`pytest.ini` has no `--cov` option, and `evidence/test_results/` contains only `pytest_summary.txt`, which is bare pass/fail dots, and `junit.xml`, which has no coverage data). Recommend adding `pytest-cov` and publishing a coverage summary alongside `pytest_summary.txt` so future reviewers don't have to infer coverage from file line counts the way this analysis had to.

### Exception handling

`src/veribot/errors.py` (28 lines) defines a small, well-chosen typed hierarchy, all subclassing `VeriBotError`:
```
VeriBotError (code="ERROR")
├── ValidationRejected   (code="VALIDATION")   — input failed validation; nothing written
├── NotFound             (code="NOT_FOUND")
├── IntegrityRejected    (code="INTEGRITY")    — FK/unique/CHECK/immutability trigger rejected the change
├── RepositoryBusy       (code="BUSY")         — writer lock unavailable; caller may retry
└── PersistenceFailure   (code="PERSISTENCE")
```
This maps cleanly onto FR10 ("Handle invalid input, unknown IDs and tool or model failures without crashing," `Requirements.md:99`) and NFR-10 ("Model cannot access DB; deterministic logic decides," `01_requirements_traceability.md:35`):

- **Translation boundary is centralized and honest about SQLite semantics.** `src/veribot/repositories/db.py:15-29`'s `_translate()` function is the single place that turns raw `sqlite3.Error` into typed errors: `OperationalError` with "locked"/"busy" in the message → `RepositoryBusy` (retryable); `IntegrityError` → `IntegrityRejected`, further distinguishing FK violations, unique violations, and CHECK-constraint violations into separate user-facing messages (`db.py:20-25`); custom trigger messages containing "append-only"/"immutable" → `IntegrityRejected` with a specific "history is append-only" message (`db.py:27-28`); anything else → generic `PersistenceFailure`. This is a genuinely good design: it distinguishes *retryable* (BUSY) from *non-retryable* (INTEGRITY/PERSISTENCE) failures exactly as FR10/NFR-10 imply, without leaking raw SQL text to the user (the module docstring at `errors.py:1` explicitly calls this out: "Messages are safe to show to users (no SQL text)").
- **Transaction safety backs the typed errors.** `Database.unit_of_work()` (`db.py:58-81`) uses `BEGIN IMMEDIATE` for writes (reserving the writer lock up front) and rolls back on *any* exception, including non-`sqlite3.Error` exceptions via the bare `except BaseException` re-raise at `db.py:77-79`. This means a crash partway through a write (e.g., a Python-level bug, not just a DB error) still rolls back rather than leaving a half-committed state — a stronger guarantee than many codebases bother with.
- **The gate's own transaction correctly extends the lock across evaluate+write.** `VerificationService.verify_revision()` (`services/verification.py:90-106`) loads evidence, evaluates the pure `evaluate_verification()` function, and only inserts the audit event inside the *same* `BEGIN IMMEDIATE` transaction, with an explicit comment confirming the intent: "the writer lock is held from the first read to COMMIT, so no other writer can change runs or defects between evaluation and event insertion" (`verification.py:91-94`). This directly satisfies the "never report success without commit" requirement, and `tests/test_verification_gate.py`'s `test_gate_08_success_writes_event_blocked_does_not` plus `tests/test_data_layer.py`'s `test_txn_01_event_failure_rolls_back_and_is_not_success` / `test_txn_02_busy_verification_returns_retryable_error_without_event` exercise exactly this boundary.
- **Result reported only after COMMIT, with idempotency.** `src/veribot/tools/executor.py:121-148`'s `execute_write()` is the single dispatch point for all writes: it checks confirmation and expiry first (returning `REJECTED`/`EXPIRED` without ever opening a transaction), then opens one `unit_of_work`, checks an `exec_log` idempotency key to replay a prior outcome rather than re-executing a duplicate confirm, runs the actual `_w_*` handler, logs the outcome in the *same* transaction, and only returns the result after the `with` block exits (i.e., after COMMIT) — the code even has an explicit comment to this effect at `executor.py:140` ("reached only after COMMIT"). `RepositoryBusy` is caught separately and deliberately **not** logged to `exec_log` (`executor.py:141`, comment: "retryable: not logged, key stays reusable") so a transient lock contention doesn't poison the idempotency key — a subtle and correct design choice.
- **One minor inconsistency worth tightening:** in `execute_write`, the three non-busy exception branches (`NotFound`/`ValidationRejected`/`IntegrityRejected` at `executor.py:143-144`, and `PersistenceFailure` at `executor.py:145-146`) both fall through to the same `self._log_failure(cmd, res)` call at `executor.py:147`, while the `RepositoryBusy` branch returns directly at `executor.py:142` without that call — this is almost certainly intentional (matches the comment about keeping the idempotency key reusable), but the asymmetric control flow (`return` inside one `except`, fallthrough-after-loop for the others) is easy to misread on a future edit; a small refactor (e.g., consider adding a one-line comment at the fallthrough to state "non-busy failures ARE logged, unlike BUSY above" right at `executor.py:143`) would make the asymmetry self-documenting for future maintainers.
- **Read path is simpler and correctly narrower.** `execute_read()` (`executor.py:27-38`) only needs to handle `NotFound`/`ValidationRejected` (→ `REJECTED`) and `RepositoryBusy`/`PersistenceFailure` (→ `FAILED`) since reads never need idempotency logging or confirmation — appropriately simpler than the write path rather than being over-engineered to match it.
- **No crash on invalid input, confirmed in services.** Every service (`services/catalog.py:14,34,45,56,80`; `services/defects.py:21,25,29,51,54`; `services/runs.py:19,24,29,31,33,41,45,47`) raises `ValidationRejected`/`NotFound` for bad input rather than letting a `KeyError`/`TypeError`/raw `sqlite3` exception escape to the orchestrator — e.g. `services/runs.py:19` ("Result must be PASS, FAIL or BLOCKED") and `services/runs.py:24` ("Timestamp must look like 2026-01-31T14:05:00Z (UTC)") both use `raise ... from None` to suppress the original parse-exception traceback from leaking internal detail to the user, which is a nice, deliberate touch.
- **Suggestion:** the `_log_failure` best-effort audit write at `executor.py:150-157` swallows *any* exception with a bare `except Exception: pass` (annotated `# noqa: BLE001`). This is a defensible choice for an audit-logging side path (a failure to log a failure shouldn't crash the user-facing response), but it means a broken `exec_log` table would fail completely silently. Given FR11 ("keep an audit log of tool calls... Should", `Requirements.md:100`) is explicitly a "Should" not a "Must," this is an acceptable trade-off as implemented, but it would be worth at least a one-line comment noting that a silently-failing audit log is a known, accepted risk rather than an oversight — right now there's no log/metric emitted on that failure path at all, so a maintainer debugging a missing audit row would have no signal to go on.

Overall, the exception-handling design is one of the stronger parts of this codebase: it is small, centralized, typed, distinguishes retryable from non-retryable failures as required, and is directly exercised by tests (`test_txn_01`, `test_txn_02`, `test_result_01` family in `tests/test_conversation.py`/`test_data_layer.py`) rather than being aspirational documentation.

---

## 10. Subsystem Invocation Table

VeriBot's internal subsystems are: the LLM adapter (`llm/`), the retrieval coordinator (`retrieval/`), and the repository/SQLite layer (`repositories/`). All are invoked from `Orchestrator`/`ToolExecutor`/services — never directly from the UI (`ui/app.py` holds "no SQL and enforces no policy," module docstring `ui/app.py:1-2`).

### 10.1 Two runtime profiles

Interpreter selection is a user/operator choice, not an automatic fallback: `build_adapter(kind, settings)` (`src/veribot/bootstrap.py:30-36`) returns one of:
- **`"qwen"`** → `QwenAdapter` (`src/veribot/llm/qwen.py:19-74`) — the real Transformers-backed adapter, `name="qwen"`, `simulated=False`.
- **`"rules"`** → `RuleBasedInterpreter` (`src/veribot/llm/rules.py:116-137`) — a deterministic regex-based stand-in, `name="rules"`, `simulated=True`. Its own module docstring is explicit: "This is NOT the required language model... Its accuracy on this repo's phrasing says nothing about Qwen's accuracy" (`rules.py:1-8`).
- **`"off"`** → `adapter = None`; chat NL interpretation is disabled entirely — `Orchestrator._interpret_and_process` immediately returns `MODEL_UNAVAILABLE` (`orchestrator.py:92-93`) and the Actions forms become the only way to act.

Both `QwenAdapter` and `RuleBasedInterpreter` implement the same `LLMAdapter` protocol (`src/veribot/llm/base.py:11-17`: `name`, `simulated`, `propose(message, context_summary) -> str`), so `Orchestrator` never branches on which one is active — only the `ConversationResult.simulated` flag (propagated from `adapter.simulated`, `orchestrator.py:109`) differs, and the UI renders a "🧪 interpreted by rule-based stand-in (simulation), not Qwen" caption instead of "interpreted by Qwen2.5-3B" (`ui/app.py:36-39`).

Selection logic: `Settings.interpreter` defaults to env var `VERIBOT_INTERPRETER` (default `"qwen"`, `config.py:45`); `build_runtime` (`bootstrap.py:39-53`) falls back to `"qwen"` if an unrecognized value is given, and the Streamlit sidebar lets an operator override it per session via a selectbox over `INTERPRETERS = ("qwen", "rules", "off")` (`bootstrap.py:18`, `ui/app.py:161-167`). This is a *deployment-time/operator* choice, distinct from the *runtime* "model unavailable" case: even with `kind="qwen"` selected, `QwenAdapter._load()` raises `ModelUnavailable` if no CUDA GPU is visible or the model/weights fail to load (`llm/qwen.py:33-52`), and `propose()` raises `ModelUnavailable` on any generation-time exception (`:73-74`) — both are caught by the orchestrator (`orchestrator.py:99-100`) and surfaced as `MODEL_UNAVAILABLE`, with the structured-forms path unaffected (demonstrated in `evidence/transcripts/NEG3_model_unavailable_fallback.md`).

### 10.2 Subsystem call table

| Trigger (intent / use case) | Subsystem invoked | R/W | What's exchanged |
|---|---|---|---|
| Any chat message (all intents) | `LLMAdapter.propose()` (`qwen.py:61-74` or `rules.py:120-137`), via `SingleInference` | R (inference only; no DB handle passed) | in: `message: str`, `context_summary: dict` (`{project, revision, last_test, last_intent}`, `dialogue/state.py:61-63`); out: raw text expected to contain `{"intent": str, "entities": {...}}` |
| Same message, intent step | `nlp/intent.classify_intent` → `v.validate_intent_object` | — (pure validation, no subsystem) | in: adapter's raw text; out: `IntentProposal(intent, confidence, source)` |
| Same message, entity step | `nlp/entities.extract_entities` → `v.validate_entities_object` | — | in: same cached raw text (no 2nd inference); out: `EntityProposal(mentions: dict)` |
| `search`, Search tab | `RetrievalCoordinator.search()` (`retrieval/coordinator.py:87-140`) | R | in: `query: str`, `project_id: str\|None`, `top_k`; internally calls `SearchRepo.fts_query` (lexical) and/or `Encoder.encode` + `SearchRepo.embeddings` (dense), fused by `rrf_fuse`; out: `SearchResponse(mode, hits: list[Hit], notes, latency_ms)` |
| `search` / index maintenance (on every `build_runtime`) | `RetrievalCoordinator.rebuild_index()` (`:49-69`) → `services.indexing.index_*` | **W** (index tables only, never source records) | upserts `search_doc`/`search_fts` rows per project/revision/requirement/test/defect; deletes stale docs |
| `search` with dense enabled | `RetrievalCoordinator.ensure_embeddings()` (`:71-84`) → `SentenceTransformerEncoder.encode` | **W** (embedding rows) | in: doc texts missing an embedding for the current `model_id`; out: `np.ndarray` vectors, L2-normalized, stored as blobs via `SearchRepo.put_embedding` |
| `show_revision_status`, `simulate_verification`, pre-check before `verify_revision` confirmation | `VerificationService.current_decision()` (`services/verification.py:85-88`) → `load_evidence` + `evaluate_verification` | R | in: `revision_id`; `load_evidence` (`:71-78`) issues 5 repo reads (`revisions.get`, `links.list`, `tests.list`, `requirements.list`, `runs.list_for_revision`, `defects.list`) and bundles them into an immutable `VerificationEvidence`; `evaluate_verification` is pure (no SQL); out: `VerificationDecision(permitted, configuration_error, blockers, standings, mandatory_total, mandatory_passed)` |
| `verify_revision` (confirmed) | `VerificationService.verify_revision()` (`:90-106`) | **W** | same evidence load, re-evaluated **inside** the `BEGIN IMMEDIATE` write transaction (writer lock held from first read to COMMIT so no concurrent run/defect change can slip in between evaluation and event insert); on pass, inserts one `verification_event` row via `EventRepo.add` |
| `record_run`, `invalidate_run`, `create_defect`, `update_defect_status` (confirmed) | `services/runs.py`, `services/defects.py` → `RunRepo`/`DefectRepo` (`repositories/sqlite_repos.py`) | **W** | one `INSERT`/`UPDATE` each inside `ToolExecutor.execute_write`'s `unit_of_work(write=True)`, plus one `tool_execution_log` row (`ExecLogRepo.put`, `sqlite_repos.py:202-209`) committed together |
| Every write (idempotency check) | `ExecLogRepo.get(idempotency_key)` (`sqlite_repos.py:198-200`) | R (inside the write transaction) | in: `idempotency_key`; out: prior logged `OperationResult` row if this exact confirmed command was already executed — replay, no re-execution |
| All reads (`list_projects`, `list_revisions`, `list_runs`, `list_defects`, `show_requirement`, `show_test_case`) | `CatalogService` / `DefectsService` / `RunsService` → `ProjectRepo`/`RevisionRepo`/`RequirementRepo`/`TestCaseRepo`/`RunRepo`/`DefectRepo` (`sqlite_repos.py`) | R | plain `SELECT ... ORDER BY key` queries, each inside a `db.read()` (`BEGIN`, no lock) transaction |

### 10.3 Real request/response payload shapes

**Qwen adapter contract** (`LLMAdapter` protocol, `llm/base.py:11-17`, implemented by `QwenAdapter.propose`, `llm/qwen.py:61-74`):
- Input: `message: str` (raw user text) and `context_summary: dict` (session focus), assembled into chat messages by `build_messages` (`nlp/prompt.py:29-32`) — a `system` message carrying the full intent/slot contract (`SYSTEM`, `prompt.py:11-26`, including the fixed `SLOTS` list and few-shot examples) and a `user` message `f"Current focus: {ctx}\nUser: {message}"`.
- Generation: `self._tok.apply_chat_template(...)` → `self._model.generate(max_new_tokens=220, do_sample=False, max_time=45.0, pad_token_id=eos)` (`qwen.py:23-24,65-70`) — greedy decoding, hard 45s wall-clock cap.
- Output: decoded text expected to contain exactly one JSON object, e.g. for "Verify revision B": `{"intent":"verify_revision","entities":{"revision":"B"}}` (one of the few-shot examples baked into the system prompt, `prompt.py:21`). The model **never receives a database handle or the actual catalog** — only this short, role-stripped summary (module docstring, `qwen.py:5-6`).
- Failure modes collapse to `ModelUnavailable`: no CUDA GPU visible (`qwen.py:42-43`), any load exception (`:49-52`), or any generation exception (`:73-74`).

**Rule-based stand-in contract** (`RuleBasedInterpreter.propose`, `llm/rules.py:120-137`): same output shape (`json.dumps({"intent": ..., "entities": ...})`) produced by regex classification (`_classify`, `:65-107`) and regex entity extraction (`_entities`, `:35-62`) over the same `message`/`context_summary` — no model weights, no GPU, deterministic and synchronous.

**Retrieval coordinator's RRF fusion call** (`retrieval/coordinator.py:126-131`, `retrieval/rrf.py:1-27`):
```python
lists = {"lexical": [(source_type, source_id), ...], "dense": [(source_type, source_id), ...]}
fused = rrf_fuse(lists, k=60)[: top_k * 3]   # DEFAULT_K = 60 (rrf.py:10)
```
Formula exactly as coded (`rrf.py:1-2,13-27`): `score(d) = Σ_list 1/(k + rank_in_list)`, rank starting at 1, a document absent from a list contributing 0 for it; ties broken by `(source_type, source_id)` for determinism. `k=60` is the hardcoded `DEFAULT_K`, used unless a caller overrides it (none do). Depth into each ranked list is `DEPTH = 20` (`coordinator.py:19`). Each fused entry is `{"id": (source_type, source_id), "score": float, "ranks": {"lexical": 2, "dense": 5}}`, later re-hydrated against *current* DB rows by `_materialise` (`:142-164`) — stale index hits whose source record no longer exists are silently dropped.

**Repository call for verification-gate evidence load** (`repositories/sqlite_repos.py` via `services/verification.py:71-78`): `load_evidence(uow, revision_id)` issues, inside one transaction, `uow.revisions.get(revision_id)`, `uow.links.list(pid)`, `uow.tests.list(pid)`, `uow.requirements.list(pid)`, `uow.runs.list_for_revision(revision_id)`, `uow.defects.list(pid)`, and assembles the frozen `VerificationEvidence(revision, links, tests, requirements, runs, defects)` dataclass (`domain/types.py:135-143`) — the *only* input `evaluate_verification` (the pure gate function) ever sees; no SQL exists outside `repositories/sqlite_repos.py` (module docstring, `sqlite_repos.py:1`).

### 10.4 Measured retrieval numbers (`evidence/evaluation/results.md`, `results.json`)

Benchmark `E-RETR-01`: 18 queries over a 17-record placeholder corpus, encoder `sentence-transformers/all-MiniLM-L6-v2` on CPU, RRF `k=60`:

| Strategy | Recall@5 | HitRate@5 | Precision@5 | MRR | Warm median latency |
|---|---|---|---|---|---|
| BM25-only (FTS5) | 0.694 | 0.722 | 0.211 | 0.639 | 12.48 ms |
| Dense-only (CPU MiniLM) | 0.944 | 0.944 | 0.311 | 0.833 | 46.74 ms (index 184.19 ms) |
| Hybrid (BM25 + Dense + RRF) | 0.944 | 0.944 | 0.311 | **0.861** | 59.63 ms (index 93.7 ms) |

The results file itself flags a caveat worth repeating: only the first 10 of the 18 queries (Q01-Q10) were pre-registered before any retriever ran; Q11-Q15 (semantic paraphrases) and Q16-Q18 (exact record IDs) were added afterward, so only the Q01-Q10 column (BM25 0.950/0.850 R@5/MRR vs Hybrid 1.000/0.900) is free of post-hoc query selection, and on a 17-record corpus a single rank change moves MRR by ~0.03 (`evidence/evaluation/results.md:30`). The NL conversation harness (rule-based stand-in, not Qwen) reports 100% single-turn outcome-kind accuracy over 20 prompts (median 18.93 ms) and 100% of 5 multi-turn scripts passed (`results.md:11-12`).

---

## 11. Cross-Cutting Findings

A few things turned up independently while researching separate sections, worth triaging together rather than burying in their original section:

1. **README test count is stale.** `README.md:7` says "122 automated tests pass," but `evidence/test_results/junit.xml` (the actual evidence artifact) shows **126 tests, 0 failures**. Trivial to fix, but worth fixing before submission since a reviewer checking the claim against the evidence file will see a mismatch (§9).
2. **`docs/diagrams/er_diagram.mmd` is stale/incomplete, not wrong.** It correctly shows 9 entities and their relationships, but the real `schema.sql` has 14 tables — it's missing `conversation_session`, `tool_execution_log`, `search_doc`, `search_fts`, and `search_embedding` entirely, and has no column-level detail. A reader relying only on that diagram wouldn't know the hybrid-retrieval index persists state in SQLite at all (§4).
3. **The "Qwen-unavailable fallback" is not what an older design doc might assume.** There is no automatic runtime hand-off from `QwenAdapter` to `RuleBasedInterpreter` mid-session. The rules-based interpreter is a separate, deployment-time choice (`VERIBOT_INTERPRETER=rules`) for GPU-less demos/tests. When the *configured* Qwen adapter actually fails mid-request, natural-language interpretation is refused outright (`MODEL_UNAVAILABLE`) and the user is pointed at the structured forms, which run the identical validation/confirmation/execution pipeline without ever touching the LLM adapter (§5.3, §10.1).
4. **The repository this analysis was run against lives in a nested duplicate folder.** The working directory is `.../veribot-classroom-demo-hardware-validation-chatbot/veribot-classroom-demo-hardware-validation-chatbot/` — the outer folder of the same name still holds an old, stub-only snapshot of the repo (same GitHub origin, history truncated at an earlier commit). This document was written against the inner, up-to-date folder. Worth cleaning up the outer duplicate to avoid confusion about which copy is authoritative.
5. **The verification gate (T-GATE-01..08) is the most thoroughly tested part of the codebase**, and the exception-handling/transaction design (`errors.py`, `db.py:_translate`, the `BEGIN IMMEDIATE` discipline) is a genuine strength, not just adequate — both are directly exercised by tests rather than being aspirational documentation (§9).
