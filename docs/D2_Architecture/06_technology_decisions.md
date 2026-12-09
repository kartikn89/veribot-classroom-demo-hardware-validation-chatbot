# Technology Decisions

Decisions marked “required” come from the assignment. Proposed values are assumptions for review, not supplied requirements or completed measurements.

| Area | Decision | Rationale | Alternatives / status |
|---|---|---|---|
| Language | Python (required) | Required project language; target runtime is Python 3.12. | Local interpreter is separately observed at 3.13.7; compatibility is not yet verified. |
| UI | Streamlit (required) | Required interface; supports conversation plus structured fallback controls. | Other UI frameworks not selected. |
| Database | SQLite (required) | Source of truth and colocated FTS5. | No server database proposed. |
| LLM | Qwen2.5-3B-Instruct (mandatory) | Required model; supplied brief reports institutional A40 load/test success. | Must not be replaced. |
| Institutional LLM integration | Hugging Face Transformers (required) | Required and reported installed in target environment. | This is the target adapter, not local Ollama experimentation. |
| Local model experiments | Ollama (available per brief) | Allows separate local experimentation without making it the institutional production adapter. | No compatibility with Transformers runtime is assumed. |
| Orchestration | Custom Python (required) | Explicit stage/tool boundaries and deterministic execution. | LangChain/LangGraph excluded by brief. |
| Lexical retrieval | SQLite FTS5/BM25 (required) | Local, read-only keyword ranking against source records. | No external search service. |
| Dense retrieval | Sentence Transformers (required) | Retained because hybrid dense retrieval is in the assignment. Semantic matching can help paraphrases BM25 misses; its value must be demonstrated. | Compare hybrid against BM25-only; do not add a vector database. |
| Embedding model | Provisional candidate: `sentence-transformers/all-MiniLM-L6-v2` | Small general-purpose sentence embedding candidate for CPU-only classroom retrieval. | Assumption only. Review model card/license and relevance on project vocabulary before adoption; assignment does not specify a model. |
| Fusion | Reciprocal Rank Fusion, `RRF(k=60)` | Combines ranks from different score scales without requiring score calibration. For each record, sum `1 / (k + rank)` over lexical and dense lists; absent list contributes zero. Stable source-ID tie-break. | `k=60` is a conventional starting parameter, to be evaluated, not a measured optimum. |
| Dense index | SQLite-backed embedding rows (proposed) | Keeps source records and index metadata together without a separate vector DB. CPU similarity scan is reasonable for the small initial pilot. | Planning assumption: tens to low thousands of searchable records. Measure at 100, 1,000, and 10,000 records; no corpus size was supplied. Revisit if measured latency is unsuitable. |
| Embedding execution | CPU for indexing and query encoding (required by resource policy) | Preserves the limited institutional GPU allocation for required Qwen use. | No GPU embeddings. |
| Testing | pytest (required) | Required framework for unit/integration tests. | — |
| Dependencies | `requirements.txt` consumed by uv (current artifact) | Direct dependencies only, not a machine inventory. | uv lock/constraints strategy pending target review. |

## Retrieval lifecycle and evaluation

Index each searchable record’s selected text and source ID into FTS5 and a dense embedding row. Update/recompute both indexes transactionally when source text changes; remove or mark index rows unavailable when sources are deleted. Query both paths, retain ranked candidate lists with source IDs, combine with RRF, then fetch current source records before rendering. A planned benchmark uses a fixed query set over representative small, medium, and stress corpora (100/1,000/10,000 records as a planning test matrix), comparing BM25-only and hybrid relevance (e.g., Recall@k or MRR agreed before measurement) and CPU indexing/query latency. Dense retrieval remains in the architecture because required; evaluation will show its incremental benefit and cost. No retrieval evaluation has yet been run.

## Runtime and dependency decisions

Local development is Windows/Python 3.13.7 with Ollama experiments; institutional runtime is Linux/Python 3.12, Qwen via Transformers, and preinstalled PyTorch 2.8.0+cu128. These are separate profiles. No compatibility claim is made for the current requirements on either Python version until resolver and runtime checks are completed.

The current requirements include fixed institutional Transformers/Accelerate/Hub/Safetensors versions, while Streamlit, Sentence Transformers, and pytest are unpinned. Sentence Transformers depends on PyTorch; unconstrained resolution may try to install or change torch, including the protected institutional build. The controlled strategy is: capture target package inventory; create a reviewed target constraints/lock input pinning protected torch/CUDA and confirmed versions; run uv resolver dry-run for Python 3.12 and local 3.13 separately; reject any plan that alters protected packages; test in an isolated/local environment first; install on target only after owner review and explicit resolution. Do not use an unreviewed `uv pip install -r requirements.txt` on the institutional environment. No packages are installed as part of D2.

## Remaining decisions

- Confirm embedding candidate/license and evaluate domain relevance.
- Agree expected real corpus and retrieval quality metric/threshold before implementation acceptance.
- Choose deterministic tie-break for equal `executed_at` run timestamps.
- Decide target constraints/lock artifact and database migration/concurrency settings after environment owner review.
- Define actor identity and audit-event retention; assignment does not supply them.
