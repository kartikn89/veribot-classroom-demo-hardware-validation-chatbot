"""Pending-action lifecycle: create, expire, confirm, cancel. Confirmation is the ONLY way a state
change reaches the executor. Reset, expiry or restart drops the pending action; nothing resumes."""
from __future__ import annotations

from dataclasses import dataclass

from veribot.common import Clock
from veribot.dialogue.resolution import ResolvedCommand
from veribot.dialogue.state import (
    ConversationContext, PendingAction, TTL_SECONDS, expiry_from, new_idempotency_key,
)


@dataclass(frozen=True)
class ConfirmedCommand:
    intent: str
    args: dict
    idempotency_key: str
    session_id: str
    expires_at: str
    confirmed: bool = True


class DialogueManager:
    def __init__(self, clock: Clock, ttl_s: int = TTL_SECONDS):
        self.clock, self.ttl_s = clock, ttl_s

    def request_confirmation(self, ctx: ConversationContext, cmd: ResolvedCommand, summary: str,
                             source: str) -> PendingAction:
        now = self.clock()
        pending = PendingAction(cmd.intent, dict(cmd.args), summary, new_idempotency_key(), now,
                                expiry_from(now, self.ttl_s), ctx.session_id, source)
        ctx.pending = pending            # a new request replaces any older pending action
        ctx.clarification = None
        return pending

    def confirm(self, ctx: ConversationContext) -> tuple[str, ConfirmedCommand | None]:
        """Returns ('none'|'expired'|'ok', command)."""
        pending = ctx.pending
        if pending is None:
            return "none", None
        if pending.session_id != ctx.session_id:
            ctx.pending = None
            return "none", None
        if pending.expired(self.clock()):
            ctx.pending = None
            return "expired", None
        return "ok", ConfirmedCommand(pending.intent, pending.args, pending.idempotency_key,
                                      pending.session_id, pending.expires_at)

    def cancel(self, ctx: ConversationContext) -> bool:
        had = ctx.pending is not None or ctx.clarification is not None
        ctx.pending = None
        ctx.clarification = None
        return had

    def clear_after_execution(self, ctx: ConversationContext) -> None:
        ctx.pending = None
