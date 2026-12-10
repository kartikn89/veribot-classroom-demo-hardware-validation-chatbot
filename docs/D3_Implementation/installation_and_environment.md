# Installation and environment

## What was verified by this build
| Item | Status |
|---|---|
| Linux sandbox, Python 3.13.18, SQLite 3.53 with FTS5, Streamlit 1.68, pytest 9.1, sentence-transformers 6.3 | Used; **122 tests pass** |
| Python 3.12 (institutional) | **Not tested** |
| Windows 11 local laptop | **Not tested** |
| transformers 4.51.3 / accelerate 1.7.0 / huggingface-hub 0.30.2 / safetensors 0.5.3 (the pinned set) | **Not installed in the sandbox** (it had transformers 5.27); the Qwen adapter uses only long-standing APIs but is **unverified** against the pinned versions |
| Qwen2.5-3B-Instruct on the A40 | **Not run** - run `scripts/model_smoke.py` once (E-MODEL-01) |
| `all-MiniLM-L6-v2` download and hybrid retrieval | **Not run** - sandbox cannot reach the model hub |

## Laptop (no GPU)
`pip install -r requirements.txt` then run with `VERIBOT_INTERPRETER=rules` (and `VERIBOT_DENSE=off` if you do not want the embedding download). If the Windows machine runs Python 3.13, record the result in `evidence/environment/` using `scripts/env_inventory.py`.

## Institutional GPU machine - protect PyTorch 2.8.0+cu128
Do **not** run an unreviewed `pip/uv pip install -r requirements.txt` there (Sentence Transformers depends on torch and an unconstrained resolver may replace the protected build). Reviewed procedure, from `docs/D2_Architecture/environment_inventory.md`:
1. `python scripts/env_inventory.py --label institutional-a40 > evidence/environment/institutional_before.json`
2. Create a venv that shares the system packages (as the brief says) and review `constraints/institutional-py312.txt` against `pip list`.
3. Dry run first and read the plan: `uv pip install --dry-run -r requirements.txt -c constraints/institutional-py312.txt`. Reject any plan that upgrades or reinstalls torch/CUDA packages.
4. Install only after the plan is clean; re-run `env_inventory.py` and compare.
5. `python scripts/model_smoke.py > evidence/environment/model_smoke.json` once (GPU budget is limited); then `python scripts/generate_transcripts.py --qwen` for Qwen transcripts.
6. Embeddings stay on CPU (the encoder is created with `device="cpu"`).
