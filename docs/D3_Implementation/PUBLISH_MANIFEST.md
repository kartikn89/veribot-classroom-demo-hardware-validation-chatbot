# Publish manifest (D3 package)

Prepared against `origin/main` at `cf1e617f6fae484bc9000e5d6c9398a40b7967e0` ("Merge pull request #1 ... d2-architecture"). No commit, push or history change was made by the packaging step.

Intended use: copy the **contents of this ZIP (its top level IS the repository root)** into a clone of the official repository, inspect `git status`, then make one normal commit and push to `main`.

Suggested message: `Add D3 implementation, testing and Phase I documentation`

Counts: **108 new**, **3 modified**, **0 deleted** (the manifest itself is one of the new files; the user-approved figure was 106 new, which was counted from `git status` before the ignored seed file `data/seed/placeholder_boards.json` and this manifest were added).

## Modified files (3)

| File | Change |
|---|---|
| `.gitignore` | Removed the 4 lines that ignored `evidence/screenshots/*` and `evidence/transcripts/*` (that evidence must be committed). **Also added** a narrow exception (`!data/seed/`, `!data/seed/**`) after the existing `data/*` rule, because that rule would otherwise silently ignore the placeholder seed dataset the app needs to start |
| `README.md` | New status, quick start, pending-lab-validation section and repository map; the **original Setup paragraph is kept verbatim** under "Setup (original instructions, kept)" |
| `requirements.txt` | Added `numpy` |

## Existing D2 documents - unchanged (byte-identical to origin/main)

- `docs/D2_Architecture/01_requirements_traceability.md`
- `docs/D2_Architecture/02_system_architecture.md`
- `docs/D2_Architecture/03_component_design.md`
- `docs/D2_Architecture/04_data_model.md`
- `docs/D2_Architecture/05_conversational_design.md`
- `docs/D2_Architecture/06_technology_decisions.md`
- `docs/D2_Architecture/07_D3_implementation_handoff.md`
- `docs/D2_Architecture/environment_inventory.md`

(`docs/D2_Architecture/08_D3_reconciliation.md` is NEW and records where the code differs from D2; the eight originals are untouched.)

## Not integrated / pending lab validation
- Raj's SBC requirements and Karthik's verification matrix: not in the repo; placeholder dataset only (`data/seed/placeholder_boards.json`).
- BITS Prayogshala testing, Qwen2.5-3B GPU run, dense/hybrid retrieval measurement, Python 3.12 and Windows 11 checks, screenshots, video: **not done**.

## New files (SHA-256 prefix)

