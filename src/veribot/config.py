"""Runtime configuration. Reads environment variables (and .env if python-dotenv is installed).

Nothing secret is required for the application; HF_TOKEN is optional and never logged.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _load_dotenv() -> None:
    env = ROOT / ".env"
    if not env.exists():
        return
    for line in env.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


@dataclass(frozen=True)
class Settings:
    db_path: str
    seed_path: str
    interpreter: str            # "qwen" (default, per brief) | "rules" (labelled simulation) | "off"
    qwen_model_id: str
    embedding_model_id: str
    confirmation_ttl_s: int
    busy_timeout_s: float
    dense: str                  # "on" (CPU Sentence Transformers) | "off" (lexical only)


def load_settings() -> Settings:
    _load_dotenv()
    g = os.environ.get
    db = g("VERIBOT_DATABASE_PATH", "data/veribot.sqlite3")
    return Settings(
        db_path=db if os.path.isabs(db) else str(ROOT / db),
        seed_path=str(ROOT / g("VERIBOT_SEED_PATH", "data/seed/placeholder_boards.json")),
        interpreter=g("VERIBOT_INTERPRETER", "qwen").lower(),
        qwen_model_id=g("VERIBOT_QWEN_MODEL", "Qwen/Qwen2.5-3B-Instruct"),
        embedding_model_id=g("VERIBOT_EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2"),
        confirmation_ttl_s=int(g("VERIBOT_CONFIRMATION_TTL_S", "600")),
        busy_timeout_s=float(g("VERIBOT_BUSY_TIMEOUT_S", "5")),
        dense=g("VERIBOT_DENSE", "on").lower(),
    )
