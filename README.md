# VeriBot

VeriBot is a conversational coordinator for open-hardware prototype verification. It connects projects, hardware revisions, requirements, test cases, test runs and defects, and **refuses to let a revision be verified while mandatory tests are incomplete or blocking defects remain open**. A deterministic Python gate decides; the language model only proposes intent and entities and never touches the database.

## Status
- **D2 architecture documents:** Karthik's, in `docs/D2_Architecture/` (unchanged). See `08_D3_reconciliation.md` for where the code differs.
- **D3 implementation:** built from the 12-step handoff. **122 automated tests pass** (Linux, Python 3.13).
- **Not yet done / needs your machines:** Qwen2.5-3B on the GPU, hybrid-retrieval benchmark, Python 3.12 and Windows checks, screenshots, video. See `docs/D4_Testing/limitations.md`.
- **Data is a labelled placeholder** (Alpha/Beta Board) until Raj's SBC requirements and Karthik's verification matrix are imported (`docs/D1_Requirements/README.md`).

## Quick start (laptop, no GPU)
```
pip install -r requirements.txt
python scripts/seed_db.py --reset
set VERIBOT_INTERPRETER=rules        (Linux/macOS: export VERIBOT_INTERPRETER=rules)
streamlit run app.py
python -m pytest
```
`VERIBOT_INTERPRETER` = `qwen` (default, GPU runtime) | `rules` (deterministic stand-in, labelled simulation) | `off`. On the institutional GPU machine follow `docs/D3_Implementation/installation_and_environment.md` (protects the preinstalled PyTorch).

## Setup (original instructions, kept)

Use the project's agreed Python environment. Do not install dependencies into the institutional environment until the complete resolver plan has been reviewed to preserve its preinstalled CUDA/PyTorch stack. See [environment inventory](docs/D2_Architecture/environment_inventory.md) for the controlled installation process. Python compatibility has not yet been verified. Model download and GPU inference are not required for repository documentation work.

## Pending lab validation (NOT done - nothing below is claimed complete)
- **BITS Prayogshala / institutional environment:** no testing has been done there. Whether Prayogshala is the RunPod A40 machine is unconfirmed.
- **Qwen2.5-3B-Instruct on the GPU:** the adapter (`src/veribot/llm/qwen.py`) has never been run. Run `scripts/model_smoke.py` once and `scripts/generate_transcripts.py --qwen`; Qwen's JSON validity, quality and latency are unknown.
- **Real SBC requirements and verification matrix:** not integrated. The app runs on a labelled **placeholder** dataset (Alpha/Beta Board). Load Raj's requirements and Karthik's matrix with `scripts/import_csv.py` (see `docs/D1_Requirements/README.md`).
- **Hybrid retrieval:** only BM25 was measured (on 17 placeholder records). Run `python evaluation/run_evaluation.py --dense` where the embedding model can be downloaded.
- **Environments not tested:** Python 3.12 and Windows 11 (tests ran on Linux, Python 3.13). Record results with `scripts/env_inventory.py`.
- **Evidence people must produce:** UI/environment screenshots, commit hashes and registration numbers in `CONTRIBUTIONS.md`, the Stream video link.
Full list: `docs/D4_Testing/limitations.md` and `docs/prayogshala_checklist.md`.

## Try it
`is rev B verified in alpha board?` · `record the thermal-cycle test as passed on rev B in alpha board` then `2` then `confirm` · `verify rev A in beta board` then `confirm` · `what if I verified rev A in beta board?` · `search power sequencing`

## Repository map
- `src/veribot/` - application (`domain`, `repositories` (all SQL), `services`, `retrieval`, `llm`, `nlp`, `dialogue`, `tools`, `ui`)
- `tests/` - 122 tests mapped to the T-* catalogue in the D2 traceability document
- `evaluation/`, `scripts/` - evaluation harness, seed/import, transcripts, environment and model smoke scripts
- `docs/D1_Requirements`, `D2_Architecture`, `D3_Implementation`, `D4_Testing` - deliverable documents; `traceability_results.md` is generated from a real test run
- `evidence/` - generated transcripts, evaluation and test outputs; screenshots go here (none included)
- `CONTRIBUTIONS.md`, `docs/GIT_HANDOFF.md`, `docs/video_outline.md`, `docs/prayogshala_checklist.md`, `docs/ai_assistance_disclosure.md`
