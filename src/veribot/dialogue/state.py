"""Per-session dialogue state. Lives in Streamlit session state; never restored after restart."""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from veribot.common import TS_FORMAT, parse_ts

TTL_SECONDS = 600     # proposed policy value in D2 (10 minutes)


@dataclass
class PendingClarification:
    intent: str
    entities: dict                 # slots collected so far (raw mentions or resolved values)
    slot: str                      # the slot being asked about
    question: str
    options: list[dict] = field(default_factory=list)   # [{"label": ..., "value": ...}]
    source: str = "qwen"


@dataclass
class PendingAction:
    intent: str
    args: dict                     # fully resolved, validated arguments
    summary: str
    idempotency_key: str
    created_at: str
    expires_at: str
    session_id: str
    source: str = "qwen"

    def expired(self, now: str) -> bool:
        return parse_ts(now) >= parse_ts(self.expires_at)


@dataclass
class ConversationContext:
    session_id: str = field(default_factory=lambda: f"ses_{uuid.uuid4().hex[:10]}")
    project_id: str | None = None
    revision_id: str | None = None
    last_test_id: str | None = None
    last_defect_id: str | None = None
    last_intent: str | None = None
    clarification: PendingClarification | None = None
    pending: PendingAction | None = None
    history: list[tuple[str, str]] = field(default_factory=list)     # (role, text) - last few turns

    def reset(self) -> None:
        """Session reset: drops pending state and focus. Nothing is resumed afterwards."""
        self.project_id = self.revision_id = self.last_test_id = self.last_defect_id = self.last_intent = None
        self.clarification = None
        self.pending = None
        self.history.clear()

    def remember(self, role: str, text: str, keep: int = 8) -> None:
        self.history.append((role, text))
        del self.history[:-keep]

    def summary(self) -> dict:
        return {"project": self.project_id, "revision": self.revision_id, "last_test": self.last_test_id,
                "last_intent": self.last_intent}


def expiry_from(now: str, ttl_s: int = TTL_SECONDS) -> str:
    return (parse_ts(now) + timedelta(seconds=ttl_s)).strftime(TS_FORMAT)


def new_idempotency_key() -> str:
    return f"idem_{uuid.uuid4().hex}"
