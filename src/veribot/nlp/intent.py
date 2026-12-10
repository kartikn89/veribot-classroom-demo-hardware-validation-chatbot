from __future__ import annotations

from veribot.domain.types import IntentProposal
from veribot.llm.base import LLMAdapter
from veribot.nlp import validation as v


def classify_intent(adapter: LLMAdapter, message: str, context_summary: dict) -> IntentProposal:
    """Intent proposal from the adapter. Raises ModelUnavailable or MalformedModelOutput."""
    obj = v.extract_json_object(adapter.propose(message, context_summary))
    p = v.validate_intent_object(obj)
    return IntentProposal(p.intent, p.confidence, adapter.name)
