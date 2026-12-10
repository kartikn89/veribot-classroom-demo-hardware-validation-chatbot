"""Custom orchestrator: controls interpretation -> validation -> resolution -> confirmation -> execution
-> response. Contains no SQL and no business policy (D2 component design)."""
from __future__ import annotations

import re

from veribot.common import Clock
from veribot.dialogue.manager import DialogueManager
from veribot.dialogue.resolution import ContextResolver, ID_PREFIX, ResolvedCommand
from veribot.dialogue.state import ConversationContext, PendingClarification
from veribot.domain.types import EntityProposal, IntentProposal, OutcomeKind, SUPPORTED_INTENTS, WRITE_INTENTS
from veribot.llm.base import LLMAdapter, ModelUnavailable
from veribot.nlp import validation as v
from veribot.nlp.entities import SingleInference, extract_entities
from veribot.nlp.intent import classify_intent
from veribot.responses import ConversationResult, render_read, render_write, unavailable_text
from veribot.retrieval.coordinator import RetrievalCoordinator
from veribot.services import Services
from veribot.tools.executor import ToolExecutor

_CONFIRM = re.compile(r"^\W*(confirm(?:ed)?|yes|y|yep|go ahead|do it|proceed|ok(?:ay)?|sure)\W*$", re.I)
_CANCEL = re.compile(r"^\W*(cancel|no|n|nope|stop|abort|never ?mind|don'?t)\W*$", re.I)
_ORD = {"first": 1, "1st": 1, "second": 2, "2nd": 2, "third": 3, "3rd": 3, "fourth": 4, "last": -1}


