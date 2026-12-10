"""E-ENV-01: record the environment this command runs in (run it on EACH machine: local and institutional).

    python scripts/env_inventory.py --label local-windows  > evidence/environment/local.json
    python scripts/env_inventory.py --label institutional-a40 > evidence/environment/institutional.json
Only observations are written. Nothing is installed or changed.
"""
import argparse
import importlib
import json
import platform
import sys


def version(mod):
    try:
        return getattr(importlib.import_module(mod), "__version__", "installed (no __version__)")
    except Exception as exc:                                     # noqa: BLE001
        return f"NOT IMPORTABLE ({type(exc).__name__})"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=True)
    a = ap.parse_args()
    info = {"label": a.label, "python": sys.version.split()[0], "platform": platform.platform(),
            "packages": {m: version(m) for m in ("streamlit", "torch", "transformers", "accelerate", "huggingface_hub",
                                                  "safetensors", "sentence_transformers", "numpy", "pytest")}}
    try:
        import torch
        info["cuda_available"] = bool(torch.cuda.is_available())
        info["cuda_build"] = torch.version.cuda
        if torch.cuda.is_available():
            info["gpu"] = torch.cuda.get_device_name(0)
    except Exception as exc:                                     # noqa: BLE001
        info["cuda_available"] = f"unknown ({type(exc).__name__})"
    import sqlite3
    c = sqlite3.connect(":memory:")
    try:
        c.execute("create virtual table t using fts5(a)"); info["sqlite_fts5"] = True
    except sqlite3.Error:
        info["sqlite_fts5"] = False
    info["sqlite_version"] = sqlite3.sqlite_version
    print(json.dumps(info, indent=2))


if __name__ == "__main__":
    main()
