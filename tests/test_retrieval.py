"""T-RETR-01..04 (retrieval). Dense tests use an injected FAKE hashing encoder: they prove the
plumbing (fusion, provenance, index lifecycle, CPU device, degradation), NOT semantic quality."""
import hashlib
import re
import sys
import types

import numpy as np
import pytest

from veribot.retrieval.coordinator import RetrievalCoordinator
from veribot.retrieval.dense import DenseUnavailable, SentenceTransformerEncoder
from veribot.retrieval.lexical import match_expression
from veribot.retrieval.rrf import rrf_fuse


class FakeEncoder:
    model_id = "fake-hash-encoder"

    def encode(self, texts):
        out = []
        for t in texts:
            v = np.zeros(64, dtype=np.float32)
            for w in re.findall(r"[a-z0-9]+", t.lower()):
                v[int(hashlib.md5(w.encode()).hexdigest(), 16) % 64] += 1
            n = np.linalg.norm(v)
            out.append(v / n if n else v)
        return np.vstack(out)


# ---- T-RETR-01: documented RRF formula and tie-break
def test_retr_01_rrf_formula_k60():
    fused = rrf_fuse({"lexical": ["a", "b", "c"], "dense": ["b", "a", "d"]}, k=60)
    score = {f["id"]: f["score"] for f in fused}
    assert score["a"] == pytest.approx(1 / 61 + 1 / 62)
    assert score["b"] == pytest.approx(1 / 62 + 1 / 61)
    assert score["c"] == pytest.approx(1 / 63)               # absent from dense contributes zero
    assert score["d"] == pytest.approx(1 / 63)


def test_retr_01_tie_break_is_stable_source_id_order():
    fused = rrf_fuse({"lexical": ["a", "b"], "dense": ["b", "a"]}, k=60)
    assert [f["id"] for f in fused] == ["a", "b"]            # equal scores -> id ascending
    fused2 = rrf_fuse({"lexical": ["z"], "dense": ["y"]}, k=60)
    assert [f["id"] for f in fused2] == ["y", "z"]


def test_retr_01_duplicates_within_a_list_count_once():
    fused = rrf_fuse({"lexical": ["a", "a", "b"]}, k=60)
    assert {f["id"]: f["ranks"]["lexical"] for f in fused} == {"a": 1, "b": 2}


def test_lexical_expression_is_safe_against_fts_syntax():
    expr = match_expression('parity" OR NOT (error* AND')
    assert expr == '"parity" OR "not" OR "error"'           # every token quoted; no operators survive
    assert match_expression("???") is None
    assert match_expression("the of and") == '"the" OR "of" OR "and"'   # stop-words only: fall back, never crash


# ---- T-RETR-02: hits carry source IDs and provenance/scores
def test_retr_02_hits_have_ids_scores_and_provenance(world, db):
    c = RetrievalCoordinator(db, FakeEncoder())
    c.rebuild_index()
    r = c.search("transmit byte", "P1", top_k=3)
    assert r.mode == "hybrid" and r.hits
    top = r.hits[0]
    assert top.source_id and top.source_type and top.score > 0
    assert set(top.ranks) <= {"lexical", "dense"} and top.ranks


def test_retr_02_lexical_only_when_no_encoder_and_says_so(world, db):
    c = RetrievalCoordinator(db, None)
    c.rebuild_index()
    r = c.search("receive", "P1")
    assert r.mode == "lexical-only" and any("lexical" in n.lower() for n in r.notes)
    assert all(h.ranks.keys() == {"lexical"} for h in r.hits)


def test_retr_02_project_scope_filters_results(world, db):
    c = RetrievalCoordinator(db, None)
    c.rebuild_index()
    assert all(h.project_id == "P2" for h in c.search("project", "P2").hits)


def test_retr_02_explicit_lexical_and_dense_strategies(world, db):
    c = RetrievalCoordinator(db, FakeEncoder())
    c.rebuild_index()
    lex = c.search("transmit byte", "P1", top_k=3, strategy="lexical")
    assert lex.mode == "lexical-only" and not lex.degraded
    assert lex.hits and all(h.ranks.keys() == {"lexical"} for h in lex.hits)

    den = c.search("transmit byte", "P1", top_k=3, strategy="dense")
    assert den.mode == "dense-only" and not den.degraded
    assert den.hits and all(h.ranks.keys() == {"dense"} for h in den.hits)

    with pytest.raises(ValueError, match="unknown retrieval strategy"):
        c.search("transmit", "P1", strategy="invalid")


def test_retr_02_semantic_rescue_when_lexical_has_zero_matches(world, db):
    class SynonymEncoder:
        model_id = "fake-synonym-encoder"

        def encode(self, texts):
            out = []
            for t in texts:
                tl = t.lower()
                # Map "uart" and "transmit" to the same semantic axis even with zero lexical token overlap
                v = np.array([1.0 if ("uart" in tl or "transmit" in tl) else 0.0, 0.1], dtype=np.float32)
                out.append(v / np.linalg.norm(v))
            return np.vstack(out)

    c = RetrievalCoordinator(db, SynonymEncoder())
    c.rebuild_index()
    lex_miss = c.search("uart", "P1", top_k=3, strategy="lexical")
    assert lex_miss.mode == "empty" and lex_miss.hits == []

    rescued = c.search("uart", "P1", top_k=3, strategy="hybrid")
    assert rescued.mode == "dense-only" and not rescued.degraded
    assert rescued.hits and "transmit" in rescued.hits[0].title.lower()
    assert rescued.hits[0].ranks == {"dense": 1}