| File | SHA-256 (first 16) |
|---|---|
| `CONTRIBUTIONS.md` | 4eae2192b6f2b8d9 |
| `app.py` | c1514cee497ef76a |
| `constraints/institutional-py312.txt` | 6fc495f02433612b |
| `data/seed/placeholder_boards.json` | a8f0f45a44f355a8 |
| `docs/D1_Requirements/D1_problem_and_use_cases.md` | 1028c487ebc7e61d |
| `docs/D1_Requirements/README.md` | b9813bff808a6a1b |
| `docs/D1_Requirements/templates/matrix.csv` | 4b0f53299eec9d58 |
| `docs/D1_Requirements/templates/requirements.csv` | 5bca4fb7f3ff5eb4 |
| `docs/D1_Requirements/templates/revisions.csv` | 931583b154c12c6c |
| `docs/D1_Requirements/templates/tests.csv` | a528225d6b51d295 |
| `docs/D2_Architecture/08_D3_reconciliation.md` | 66cfe223ecf7abb5 |
| `docs/D3_Implementation/README.md` | 38172a6125ded999 |
| `docs/D3_Implementation/design_decisions.md` | c7001965dc0f4ec9 |
| `docs/D3_Implementation/installation_and_environment.md` | cf60bd267567de0b |
| `docs/D3_Implementation/review_checklist.md` | 6ab3941109506cf4 |
| `docs/D4_Testing/limitations.md` | cf5908f16bc72293 |
| `docs/D4_Testing/test_plan_and_results.md` | d24df0f3672f3fd6 |
| `docs/D4_Testing/traceability_results.md` | 6ad510d9b38604af |
| `docs/GIT_HANDOFF.md` | 0b85c217461ea07f |
| `docs/ai_assistance_disclosure.md` | f0e1fc1d9980f850 |
| `docs/diagrams/architecture.mmd` | e927c7736eb67f4e |
| `docs/diagrams/architecture.png` | 48dcdde21b02c048 |
| `docs/diagrams/er_diagram.mmd` | 2a0d99a266aac577 |
| `docs/diagrams/er_diagram.png` | bcd02c84636ffd5d |
| `docs/prayogshala_checklist.md` | fcdcf291b34d6598 |
| `docs/video_outline.md` | 63764acda35ea6e0 |
| `evaluation/datasets/conversation_prompts.json` | d0dab0aa464e3d10 |
| `evaluation/datasets/multi_turn.json` | 667fa9cf90e5867d |
| `evaluation/datasets/retrieval_queries.json` | e2e8e3b25079997d |
| `evaluation/run_evaluation.py` | c09b20465d8688a1 |
| `evidence/environment/build_sandbox.json` | 09fdc3ea5645686d |
| `evidence/evaluation/results.json` | a0d480efcc5cff66 |
| `evidence/evaluation/results.md` | 8123ca438f4be343 |
| `evidence/test_results/junit.xml` | 57909b7187429c86 |
| `evidence/test_results/pytest_summary.txt` | c39c75a1517c9bc2 |
| `evidence/transcripts/NEG1_invalid_and_incomplete_input.md` | c7bf7a176c0bd920 |
| `evidence/transcripts/NEG2_expired_confirmation.md` | 4d5b9c71a72e3ab0 |
| `evidence/transcripts/NEG3_model_unavailable_fallback.md` | 2200eb48c7e0aa81 |
| `evidence/transcripts/README.md` | f8927703371ed8db |
| `evidence/transcripts/UC1_gate_status_explained.md` | 81b4d091bfe388d8 |
| `evidence/transcripts/UC2_record_run_with_clarification.md` | f2c30264c936999d |
| `evidence/transcripts/UC3_defect_lifecycle.md` | 668a5bb5634485e4 |
| `evidence/transcripts/UC4_verify_success_and_blocked.md` | 7b061ef206b47748 |
| `evidence/transcripts/UC5_simulation_and_search.md` | f937e44aac7daf75 |
| `pytest.ini` | cb1c821cdd61975f |
| `report/Group_50_A1_PhaseI_Report.md` | 3db44bfc38dd4c44 |
| `report/Group_50_A1_PhaseI_Report.pdf` | 241dd0388008d6d7 |
| `report/report.css` | 4774a083168fa83f |
| `report/report_template.md` | 07eb7532907d6f1d |
| `scripts/build_report.py` | 114506abbf037278 |
| `scripts/env_inventory.py` | eb4d34aa7cb6f92a |
| `scripts/generate_transcripts.py` | 6bcec444c56f0902 |
| `scripts/import_csv.py` | 41ee9b0ac68840ee |
| `scripts/model_smoke.py` | 7e2393a2cdfbc45b |
| `scripts/seed_db.py` | 79ecaae1e1d8cf31 |
| `scripts/trace_report.py` | 579fccf58119ef5b |
| `src/veribot/__init__.py` | 4732c6847e572711 |
| `src/veribot/bootstrap.py` | cbd00a24fcde5c47 |
| `src/veribot/common.py` | 49cc50483d049c79 |
| `src/veribot/config.py` | 54f59b0193b301f0 |
| `src/veribot/dialogue/__init__.py` | e3b0c44298fc1c14 |
| `src/veribot/dialogue/manager.py` | 0a3a3c5452c0e76a |
| `src/veribot/dialogue/resolution.py` | 5d1ed1ad8876a939 |
| `src/veribot/dialogue/state.py` | 90281c0a060bfb57 |
| `src/veribot/domain/__init__.py` | e3b0c44298fc1c14 |
| `src/veribot/domain/types.py` | 9ff24b7b48f42754 |
| `src/veribot/errors.py` | 11ee68aaa1651a09 |
| `src/veribot/importer.py` | 5621df7b18a1fd4a |
| `src/veribot/llm/__init__.py` | e3b0c44298fc1c14 |
| `src/veribot/llm/base.py` | 733b775122e4b993 |
| `src/veribot/llm/qwen.py` | e9e4ddb72506ee8d |
| `src/veribot/llm/rules.py` | 22d0766e5e260ae5 |
| `src/veribot/nlp/__init__.py` | e3b0c44298fc1c14 |
| `src/veribot/nlp/entities.py` | d388884abea7483d |
| `src/veribot/nlp/intent.py` | 161dbee12ee72c38 |
| `src/veribot/nlp/prompt.py` | a61f75db0e3913eb |
| `src/veribot/nlp/validation.py` | 87f3bfb3ac4a61d4 |
| `src/veribot/orchestrator.py` | 428ad336fe09ec53 |
| `src/veribot/repositories/__init__.py` | e3b0c44298fc1c14 |
| `src/veribot/repositories/db.py` | 3e07d9811559ec03 |
| `src/veribot/repositories/schema.sql` | ebbdcb7885f615b2 |
| `src/veribot/repositories/sqlite_repos.py` | 3b2599dfea07ab23 |
| `src/veribot/responses.py` | 2842c7b6ac60bba8 |
| `src/veribot/retrieval/__init__.py` | e3b0c44298fc1c14 |
| `src/veribot/retrieval/coordinator.py` | cd2fbedf9935c431 |
| `src/veribot/retrieval/dense.py` | 180ebe18fae28079 |
| `src/veribot/retrieval/lexical.py` | 85e5aa370609bdcd |
| `src/veribot/retrieval/rrf.py` | b7f1644815fc260e |
| `src/veribot/seed.py` | 49edd6056396f6b4 |
| `src/veribot/services/__init__.py` | 1416d080b4f778ed |
| `src/veribot/services/catalog.py` | 8b49d16c87d0b832 |
| `src/veribot/services/defects.py` | a95b39405b8b0bf5 |
| `src/veribot/services/indexing.py` | 40850ce816f1f027 |
| `src/veribot/services/runs.py` | fadfab57bde941f1 |
| `src/veribot/services/verification.py` | e642493e94fd3323 |
| `src/veribot/tools/__init__.py` | e3b0c44298fc1c14 |
| `src/veribot/tools/executor.py` | 3094d4e321bcea68 |
| `src/veribot/ui/__init__.py` | e3b0c44298fc1c14 |
| `src/veribot/ui/app.py` | 4283316d1e4ec580 |
| `tests/conftest.py` | 744e766d04b2011f |
| `tests/test_architecture.py` | c33278c68e72ab88 |
| `tests/test_conversation.py` | ee66cb9d130c74c4 |
| `tests/test_data_layer.py` | c8c43f058abe6997 |
| `tests/test_importer.py` | c14f47264c86e5dd |
| `tests/test_retrieval.py` | c3a2d71da21fd9b8 |
| `tests/test_ui_smoke.py` | c32e6f205b83df39 |
| `tests/test_verification_gate.py` | 1d41f1f0db793497 |
| `docs/D3_Implementation/PUBLISH_MANIFEST.md` | (this file) |
