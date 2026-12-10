"""Retrieval coordinator: lexical (FTS5/BM25) + dense (CPU) -> RRF -> current source records.

Read-only with respect to business data. The only writes are index maintenance
(embedding rows / index rebuild), which never touch source records.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

import numpy as np

from veribot.repositories.db import Database
from veribot.retrieval.dense import DenseUnavailable, Encoder, from_blob, to_blob
from veribot.retrieval.lexical import match_expression
from veribot.retrieval.rrf import DEFAULT_K, rrf_fuse
from veribot.services import indexing

DEPTH = 20
VALID_STRATEGIES = ("hybrid", "lexical", "dense")


@dataclass(frozen=True)
class Hit:
    source_type: str
    source_id: str
    key: str
    title: str
    score: float
    ranks: dict          # provenance, e.g. {"lexical": 2, "dense": 5}
    project_id: str = ""


@dataclass
class SearchResponse:
    query: str
    mode: str                        # "hybrid" | "lexical-only" | "dense-only" | "empty"
    hits: list[Hit]
    notes: list[str] = field(default_factory=list)
    latency_ms: float = 0.0
    degraded: bool = False


class RetrievalCoordinator:
    def __init__(self, db: Database, encoder: Encoder | None = None, k: int = DEFAULT_K, depth: int = DEPTH):
        self.db, self.encoder, self.k, self.depth = db, encoder, k, depth

    # ------------------------------------------------------------------ index lifecycle
    def rebuild_index(self) -> dict:
        """Make the index match the source tables exactly: add missing, refresh changed, remove stale."""
        added = removed = 0
        with self.db.unit_of_work() as uow:
            wanted: set[tuple[str, str]] = set()
            for p in uow.projects.list():
                for r in uow.revisions.list(p.project_id):
                    indexing.index_revision(uow, r); wanted.add(("revision", r.revision_id))
                for q in uow.requirements.list(p.project_id):
                    indexing.index_requirement(uow, q); wanted.add(("requirement", q.requirement_id))
                for t in uow.tests.list(p.project_id):
                    indexing.index_test(uow, t); wanted.add(("test_case", t.test_case_id))
                for d in uow.defects.list(p.project_id):
                    indexing.index_defect(uow, d); wanted.add(("defect", d.defect_id))
            for doc in uow.search.all_docs():
                key = (doc["source_type"], doc["source_id"])
                if key not in wanted:
                    uow.search.delete_doc(*key)
                    removed += 1
            added = len(wanted)
        return {"documents": added, "removed_stale": removed}

    def ensure_embeddings(self) -> int:
        """Encode (on CPU) every document lacking a current embedding. Raises DenseUnavailable."""
        if self.encoder is None:
            raise DenseUnavailable("no embedding encoder configured")
        with self.db.read() as uow:
            missing = uow.search.docs_missing_embedding(self.encoder.model_id)
        if not missing:
            return 0
        vecs = self.encoder.encode([m["text"] for m in missing])
        with self.db.unit_of_work() as uow:
            for m, v in zip(missing, vecs):
                uow.search.put_embedding(m["source_type"], m["source_id"], self.encoder.model_id,
                                         len(v), m["text_hash"], to_blob(v))
        return len(missing)

    # ------------------------------------------------------------------ query
    def search(self, query: str, project_id: str | None = None, top_k: int = 5,
               strategy: str = "hybrid") -> SearchResponse:
        if strategy not in VALID_STRATEGIES:
            raise ValueError(f"unknown retrieval strategy: {strategy!r}; expected one of {VALID_STRATEGIES}")
        t0 = time.perf_counter()
        notes: list[str] = []
        lexical: list[tuple[str, str]] = []
        dense: list[tuple[str, str]] = []
        if strategy in ("hybrid", "lexical"):
            expr = match_expression(query)
            with self.db.read() as uow:
                if expr:
                    lexical = [(h["source_type"], h["source_id"]) for h in
                               uow.search.fts_query(expr, project_id, self.depth)]
        dense_ok = False
        degraded = False
        if strategy in ("hybrid", "dense"):
            if self.encoder is not None and query.strip():
                try:
                    self.ensure_embeddings()
                    qv = self.encoder.encode([query])[0]
                    with self.db.read() as uow:
                        rows = uow.search.embeddings(self.encoder.model_id, project_id)
                    if rows:
                        mat = np.vstack([from_blob(r["vector"], r["dim"]) for r in rows])
                        sims = mat @ qv
                        order = sorted(range(len(rows)), key=lambda i: (-float(sims[i]), rows[i]["source_type"],
                                                                          rows[i]["source_id"]))[: self.depth]
                        dense = [(rows[i]["source_type"], rows[i]["source_id"]) for i in order]
                    dense_ok = True
                except DenseUnavailable as exc:
                    degraded = True
                    fallback = "showing lexical (BM25) results only." if strategy == "hybrid" else "no dense results."
                    notes.append(f"Dense retrieval unavailable ({exc}); {fallback}")
            elif self.encoder is None:
                degraded = True
                fallback = "showing lexical (BM25) results only." if strategy == "hybrid" else "no dense results."
                notes.append(f"No embedding model configured; {fallback}")

        lists: dict[str, list[tuple[str, str]]] = {}
        if strategy in ("hybrid", "lexical"):
            lists["lexical"] = lexical
        if strategy in ("hybrid", "dense") and dense_ok:
            lists["dense"] = dense
        fused = rrf_fuse(lists, self.k)[:top_k * 3] if lists else []
        if strategy == "lexical":
            mode = "lexical-only" if lexical else "empty"
        elif strategy == "dense":
            mode = "dense-only" if (dense_ok and dense) else "empty"
        else:
            mode = ("hybrid" if dense_ok and lexical else "dense-only" if (dense_ok and dense) else
                    "lexical-only" if lexical else "empty")
        hits = self._materialise(fused, top_k)
        return SearchResponse(query, mode, hits, notes, (time.perf_counter() - t0) * 1000, degraded)

    def _materialise(self, fused: list[dict], top_k: int) -> list[Hit]:
        """Fetch CURRENT source records; drop hits whose source no longer exists (stale index)."""
        hits: list[Hit] = []
        with self.db.read() as uow:
            for f in fused:
                st, sid = f["id"]
                rec = None
                if st == "requirement":
                    rec = uow.requirements.get(sid); info = (rec.key, rec.title, rec.project_id) if rec else None
                elif st == "test_case":
                    rec = uow.tests.get(sid); info = (rec.key, rec.title, rec.project_id) if rec else None
                elif st == "defect":
                    rec = uow.defects.get(sid); info = (rec.key, rec.title, rec.project_id) if rec else None
                elif st == "revision":
                    rec = uow.revisions.get(sid); info = (rec.label, rec.description, rec.project_id) if rec else None
                else:
                    info = None
                if info is None:
                    continue
                hits.append(Hit(st, sid, info[0], info[1], f["score"], f["ranks"], info[2]))
                if len(hits) == top_k:
                    break
        return hits
