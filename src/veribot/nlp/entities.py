from __future__ import annotations

from veribot.domain.types import EntityProposal
from veribot.llm.base import LLMAdapter
from veribot.nlp import validation as v


def extract_entities(adapter: LLMAdapter, message: str, context_summary: dict) -> EntityProposal:
    obj = v.extract_json_object(adapter.propose(message, context_summary))
    return v.validate_entities_object(obj)


class SingleInference:
    """Share ONE model inference between the classifier and extractor while still validating the
    two outputs separately (D2: 'a single Qwen inference may supply both proposals')."""

    def __init__(self, adapter: LLMAdapter):
        self.adapter, self._cache = adapter, {}
        self.name, self.simulated = adapter.name, adapter.simulated

    def propose(self, message: str, context_summary: dict) -> str:
        key = (message, tuple(sorted((k, str(x)) for k, x in context_summary.items())))
        if key not in self._cache:
            self._cache = {key: self.adapter.propose(message, context_summary)}
        return self._cache[key]
