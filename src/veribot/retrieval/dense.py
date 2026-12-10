"""Dense retrieval on CPU. The encoder is injected so tests never load a model.

SentenceTransformerEncoder is the production encoder (all-MiniLM-L6-v2 candidate, device="cpu").
If it cannot load, DenseUnavailable is raised and the coordinator degrades to lexical-only and
SAYS SO in the response - it never pretends hybrid ran.
"""
from __future__ import annotations

from typing import Protocol, Sequence

import numpy as np


class DenseUnavailable(RuntimeError):
    pass


class Encoder(Protocol):
    model_id: str

    def encode(self, texts: Sequence[str]) -> np.ndarray: ...


class SentenceTransformerEncoder:
    """Lazy CPU encoder. Embeddings are L2-normalised so cosine similarity is a dot product.

    Attempts local Hugging Face cache loading first (`local_files_only=True`) so offline or
    firewalled runs do not stall on Hub retry timeouts when weights are already cached.
    """

    def __init__(self, model_id: str = "sentence-transformers/all-MiniLM-L6-v2", local_only: bool = False):
        self.model_id = model_id
        self.local_only = local_only
        self._model = None

    def _load(self):
        if self._model is None:
            try:
                from sentence_transformers import SentenceTransformer
                if not _accepts_local_files_only(SentenceTransformer):
                    # Constructor without the keyword (old library / minimal test double): cannot
                    # force a cache-only load, so honour local_only by refusing rather than downloading.
                    if self.local_only:
                        raise DenseUnavailable(f"embedding model '{self.model_id}': cache-only load "
                                               "not supported by this sentence-transformers version")
                    self._model = SentenceTransformer(self.model_id, device="cpu")   # never the GPU
                else:
                    try:
                        self._model = SentenceTransformer(self.model_id, device="cpu", local_files_only=True)
                    except Exception:                                          # noqa: BLE001
                        if self.local_only:
                            raise
                        self._model = SentenceTransformer(self.model_id, device="cpu")   # never the GPU
            except DenseUnavailable:
                raise
            except Exception as exc:                                              # noqa: BLE001
                raise DenseUnavailable(f"embedding model '{self.model_id}' could not be loaded "
                                       f"({type(exc).__name__})") from exc
        return self._model

    def encode(self, texts: Sequence[str]) -> np.ndarray:
        model = self._load()
        vecs = model.encode(list(texts), convert_to_numpy=True, normalize_embeddings=True,
                            show_progress_bar=False)
        return np.asarray(vecs, dtype=np.float32)


def _accepts_local_files_only(cls) -> bool:
    """True if the constructor takes `local_files_only` (explicitly or via **kwargs)."""
    import inspect
    try:
        params = inspect.signature(cls).parameters
    except (TypeError, ValueError):
        return False
    return "local_files_only" in params or any(p.kind is p.VAR_KEYWORD for p in params.values())


def to_blob(vec: np.ndarray) -> bytes:
    return np.asarray(vec, dtype=np.float32).tobytes()


def from_blob(blob: bytes, dim: int) -> np.ndarray:
    v = np.frombuffer(blob, dtype=np.float32)
    if v.shape[0] != dim:
        raise ValueError("embedding blob has an unexpected size")
    return v
