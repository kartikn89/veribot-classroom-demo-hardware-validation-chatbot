"""Evaluation harness (D4 / E-RETR-01). Runs on whatever dataset is seeded; shipped datasets target PLACEHOLDER boards.

    python evaluation/run_evaluation.py                 # conversation + retrieval (BM25-only)
    python evaluation/run_evaluation.py --dense         # 3-way retrieval benchmark: BM25 vs Dense-only vs Hybrid RRF (CPU)
Writes evidence/evaluation/results.json and results.md. Nothing here is a result for Qwen: the conversation
metrics describe the deterministic stand-in only (see docs/D4_Testing/limitations.md).
"""
import argparse
import json
import statistics
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from veribot.common import utc_now  # noqa: E402
from veribot.dialogue.state import ConversationContext  # noqa: E402
from veribot.llm.rules import RuleBasedInterpreter  # noqa: E402
from veribot.orchestrator import Orchestrator  # noqa: E402
from veribot.retrieval.coordinator import RetrievalCoordinator  # noqa: E402
from veribot.retrieval.dense import DenseUnavailable, SentenceTransformerEncoder  # noqa: E402
from veribot.seed import build_database  # noqa: E402

SEED = ROOT / "data" / "seed" / "placeholder_boards.json"
TOP_K = 5


def fresh(encoder=None):
    d = tempfile.mkdtemp()
    s = build_database(d + "/e.sqlite3", SEED)
    r = RetrievalCoordinator(s.db, encoder)
    r.rebuild_index()
    return s, r, Orchestrator(s, r, RuleBasedInterpreter(), utc_now)


def conversation_eval():
    cases = json.loads((ROOT / "evaluation/datasets/conversation_prompts.json").read_text(encoding="utf-8"))["cases"]
    rows, lat = [], []
    for c in cases:
        _, _, o = fresh()
        ctx = ConversationContext()
        t = time.perf_counter()
        res = o.handle_message(ctx, c["prompt"])
        lat.append((time.perf_counter() - t) * 1000)
        rows.append({"id": c["id"], "prompt": c["prompt"], "expected_kind": c["kind"], "kind": res.kind.value,
                     "ok": res.kind.value == c["kind"]})
    return {"n": len(rows), "kind_accuracy": sum(r["ok"] for r in rows) / len(rows),
            "median_latency_ms": round(statistics.median(lat), 2), "failures": [r for r in rows if not r["ok"]]}


def multi_turn_eval():
    scripts = json.loads((ROOT / "evaluation/datasets/multi_turn.json").read_text(encoding="utf-8"))["scripts"]
    out = []
    for sc in scripts:
        _, _, o = fresh()
        ctx, ok, got = ConversationContext(), True, []
        for turn in sc["turns"]:
            k = o.handle_message(ctx, turn["say"]).kind.value
            got.append(k)
            ok &= k == turn["kind"]
        out.append({"id": sc["id"], "ok": ok, "got": got, "expected": [t["kind"] for t in sc["turns"]]})
    return {"n": len(out), "pass_rate": sum(x["ok"] for x in out) / len(out), "scripts": out}


def _aggregate_metrics(per_query: list[dict]) -> dict:
    n = len(per_query)
    if not n:
        return {}
    return {
        "n": n,
        "recall@5": round(sum(q["recall@5"] for q in per_query) / n, 3),
        "hit_rate@5": round(sum(q["hit@5"] for q in per_query) / n, 3),
        "precision@5": round(sum(q["precision@5"] for q in per_query) / n, 3),
        "precision@returned": round(sum(q["precision@returned"] for q in per_query) / n, 3),
        "mrr": round(sum(q["mrr"] for q in per_query) / n, 3),
    }


