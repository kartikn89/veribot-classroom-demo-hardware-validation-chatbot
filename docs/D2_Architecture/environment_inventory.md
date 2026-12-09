# Environment Inventory

This inventory distinguishes observations and facts supplied by the brief from proposals and unknowns. The institutional machine was not independently inspected during D2.

## Local development profile

| Detail | Status | Value / note |
|---|---|---|
| Operating system | Supplied by brief | Windows 11. |
| Editor/tools | Supplied by brief | VS Code and Codex. |
| Python | Observed locally | `Python 3.13.7` from `python --version`; compatibility of dependencies with this version is not verified. |
| Local model experimentation | Supplied by brief | Ollama/Qwen available for experiments. This is separate from the institutional Transformers adapter; no runtime equivalence is assumed. |
| GPU/CUDA | Unverified | Local GPU and CUDA were not inspected. |

## Institutional deployment profile

| Detail | Status | Value / note |
|---|---|---|
| Host | Supplied by brief | Linux container on RunPod. |
| Python | Supplied by brief | Python 3.12 virtual environment. |
| GPU | Supplied by brief | NVIDIA A40. |
| CUDA | Supplied by brief | Available; exact toolkit/driver versions not supplied. |
| PyTorch | Supplied by brief | 2.8.0+cu128 preinstalled. Do not upgrade, reinstall, or replace. |
| Transformers | Supplied by brief | 4.51.3. |
| Accelerate | Supplied by brief | 1.7.0. |
| Hugging Face Hub | Supplied by brief | 0.30.2. |
| Safetensors | Supplied by brief | 0.5.3. |
| Model | Supplied by brief | Qwen2.5-3B-Instruct downloaded, loaded, and tested on A40. |
| Shared packages | Supplied by brief | Virtual environment shares preinstalled system packages; resolver may affect them. |
| GPU budget | Supplied by brief | Limited $10 shared with future assignment. Reserve for required Qwen use; dense encoding/retrieval is CPU-only. |
| Storage persistence | Unverified | Assume model may need downloading again; do not depend on persistence. |
| Administrative access | Unverified/not assumed | No assumption of RunPod host/system package administration rights. |

## Dependency conflict and controlled installation strategy

`requirements.txt` directly pins Transformers 4.51.3, Accelerate 1.7.0, Hugging Face Hub 0.30.2, and Safetensors 0.5.3, but leaves Streamlit, Sentence Transformers, and pytest unpinned. Sentence Transformers has a PyTorch dependency; an unconstrained installer could propose a torch change incompatible with the protected preinstalled build. Compatibility on Python 3.12 and 3.13 has not been verified.

Before installing anything on the institutional target:

1. Capture its existing package versions, especially torch, CUDA-related packages, Transformers, and Sentence Transformers if present.
2. Agree exact direct/transitive versions with the environment owner and prepare a target-specific constraints or lock input that preserves PyTorch 2.8.0+cu128 and the supplied CUDA stack.
3. Run a uv resolver dry-run for Python 3.12 and separately for local Python 3.13. Reject any plan that upgrades, reinstalls, or replaces protected packages. A resolution failure means the dependency set must be adjusted before installation.
4. Validate first in a disposable environment. Install to the institutional environment only after reviewing the complete plan with its owner; do not use an unreviewed `uv pip install -r requirements.txt` there.
5. Record the final resolved versions and perform only the model/retrieval smoke checks needed, respecting the limited GPU budget.

This is a proposed controlled process, not a claim that resolution or installation has occurred. No packages were installed or runtime settings changed during D2.

## Explicitly unverified

- Python compatibility of all direct/transitive project dependencies on both profiles.
- Exact CUDA toolkit/driver visibility and whether supplied packages remain importable from the target virtual environment.
- Target cache/disk location, storage persistence, and model re-download time.
- Embedding candidate license/domain quality and expected actual corpus size.
- Local Ollama model version/configuration and any compatibility with HF model outputs.
