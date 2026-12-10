"""Evaluation harness (D4). Runs on whatever dataset is seeded; the shipped datasets target the PLACEHOLDER boards.

    python evaluation/run_evaluation.py                 # conversation + retrieval, rule-based stand-in, BM25
    python evaluation/run_evaluation.py --dense         # also try CPU Sentence Transformers (needs the model)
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
from veribot.retrieval.dense import SentenceTransformerEncoder  # noqa: E402
from veribot.seed import build_database  # noqa: E402

SEED = ROOT / "data" / "seed" / "placeholder_boards.json"


def fresh(encoder=None):
    d = tempfile.mkdtemp()
    s = build_database(d + "/e.sqlite3", SEED)
    r = RetrievalCoordinator(s.db, encoder)
    r.rebuild_index()
    return s, r, Orchestrator(s, r, RuleBasedInterpreter(), utc_now)


def conversation_eval():
    cases = json.loads((ROOT / "evaluation/datasets/conversation_prompts.json").read_text())["cases"]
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
    scripts = json.loads((ROOT / "evaluation/datasets/multi_turn.json").read_text())["scripts"]
    out, wrong_writes = [], 0
    for sc in scripts:
        s, _, o = fresh()
        ctx, ok, got = ConversationContext(), True, []
        before = sum(len(s.runs.list_runs(r.revision_id)) for r in s.catalog.list_revisions())
        for turn in sc["turns"]:
            k = o.handle_message(ctx, turn["say"]).kind.value
            got.append(k)
            ok &= k == turn["kind"]
        out.append({"id": sc["id"], "ok": ok, "got": got, "expected": [t["kind"] for t in sc["turns"]]})
    return {"n": len(out), "pass_rate": sum(x["ok"] for x in out) / len(out), "scripts": out}


def retrieval_eval(use_dense: bool):
    qs = json.loads((ROOT / "evaluation/datasets/retrieval_queries.json").read_text())["queries"]

    def run(encoder):
        s, r, _ = fresh(encoder)
        rec5 = prec5 = mrr = 0.0
        lat, mode = [], set()
        for q in qs:
            t = time.perf_counter()
            res = r.search(q["query"], None, top_k=5)
            lat.append((time.perf_counter() - t) * 1000)
            mode.add(res.mode)
            keys = [h.key for h in res.hits]
            rel = set(q["relevant"])
            hit = [k for k in keys if k in rel]
            rec5 += len(hit) / len(rel)
            prec5 += len(hit) / max(1, len(keys))
            mrr += next((1 / (i + 1) for i, k in enumerate(keys) if k in rel), 0.0)
        n = len(qs)
        return {"modes": sorted(mode), "recall@5": round(rec5 / n, 3), "precision@5": round(prec5 / n, 3),
                "mrr": round(mrr / n, 3), "median_latency_ms": round(statistics.median(lat), 2)}

    out = {"n_queries": len(qs), "bm25_only": run(None)}
    if use_dense:
        out["hybrid"] = run(SentenceTransformerEncoder())
        if out["hybrid"]["modes"] != ["hybrid"]:
            out["hybrid_note"] = "dense model unavailable here: this run degraded to lexical-only and is NOT a hybrid measurement"
    else:
        out["hybrid"] = "NOT MEASURED (run with --dense where the embedding model can be downloaded)"
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dense", action="store_true")
    a = ap.parse_args()
    result = {"dataset": "PLACEHOLDER boards (not the real SBC data)", "interpreter": "rule-based stand-in (NOT Qwen)",
              "conversation": conversation_eval(), "multi_turn": multi_turn_eval(), "retrieval": retrieval_eval(a.dense)}
    outdir = ROOT / "evidence" / "evaluation"
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / "results.json").write_text(json.dumps(result, indent=2))
    c, m, r = result["conversation"], result["multi_turn"], result["retrieval"]
    md = ["# Evaluation results (generated)", "", f"- Dataset: {result['dataset']}", f"- Interpreter: {result['interpreter']}", "",
          f"| Check | Result |", "|---|---|",
          f"| Single-turn outcome-kind accuracy | {c['kind_accuracy']:.0%} ({c['n']} prompts), median {c['median_latency_ms']} ms |",
          f"| Multi-turn scripts passed | {m['pass_rate']:.0%} ({m['n']} scripts) |",
          f"| BM25-only Recall@5 / Precision@5 / MRR | {r['bm25_only']['recall@5']} / {r['bm25_only']['precision@5']} / {r['bm25_only']['mrr']} |",
          f"| Hybrid (BM25 + dense + RRF) | {r['hybrid'] if isinstance(r['hybrid'], str) else r['hybrid']} |", "",
          "Failures:", json.dumps(c["failures"], indent=1)]
    (outdir / "results.md").write_text("\n".join(md))
    print("\n".join(md))


if __name__ == "__main__":
    main()