def retrieval_eval(use_dense: bool):
    qs = json.loads((ROOT / "evaluation/datasets/retrieval_queries.json").read_text(encoding="utf-8"))["queries"]

    def run(encoder, strategy: str):
        _, r, _ = fresh(encoder)
        index_embed_ms = None
        if encoder is not None and strategy in ("hybrid", "dense"):
            t_idx = time.perf_counter()
            try:
                r.ensure_embeddings()
                index_embed_ms = round((time.perf_counter() - t_idx) * 1000, 2)
            except DenseUnavailable:
                index_embed_ms = None
        lat, modes = [], set()
        degraded = False
        per_query = []
        for q in qs:
            t = time.perf_counter()
            res = r.search(q["query"], None, top_k=TOP_K, strategy=strategy)
            lat.append((time.perf_counter() - t) * 1000)
            modes.add(res.mode)
            degraded = degraded or res.degraded
            keys = [h.key for h in res.hits]
            rel = set(q["relevant"])
            hit = [k for k in keys if k in rel]
            per_query.append({
                "id": q["id"],
                "category": q.get("category", "lexical"),
                "labelled_when": q.get("labelled_when", "before-any-run"),
                "mode": res.mode,
                "recall@5": len(hit) / len(rel),
                "hit@5": 1.0 if hit else 0.0,
                "precision@5": len(hit) / TOP_K,
                "precision@returned": (len(hit) / len(keys)) if keys else 0.0,
                "mrr": next((1.0 / (i + 1) for i, k in enumerate(keys) if k in rel), 0.0),
            })
        agg = _aggregate_metrics(per_query)
        cats = sorted({q["category"] for q in per_query})
        by_cat = {cat: _aggregate_metrics([q for q in per_query if q["category"] == cat]) for cat in cats}
        # Subsets by labelling time: only "pre-registered" (labelled before any retriever ran) is free of
        # post-hoc query selection. The cumulative subsets show how the picture changed as queries were added.
        subsets = {
            "pre_registered_Q01_Q10": _aggregate_metrics(
                [q for q in per_query if q["labelled_when"] == "before-any-run"]),
            "Q01_Q15": _aggregate_metrics(
                [q for q in per_query if q["labelled_when"] != "after-hybrid-dense-tie"]),
            "all": agg,
        }
        summary = {
            "strategy": strategy,
            "modes": sorted(modes),
            "degraded": degraded,
            **agg,
            "median_latency_ms": round(statistics.median(lat), 2),
            "by_category": by_cat,
            "by_subset": subsets,
            "per_query": per_query,
        }
        if index_embed_ms is not None:
            summary["index_embed_ms"] = index_embed_ms
        return summary

    s, _, _ = fresh(None)
    with s.db.read() as uow:
        n_docs = len(uow.search.all_docs())
    out: dict = {"n_queries": len(qs), "corpus_documents": n_docs, "bm25_only": run(None, "lexical")}
    if use_dense:
        enc = SentenceTransformerEncoder()
        t_load = time.perf_counter()
        try:
            enc.encode(["warmup"])
            out["encoder_cold_load_ms"] = round((time.perf_counter() - t_load) * 1000, 2)
        except DenseUnavailable:
            out["encoder_cold_load_ms"] = None
        out["embedding_model"] = enc.model_id
        out["embedding_device"] = "cpu"
        out["dense_only"] = run(enc, "dense")
        out["hybrid"] = run(enc, "hybrid")
        if out["hybrid"]["degraded"]:
            out["hybrid_note"] = ("dense model unavailable here: this run degraded to lexical-only "
                                  "and is NOT a hybrid measurement")
    else:
        out["dense_only"] = "NOT MEASURED (run with --dense where the embedding model is available)"
        out["hybrid"] = "NOT MEASURED (run with --dense where the embedding model is available)"
    return out


def _fmt_retr_row(label: str, d) -> str:
    if isinstance(d, str):
        return f"| {label} | {d} | - | - | - | - |"
    cats = ", ".join(f"{k[:3]} {v['recall@5']}" for k, v in sorted(d["by_category"].items()))
    idx = f" (index {d['index_embed_ms']} ms)" if "index_embed_ms" in d else ""
    return (f"| {label} | **{d['recall@5']:.3f}** ({cats}) | "
            f"{d['hit_rate@5']:.3f} | {d['precision@5']:.3f} | **{d['mrr']:.3f}** | "
            f"{d['median_latency_ms']} ms{idx} |")


