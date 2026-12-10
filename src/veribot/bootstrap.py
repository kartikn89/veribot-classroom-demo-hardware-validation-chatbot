"""Composition root: wires settings, services, retrieval, model adapter and orchestrator."""
from __future__ import annotations

from dataclasses import dataclass

from veribot.common import utc_now
from veribot.config import Settings
from veribot.llm.base import LLMAdapter
from veribot.llm.qwen import QwenAdapter
from veribot.llm.rules import RuleBasedInterpreter
from veribot.orchestrator import Orchestrator
from veribot.repositories.db import Database
from veribot.retrieval.coordinator import RetrievalCoordinator
from veribot.retrieval.dense import SentenceTransformerEncoder
from veribot.seed import seed_from_json
from veribot.services import Services

INTERPRETERS = ("qwen", "rules", "off")


@dataclass
class Runtime:
    services: Services
    retrieval: RetrievalCoordinator
    orchestrator: Orchestrator
    adapter: LLMAdapter | None
    interpreter: str


def build_adapter(kind: str, settings: Settings) -> LLMAdapter | None:
    if kind == "qwen":
        import os
        return QwenAdapter(settings.qwen_model_id, hf_token=os.environ.get("HF_TOKEN") or None)
    if kind == "rules":
        return RuleBasedInterpreter()
    return None


def build_runtime(settings: Settings, interpreter: str | None = None, adapter: LLMAdapter | None = None) -> Runtime:
    kind = (interpreter or settings.interpreter).lower()
    if kind not in INTERPRETERS:
        kind = "qwen"
    db = Database(settings.db_path, settings.busy_timeout_s)
    db.initialise()
    services = Services.create(db, utc_now)
    if not services.catalog.list_projects():
        seed_from_json(services, settings.seed_path)
    encoder = SentenceTransformerEncoder(settings.embedding_model_id) if settings.dense == "on" else None
    retrieval = RetrievalCoordinator(db, encoder)
    retrieval.rebuild_index()
    ad = adapter if adapter is not None else build_adapter(kind, settings)
    orch = Orchestrator(services, retrieval, ad, utc_now, settings.confirmation_ttl_s)
    return Runtime(services, retrieval, orch, ad, kind)