class Orchestrator:
    def __init__(self, services: Services, retrieval: RetrievalCoordinator, adapter: LLMAdapter | None,
                 clock: Clock, ttl_s: int = 600):
        self.s, self.adapter, self.clock = services, adapter, clock
        self.resolver = ContextResolver(services)
        self.dialogue = DialogueManager(clock, ttl_s)
        self.executor = ToolExecutor(services, retrieval, clock)

    # ------------------------------------------------------------------ public entry points
    def handle_message(self, ctx: ConversationContext, text: str) -> ConversationResult:
        text = (text or "").strip()
        if not text:
            return ConversationResult(OutcomeKind.CLARIFICATION, "Please type a request.")
        ctx.remember("user", text)
        res = self._route(ctx, text)
        ctx.remember("assistant", res.text)
        return res

    def handle_structured(self, ctx: ConversationContext, intent: str, slots: dict) -> ConversationResult:
        """Form input: no model interpretation, but the SAME validation/resolution/confirmation/execution."""
        ents = {k: str(val) for k, val in slots.items() if val not in (None, "")}
        return self._process(ctx, IntentProposal(intent, 1.0, "structured"), EntityProposal(ents), "structured")

    def confirm(self, ctx: ConversationContext) -> ConversationResult:
        state, cmd = self.dialogue.confirm(ctx)
        if state == "none":
            return ConversationResult(OutcomeKind.REJECTED, "There is nothing waiting for confirmation.")
        if state == "expired":
            return ConversationResult(OutcomeKind.EXPIRED, "That confirmation expired (10 minutes) or the session was "
                                      "reset. Nothing was changed - please make the request again.")
        problem = self.resolver.revalidate(cmd.intent, cmd.args)
        if problem:
            ctx.pending = None
            return ConversationResult(OutcomeKind.REJECTED, f"Nothing was changed. {problem} Please make the request again.")
        source = ctx.pending.source if ctx.pending else ""
        res = self.executor.execute_write(cmd)
        if res.kind is not OutcomeKind.FAILED or res.error_code != "BUSY":
            ctx.pending = None                       # keep pending only for a retryable busy failure
        text = render_write(cmd.intent, res)
        if res.kind is OutcomeKind.FAILED and res.error_code == "BUSY":
            text += " You can confirm again to retry."
        return ConversationResult(res.kind, text, committed=res.kind is OutcomeKind.SUCCESS,
                                  data=res.data, interpreter=source, simulated=source == "rules")

    def cancel(self, ctx: ConversationContext) -> ConversationResult:
        had = self.dialogue.cancel(ctx)
        return ConversationResult(OutcomeKind.SUCCESS if had else OutcomeKind.REJECTED,
                                  "Cancelled. Nothing was changed." if had else "There was nothing to cancel.")

    # ------------------------------------------------------------------ routing
    def _route(self, ctx: ConversationContext, text: str) -> ConversationResult:
        if _CONFIRM.match(text):
            return self.confirm(ctx)
        if _CANCEL.match(text) and (ctx.pending or ctx.clarification):
            return self.cancel(ctx)
        before = ctx.pending
        res = None
        if ctx.clarification:
            res = self._answer_clarification(ctx, text)
        if res is None:
            res = self._interpret_and_process(ctx, text)
        if before is not None and ctx.pending is not before:
            res.text = "_Your earlier pending action was discarded (nothing was changed)._\n\n" + res.text
        return res

    def _interpret_and_process(self, ctx: ConversationContext, text: str) -> ConversationResult:
        if self.adapter is None:
            return ConversationResult(OutcomeKind.MODEL_UNAVAILABLE, unavailable_text("interpreter disabled"))
        shared = SingleInference(self.adapter)          # one inference, two separately validated outputs
        summary = ctx.summary()
        try:
            intent = classify_intent(shared, text, summary)
            entities = extract_entities(shared, text, summary)
        except ModelUnavailable as exc:
            return ConversationResult(OutcomeKind.MODEL_UNAVAILABLE, unavailable_text(str(exc)))
        except v.MalformedModelOutput:
            return ConversationResult(OutcomeKind.CLARIFICATION, "I couldn't interpret that reliably, so I did nothing. "
                                      "Please rephrase it, or use the structured forms.",
                                      interpreter=self.adapter.name, simulated=self.adapter.simulated)
        return self._process(ctx, intent, entities, self.adapter.name)

    # ------------------------------------------------------------------ shared pipeline
    def _process(self, ctx, intent: IntentProposal, entities: EntityProposal, source: str) -> ConversationResult:
        simulated = bool(self.adapter and source == self.adapter.name and self.adapter.simulated)
        ents = self.resolver.apply_defaults(intent.intent, dict(entities.mentions), ctx)
        proposal = v.validate_proposal(intent, EntityProposal(ents))
        if isinstance(proposal, v.Clarification):
            return self._clarify(ctx, proposal, source, simulated)
        proposal = v.ValidatedProposal(proposal.intent, proposal.entities, source)
        resolved = self.resolver.resolve(proposal, ctx)
        if isinstance(resolved, v.Clarification):
            return self._clarify(ctx, resolved, source, simulated, intent=proposal.intent, entities=proposal.entities)
        ctx.clarification = None
        ctx.last_intent = proposal.intent
        if not resolved.is_write:
            res = self.executor.execute_read(resolved.intent, resolved.args)
            return ConversationResult(res.kind, render_read(resolved.intent, res), interpreter=source,
                                      simulated=simulated, data=res.data)
        return self._prepare_write(ctx, resolved, source, simulated)

    def _prepare_write(self, ctx, cmd: ResolvedCommand, source: str, simulated: bool) -> ConversationResult:
        if cmd.intent == "verify_revision":
            # Pre-check with a read-only evaluation: a blocked / misconfigured gate never reaches confirmation.
            d = self.s.verification.current_decision(cmd.args["revision_id"])
            if d.configuration_error or not d.permitted:
                res = self.executor.execute_read("show_revision_status", cmd.args)
                head = "I can't verify this revision. No verification event was recorded.\n\n"
                from veribot.responses import render_gate
                return ConversationResult(res.kind, head + render_gate(res.data, res), interpreter=source,
                                          simulated=simulated, data=res.data)
        summary = self._summary(cmd)
        pending = self.dialogue.request_confirmation(ctx, cmd, summary, source)
        mins = max(1, round(self.dialogue.ttl_s / 60))
        text = f"{summary}\n\n**Confirm?** This confirmation expires in {mins} minutes. Nothing has been changed yet."
        return ConversationResult(OutcomeKind.PENDING_CONFIRMATION, text, pending_summary=summary,
                                  interpreter=source, simulated=simulated)

    @staticmethod
    def _summary(cmd: ResolvedCommand) -> str:
        a, L = cmd.args, cmd.labels
        if cmd.intent == "record_run":
            return f"I'll record a **{a['result']}** run for {L.get('test')} on {L.get('revision')}."
        if cmd.intent == "invalidate_run":
            return f"I'll mark run {L.get('run')} as **INVALID** (reason: {a['reason']})."
        if cmd.intent == "create_defect":
            return (f"I'll create a **{a['severity']}** defect \"{a['title']}\" in {L.get('project')}, "
                    f"linked to: {L.get('requirements')}.")
        if cmd.intent == "update_defect_status":
            return f"I'll set {L.get('defect')} to **{a['status']}**."
        if cmd.intent == "verify_revision":
            return (f"The current evidence passes for {L.get('revision')}: every mandatory test has a newest valid PASS "
                    "and no linked open critical/major defect blocks it. I'll record a **successful verification event**.")
        return "I'll make this change."

    # ------------------------------------------------------------------ clarification
    def _is_new_request(self, ctx, text: str, cl, same_intent_ok: bool = False) -> bool:
        """For free-text / constrained slots: does the reply look like a different, supported request?"""
        if self.adapter is None or len(text.split()) < 3:
            return False                                 # short replies are answers, not new requests
        if cl.slot in ("result", "severity", "status") and v.normalise_value(cl.slot, text.strip()) is not None:
            return False
        try:
            shared = SingleInference(self.adapter)
            intent = classify_intent(shared, text, ctx.summary())
        except (ModelUnavailable, v.MalformedModelOutput):
            return False
        return intent.intent in SUPPORTED_INTENTS and (same_intent_ok or intent.intent != cl.intent)

    def _clarify(self, ctx, c: v.Clarification, source: str, simulated: bool, intent: str | None = None,
                 entities: dict | None = None) -> ConversationResult:
        if c.unsupported:
            ctx.clarification = None
            return ConversationResult(OutcomeKind.UNSUPPORTED, c.question, interpreter=source, simulated=simulated)
        ctx.pending = None            # an unresolved/ambiguous request must never leave an older action armed
        ctx.clarification = PendingClarification(c.intent or intent or "", dict(c.entities or entities or {}),
                                                 c.missing_slot, c.question, [dict(o) for o in c.options], source)
        text = c.question
        if c.options:
            text += "\n\n" + "\n".join(f"{i}. {o['label']}" for i, o in enumerate(c.options, 1))
        return ConversationResult(OutcomeKind.CLARIFICATION, text, options=[dict(o) for o in c.options],
                                  interpreter=source, simulated=simulated)

    def _answer_clarification(self, ctx, text: str) -> ConversationResult | None:
        cl = ctx.clarification
        assert cl is not None
        value = None
        if cl.options:
            t = text.strip().lower()
            m = re.search(r"\b(\d+)\b", t)
            idx = int(m.group(1)) if m else next((n for w, n in _ORD.items() if re.search(rf"\b{w}\b", t)), None)
            if idx is not None:
                idx = len(cl.options) if idx == -1 else idx
                if 1 <= idx <= len(cl.options):
                    value = cl.options[idx - 1]["value"]
            if value is None:
                hits = [o for o in cl.options if t and (t in o["label"].lower() or
                        any(tok in o["label"].lower() for tok in re.findall(r"[a-z0-9-]{2,}", t)))]
                if len(hits) == 1:
                    value = hits[0]["value"]
            if value is None:
                return None            # not an answer to this question: treat as a fresh request
        else:
            if self._is_new_request(ctx, text, cl):
                ctx.clarification = None
                return None                          # the user moved on: handle it as a fresh request
            value = text.strip()
        ents = dict(cl.entities)
        ents[cl.slot] = value
        ctx.clarification = None
        # the clarification is validated as FRESH input: normal validation + re-resolution follow
        res = self._process(ctx, IntentProposal(cl.intent, 1.0, cl.source), EntityProposal(ents), cl.source)
        if (not cl.options and res.kind is OutcomeKind.CLARIFICATION and ctx.clarification is not None
                and ctx.clarification.slot == cl.slot and self._is_new_request(ctx, text, cl, same_intent_ok=True)):
            ctx.clarification = None                  # the reply did not resolve and is itself a request
            return None
        return res