def _subset_table(r) -> list[str]:
    rows = ["| Strategy | Q01-Q10 pre-registered (R@5 / MRR) | Q01-Q15 (R@5 / MRR) | All 18 (R@5 / MRR) |",
            "|---|---|---|---|"]
    for label, key in (("BM25-only", "bm25_only"), ("Dense-only", "dense_only"), ("Hybrid RRF", "hybrid")):
        d = r[key]
        if isinstance(d, str):
            rows.append(f"| {label} | not measured | not measured | not measured |")
            continue
        cells = [f"{d['by_subset'][k]['recall@5']:.3f} / {d['by_subset'][k]['mrr']:.3f}"
                 for k in ("pre_registered_Q01_Q10", "Q01_Q15", "all")]
        rows.append(f"| {label} | " + " | ".join(cells) + " |")
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dense", action="store_true")
    a = ap.parse_args()
    result = {"dataset": "PLACEHOLDER boards (not the real SBC data)",
              "interpreter": "rule-based stand-in (NOT Qwen)",
              "conversation": conversation_eval(), "multi_turn": multi_turn_eval(),
              "retrieval": retrieval_eval(a.dense)}
    outdir = ROOT / "evidence" / "evaluation"
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / "results.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    c, m, r = result["conversation"], result["multi_turn"], result["retrieval"]
    md = [
        "# Evaluation results (generated)",
        "",
        f"- Dataset: {result['dataset']}",
        f"- Interpreter: {result['interpreter']}",
    ]
    if "embedding_model" in r:
        md.append(f"- Dense encoder (`E-RETR-01`): `{r['embedding_model']}` on `{r['embedding_device']}`")
    md += [
        "",
        "## Conversation & multi-turn harness (rule-based stand-in)",
        "",
        "| Check | Result |",
        "|---|---|",
        f"| Single-turn outcome-kind accuracy | {c['kind_accuracy']:.0%} ({c['n']} prompts), median {c['median_latency_ms']} ms |",
        f"| Multi-turn scripts passed | {m['pass_rate']:.0%} ({m['n']} scripts) |",
        "",
        f"## Retrieval benchmark (`E-RETR-01`, {r['n_queries']} queries over {r['corpus_documents']} records, RRF k=60)",
        "",
        "| Strategy | Recall@5 (by category) | HitRate@5 | Precision@5 | MRR | Warm median latency |",
        "|---|---|---|---|---|---|",
        _fmt_retr_row("BM25-only (FTS5)", r["bm25_only"]),
        _fmt_retr_row("Dense-only (CPU MiniLM)", r["dense_only"]),
        _fmt_retr_row("Hybrid (BM25 + Dense + RRF)", r["hybrid"]),
        "",
    ]
    md += [
        "### Results by when the queries were labelled",
        "",
        *_subset_table(r),
        "",
        "**Read this before quoting the numbers above.** Q01-Q10 were labelled before any retriever was run. "
        "Q11-Q15 (semantic paraphrases) were added after seeing the 10-query results, and Q16-Q18 (exact record "
        "IDs) were added after Hybrid and Dense-only tied on Q01-Q15. Only the Q01-Q10 column is free of "
        "post-hoc query selection. On a 17-record placeholder corpus, a one-query rank change moves MRR by "
        "~0.03, so Hybrid vs Dense-only differences of that size are not meaningful.",
        "",
        "**Metric definitions.** Recall@5 = relevant records in the top 5 / all relevant records. "
        "Precision@5 = relevant records in the top 5 / 5 (fixed denominator). Earlier versions of this "
        "harness divided by the number of results returned, which favoured BM25 (it often returns only 1-2 rows); "
        "that value is still reported as `precision@returned` in results.json. Old and new Precision@5 values "
        "are therefore not comparable. MRR = mean of 1/rank of the first relevant record (0 if none in top 5).",
        "",
    ]
    if "hybrid_note" in r:
        md += [f"> **Warning:** {r['hybrid_note']}", ""]
    md += ["Failures:", json.dumps(c["failures"], indent=1)]
    (outdir / "results.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
