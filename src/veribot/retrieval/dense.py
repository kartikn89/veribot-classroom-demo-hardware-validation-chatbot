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
    """Lazy CPU encoder. Embeddings are L2-normalised so cosine similarity is a dot product."""

    def __init__(self, model_id: str = "sentence-transformers/all-MiniLM-L6-v2"):
        self.model_id = model_id
        self._model = None

    def _load(self):
        if self._model is None:
            try:
                from sentence_transformers import SentenceTransformer
                self._model = SentenceTransformer(self.model_id, device="cpu")   # never the GPU
            except Exception as exc:                                              # noqa: BLE001
                raise DenseUnavailable(f"embedding model '{self.model_id}' could not be loaded "
                                       f"({type(exc).__name__})") from exc
        return self._model

    def encode(self, texts: Sequence[str]) -> np.ndarray:
        model = self._load()
        vecs = model.encode(list(texts), convert_to_numpy=True, normalize_embeddings=True,
                            show_progress_bar=False)
        return np.asarray(vecs, dtype=np.float32)


def to_blob(vec: np.ndarray) -> bytes:
    return np.asarray(vec, dtype=np.float32).tobytes()


def from_blob(blob: bytes, dim: int) -> np.ndarray:
    v = np.frombuffer(blob, dtype=np.float32)
    if v.shape[0] != dim:
        raise ValueError("embedding blob has an unexpected size")
    return v
