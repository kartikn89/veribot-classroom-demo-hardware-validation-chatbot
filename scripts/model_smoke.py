"""E-MODEL-01: ONE controlled smoke of Qwen2.5-3B-Instruct on the institutional GPU (limited $10 budget).

Run once on the target machine:  python scripts/model_smoke.py > evidence/environment/model_smoke.json
It loads the model, runs a handful of prompts through the real adapter and the real validators, and records
version/device/memory/latency. It writes nothing to the application database. If CUDA/model is unavailable it
records that fact instead of failing silently.
"""
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from veribot.config import load_settings  # noqa: E402
from veribot.llm.base import ModelUnavailable  # noqa: E402
from veribot.llm.qwen import QwenAdapter  # noqa: E402
from veribot.nlp import validation as v  # noqa: E402

PROMPTS = ["verify revision B", "record TC-08 as passed on rev B", "which defects are open?",
           "is rev A verified?", "what is the weather today"]


def main():
    s = load_settings()
    out = {"model_id": s.qwen_model_id, "results": []}
    ad = QwenAdapter(s.qwen_model_id)
    t0 = time.perf_counter()
    try:
        ad._load()
    except ModelUnavailable as exc:
        out["available"] = False
        out["reason"] = str(exc)
        print(json.dumps(out, indent=2))
        return
    out["available"] = True
    out["load_seconds"] = round(time.perf_counter() - t0, 1)
    import torch, transformers
    out.update(torch=torch.__version__, cuda=torch.version.cuda, transformers=transformers.__version__,
               gpu=torch.cuda.get_device_name(0), gpu_mem_gb=round(torch.cuda.max_memory_allocated() / 1e9, 2))
    for p in PROMPTS:
        t = time.perf_counter()
        raw = ad.propose(p, {})
        row = {"prompt": p, "seconds": round(time.perf_counter() - t, 2), "raw": raw}
        try:
            obj = v.extract_json_object(raw)
            row["intent"] = v.validate_intent_object(obj).intent
            row["entities"] = v.validate_entities_object(obj).mentions
            row["valid"] = True
        except v.MalformedModelOutput as exc:
            row["valid"] = False
            row["error"] = str(exc)
        out["results"].append(row)
    out["valid_rate"] = sum(r["valid"] for r in out["results"]) / len(out["results"])
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
