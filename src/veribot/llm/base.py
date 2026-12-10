"""Language-model boundary. Output of any adapter is UNTRUSTED text; nothing here touches a database."""
from __future__ import annotations

from typing import Protocol


class ModelUnavailable(RuntimeError):
    """Model cannot run (not installed, no GPU, load error, timeout)."""


class LLMAdapter(Protocol):
    name: str          # "qwen" | "rules"
    simulated: bool    # True for the rule-based stand-in

    def propose(self, message: str, context_summary: dict) -> str:
        """Return raw text that should contain one JSON object {"intent": str, "entities": {...}}."""
        ...