# ---- T-RETR-03: index updates, rebuild, stale/deleted exclusion
def test_retr_03_source_change_is_searchable_immediately(world, svc, db):
    d = svc.defects.create_defect("P1", "Glitch on reset release", "MINOR", ["Q1"])
    c = RetrievalCoordinator(db, None)
    assert [h.source_id for h in c.search("glitch", "P1").hits] == [d.defect_id]
    svc.defects.update_status(d.defect_id, "CLOSED")
    hit = c.search("closed glitch", "P1").hits[0]
    assert hit.source_id == d.defect_id


def test_retr_03_rebuild_removes_stale_documents(world, db):
    c = RetrievalCoordinator(db, None)
    c.rebuild_index()
    with db.unit_of_work() as uow:
        uow.search.upsert_doc("requirement", "GHOST", "P1", "phantom unicorn requirement")
    assert c.search("unicorn", "P1").hits == []              # stale hit dropped at materialisation
    out = c.rebuild_index()
    assert out["removed_stale"] == 1
    with db.read() as uow:
        assert uow.search.fts_query('"unicorn"', None, 5) == []


def test_retr_03_embeddings_recomputed_only_for_changed_text(world, svc, db):
    c = RetrievalCoordinator(db, FakeEncoder())
    c.rebuild_index()
    first = c.ensure_embeddings()
    assert first > 0 and c.ensure_embeddings() == 0
    svc.defects.create_defect("P1", "New thing", "MINOR", [])
    assert c.ensure_embeddings() == 1


# ---- T-RETR-04: embeddings run on CPU; unavailable model degrades honestly
def test_retr_04_encoder_requests_cpu_device(monkeypatch):
    seen = {}

    class FakeST:
        def __init__(self, model_id, device=None):
            seen["model"], seen["device"] = model_id, device

        def encode(self, texts, **kw):
            return np.ones((len(texts), 3), dtype=np.float32)

    monkeypatch.setitem(sys.modules, "sentence_transformers", types.SimpleNamespace(SentenceTransformer=FakeST))
    enc = SentenceTransformerEncoder("sentence-transformers/all-MiniLM-L6-v2")
    enc.encode(["x"])
    assert seen == {"model": "sentence-transformers/all-MiniLM-L6-v2", "device": "cpu"}


def test_retr_04_model_load_failure_degrades_to_lexical_and_reports_it(world, db, monkeypatch):
    class Broken:
        model_id = "broken"

        def encode(self, texts):
            raise DenseUnavailable("embedding model 'broken' could not be loaded (OSError)")

    c = RetrievalCoordinator(db, Broken())
    c.rebuild_index()
    r = c.search("transmit", "P1")
    assert r.mode == "lexical-only" and r.degraded and any("unavailable" in n.lower() for n in r.notes)


def test_retr_04_encoder_prefers_local_cache_then_falls_back_to_hub(monkeypatch):
    calls = []

    class CacheMissThenHubST:
        def __init__(self, model_id, device=None, local_files_only=False):
            calls.append((model_id, device, local_files_only))
            if local_files_only:
                raise OSError("not in local HF cache")

        def encode(self, texts, **kw):
            return np.ones((len(texts), 4), dtype=np.float32)

    monkeypatch.setitem(sys.modules, "sentence_transformers",
                        types.SimpleNamespace(SentenceTransformer=CacheMissThenHubST))

    # Strict local_only=True refuses network fallback and surfaces DenseUnavailable
    strict_enc = SentenceTransformerEncoder("sentence-transformers/all-MiniLM-L6-v2", local_only=True)
    with pytest.raises(DenseUnavailable):
        strict_enc.encode(["x"])
    assert calls == [("sentence-transformers/all-MiniLM-L6-v2", "cpu", True)]

    # Default encoder tries local cache first on CPU, then falls back to CPU hub download
    calls.clear()
    enc = SentenceTransformerEncoder("sentence-transformers/all-MiniLM-L6-v2")
    vecs = enc.encode(["x"])
    assert vecs.shape == (1, 4)
    assert calls == [
        ("sentence-transformers/all-MiniLM-L6-v2", "cpu", True),
        ("sentence-transformers/all-MiniLM-L6-v2", "cpu", False),
    ]


def test_retr_04_local_only_never_downloads_when_constructor_lacks_cache_flag(monkeypatch):
    calls = []

    class OldST:                                   # no local_files_only parameter at all
        def __init__(self, model_id, device=None):
            calls.append((model_id, device))

        def encode(self, texts, **kw):
            return np.ones((len(texts), 2), dtype=np.float32)

    monkeypatch.setitem(sys.modules, "sentence_transformers", types.SimpleNamespace(SentenceTransformer=OldST))
    with pytest.raises(DenseUnavailable, match="cache-only"):
        SentenceTransformerEncoder("m", local_only=True).encode(["x"])
    assert calls == []                             # refused without constructing (i.e. without downloading)
