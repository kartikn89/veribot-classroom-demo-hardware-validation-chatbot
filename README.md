# VeriBot

VeriBot is a proposed conversational coordinator for open-hardware prototype verification. It will connect project requirements, hardware revisions, test cases, test runs and defects, and prevent a revision from being verified while mandatory tests are incomplete or blocking defects remain open.

## Architecture overview

SQLite is the system of record. A custom Python orchestrator uses Qwen2.5-3B-Instruct through Hugging Face Transformers to interpret natural-language requests and prepare structured actions. Deterministic Python services validate and execute actions, enforce integrity and dynamically evaluate verification. The model cannot access the database or decide verification status. Streamlit provides conversational and validated structured inputs, so deterministic operations remain available when Qwen is unavailable. Retrieval combines SQLite FTS5/BM25 with CPU Sentence Transformers embeddings using Reciprocal Rank Fusion.

## Status

Repository initialisation and D2 architecture documentation are prepared. No application implementation is included. Decisions that remain assumptions or need confirmation are called out in the D2 documents. The local interpreter detected during setup is Python 3.13.7; the institutional target is Python 3.12 with a preinstalled PyTorch 2.8.0+cu128 CUDA stack. See [environment inventory](docs/D2_Architecture/environment_inventory.md).

## Setup

Use the project's agreed Python environment. Do not install dependencies into the institutional environment until the complete resolver plan has been reviewed to preserve its preinstalled CUDA/PyTorch stack. See [environment inventory](docs/D2_Architecture/environment_inventory.md) for the controlled installation process. Python compatibility has not yet been verified. Model download and GPU inference are not required for repository documentation work.

## Repository map

- `docs/D1_Requirements/`: requirements source material (to be populated).
- `docs/D2_Architecture/`: architecture and handoff documentation.
- `docs/D3_Implementation/`: reserved for implementation materials.
- `docs/D4_Testing/`: reserved for test strategy and evidence.
- `src/`, `tests/`: reserved; no application code is implemented yet.
- `data/`: local data location; generated databases are ignored by Git.
- `scripts/`: reserved for project scripts.
- `evidence/`: screenshots and transcripts for assignment evidence.
- `report/`: final report materials.
