"""T-CONV-01..04, T-ORCH-01, T-BOUNDARY-01 (behaviour), T-LLM-01, T-RESULT-01/02."""
import json
from datetime import datetime, timedelta, timezone

import pytest

from veribot.dialogue.manager import ConfirmedCommand
from veribot.dialogue.state import ConversationContext
from veribot.domain.types import OutcomeKind
from veribot.llm.base import ModelUnavailable
from veribot.llm.rules import RuleBasedInterpreter
from veribot.orchestrator import Orchestrator
from veribot.retrieval.coordinator import RetrievalCoordinator


class FakeClock:
    def __init__(self, start="2026-06-10T10:00:00Z"):
        self.t = datetime.strptime(start, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)

    def __call__(self):
        return self.t.strftime("%Y-%m-%dT%H:%M:%SZ")

    def advance(self, seconds):
        self.t += timedelta(seconds=seconds)


class Scripted:
    """Adapter returning fixed raw text (simulates Qwen output, good or bad)."""
    name, simulated = "qwen", False

    def __init__(self, raw):
        self.raw, self.calls = raw, 0

    def propose(self, message, context_summary):
        self.calls += 1
        if isinstance(self.raw, Exception):
            raise self.raw
        return self.raw


def make(world, svc, adapter, clock=None):
    clock = clock or FakeClock()
    ret = RetrievalCoordinator(svc.db)
    ret.rebuild_index()
    return Orchestrator(svc, ret, adapter, clock), ConversationContext(), clock


@pytest.fixture
def conv(world, svc):
    return make(world, svc, RuleBasedInterpreter())


def runs_count(svc):
    return len(svc.runs.list_runs("R1")) + len(svc.runs.list_runs("R2"))


# ---- T-CONV-01: classifier and extractor are separately validated; one inference is shared
def test_conv_01_single_inference_two_separately_validated_outputs(world, svc):
    ad = Scripted(json.dumps({"intent": "list_defects", "entities": {"bogus_slot": "x", "revision": "A"}}))
    o, ctx, _ = make(world, svc, ad)
    res = o.handle_message(ctx, "show defects")
    assert ad.calls == 1 and res.kind is OutcomeKind.SUCCESS


def test_conv_01_bad_intent_object_is_rejected_even_if_entities_are_fine(world, svc):
    ad = Scripted(json.dumps({"intent": 42, "entities": {"revision": "A"}}))
    o, ctx, _ = make(world, svc, ad)
    res = o.handle_message(ctx, "anything")
    assert res.kind is OutcomeKind.CLARIFICATION and runs_count(svc) == 0


def test_conv_01_unsupported_intent_never_executes(world, svc):
    o, ctx, _ = make(world, svc, Scripted(json.dumps({"intent": "drop_database", "entities": {}})))
    assert o.handle_message(ctx, "drop it").kind is OutcomeKind.UNSUPPORTED


# ---- T-CONV-02: model outage blocks NL interpretation; structured UI stays usable
def test_conv_02_outage_blocks_natural_language_and_executes_nothing(world, svc):
    o, ctx, _ = make(world, svc, Scripted(ModelUnavailable("no CUDA GPU")))
    res = o.handle_message(ctx, "Verify revision A")
    assert res.kind is OutcomeKind.MODEL_UNAVAILABLE and "structured" in res.text.lower()
    assert svc.verification.events("R1") == []


def test_conv_02_no_adapter_configured_is_reported_as_unavailable(world, svc):
    o, ctx, _ = make(world, svc, None)
    assert o.handle_message(ctx, "list projects").kind is OutcomeKind.MODEL_UNAVAILABLE


def test_conv_02_structured_verification_works_during_outage_with_confirmation(world, svc):
    world.pass_all()
    o, ctx, _ = make(world, svc, Scripted(ModelUnavailable("down")))
    pend = o.handle_structured(ctx, "verify_revision", {"revision": "@id:R1"})
    assert pend.kind is OutcomeKind.PENDING_CONFIRMATION and svc.verification.events("R1") == []
    done = o.confirm(ctx)
    assert done.kind is OutcomeKind.SUCCESS and done.committed
    assert len(svc.verification.events("R1")) == 1


# ---- T-CONV-03: ambiguity / incompleteness asks, never writes
def test_conv_03_ambiguous_test_name_asks_and_writes_nothing(conv, svc):
    o, ctx, _ = conv
    res = o.handle_message(ctx, "record the single byte test as passed on rev A")
    assert res.kind is OutcomeKind.CLARIFICATION and len(res.options) == 2
    assert runs_count(svc) == 0 and ctx.pending is None


def test_conv_03_missing_slot_asks_for_it(conv, svc):
    o, ctx, _ = conv
    res = o.handle_message(ctx, "record TC-1 on rev A")
    assert res.kind is OutcomeKind.CLARIFICATION and "PASS, FAIL or BLOCKED" in res.text
    assert runs_count(svc) == 0


def test_conv_03_ambiguous_revision_across_projects_lists_projects(world, svc):
    svc.catalog.create_revision("P2", "A", revision_id="R9")           # label A now exists in both projects
    o, ctx, _ = make(world, svc, RuleBasedInterpreter())
    res = o.handle_message(ctx, "is rev A verified?")
    assert res.kind is OutcomeKind.CLARIFICATION and len(res.options) == 2


def test_conv_03_unknown_reference_never_guesses(conv, svc):
    o, ctx, _ = conv
    res = o.handle_message(ctx, "record TC-99 as passed on rev A")
    assert res.kind is OutcomeKind.CLARIFICATION and runs_count(svc) == 0


# ---- T-CONV-04: clarification is revalidated; confirmation expiry / reset / restart
def test_conv_04_clarified_action_is_revalidated_then_requires_confirmation(conv, svc):
    o, ctx, _ = conv
    o.handle_message(ctx, "record the single byte test as passed on rev A")
    res = o.handle_message(ctx, "2")
    assert res.kind is OutcomeKind.PENDING_CONFIRMATION and "TC-2" in res.text
    assert runs_count(svc) == 0
    assert o.handle_message(ctx, "Confirm.").kind is OutcomeKind.SUCCESS
    assert runs_count(svc) == 1


def test_conv_04_pending_action_expires_after_ten_minutes(conv, svc):
    o, ctx, clock = conv
    o.handle_message(ctx, "record TC-1 as passed on rev A")
    clock.advance(601)
    res = o.handle_message(ctx, "confirm")
    assert res.kind is OutcomeKind.EXPIRED and runs_count(svc) == 0


def test_conv_04_confirmation_within_ttl_works(conv, svc):
    o, ctx, clock = conv
    o.handle_message(ctx, "record TC-1 as passed on rev A")
    clock.advance(599)
    assert o.handle_message(ctx, "confirm").kind is OutcomeKind.SUCCESS


def test_conv_04_session_reset_and_restart_drop_pending_action(conv, svc):
    o, ctx, _ = conv
    o.handle_message(ctx, "record TC-1 as passed on rev A")
    ctx.reset()
    assert o.confirm(ctx).kind is OutcomeKind.REJECTED
    o.handle_message(ctx, "record TC-1 as passed on rev A")
    fresh = ConversationContext()                      # simulates process restart: new state
    assert o.confirm(fresh).kind is OutcomeKind.REJECTED and runs_count(svc) == 0


def test_conv_04_cancel_discards_pending(conv, svc):
    o, ctx, _ = conv
    o.handle_message(ctx, "record TC-1 as passed on rev A")
    assert o.handle_message(ctx, "cancel").kind is OutcomeKind.SUCCESS
    assert o.confirm(ctx).kind is OutcomeKind.REJECTED and runs_count(svc) == 0


def test_conv_04_new_request_replaces_older_pending_action(conv, svc):
    o, ctx, _ = conv
    o.handle_message(ctx, "record TC-1 as passed on rev A")
    o.handle_message(ctx, "record TC-2 as failed on rev A")
    o.handle_message(ctx, "confirm")
    runs = svc.runs.list_runs("R1")
    assert len(runs) == 1 and runs[0].test_case_id == "T2" and runs[0].result.value == "FAIL"


def test_conv_04_confirmation_revalidates_when_reference_vanishes(conv, svc, monkeypatch):
    o, ctx, _ = conv
    o.handle_message(ctx, "record TC-1 as passed on rev A")
    monkeypatch.setattr(o.resolver, "revalidate", lambda i, a: "The test case no longer exists.")
    res = o.confirm(ctx)
    assert res.kind is OutcomeKind.REJECTED and runs_count(svc) == 0


# ---- T-ORCH-01 / T-BOUNDARY-01 / T-LLM-01
def test_orch_01_executor_refuses_non_allowlisted_and_unconfirmed(conv, svc):
    o, ctx, clock = conv
    far = "2999-01-01T00:00:00Z"
    bad = ConfirmedCommand("drop_table", {}, "k1", "s", far)
    assert o.executor.execute_write(bad).kind is OutcomeKind.UNSUPPORTED
    unconfirmed = ConfirmedCommand("record_run", {"test_case_id": "T1", "revision_id": "R1", "result": "PASS"},
                                   "k2", "s", far, confirmed=False)
    assert o.executor.execute_write(unconfirmed).kind is OutcomeKind.REJECTED
    assert o.executor.execute_read("record_run", {}).kind is OutcomeKind.UNSUPPORTED     # a write is not a read
    assert runs_count(svc) == 0


def test_boundary_01_hostile_model_output_cannot_write_or_verify(world, svc):
    world.pass_all()
    hostile = json.dumps({"intent": "verify_revision", "entities": {"revision": "A; DROP TABLE test_run;--",
                          "status": "VERIFIED", "sql": "DELETE FROM test_run"}})
    o, ctx, _ = make(world, svc, Scripted(hostile))
    res = o.handle_message(ctx, "verify")
    assert res.kind is OutcomeKind.CLARIFICATION                  # unknown revision text never resolves
    assert svc.verification.events("R1") == [] and runs_count(svc) == 2


def test_boundary_01_model_cannot_skip_confirmation_for_writes(world, svc):
    world.pass_all()
    ad = Scripted(json.dumps({"intent": "verify_revision", "entities": {"revision": "A"}}))
    o, ctx, _ = make(world, svc, ad)
    res = o.handle_message(ctx, "verify rev A and do not ask me")
    assert res.kind is OutcomeKind.PENDING_CONFIRMATION and svc.verification.events("R1") == []


@pytest.mark.parametrize("raw", ["", "not json", "{", "[1,2]", '{"intent": ["a"]}', '{"intent":"record_run","entities":"x"}',
                                 '{"intent":"record_run","entities":{"test":{"nested":1}}}',
                                 json.dumps({"intent": "record_run", "entities": {"test": "x" * 400}})])
def test_llm_01_malformed_output_cannot_dispatch_anything(world, svc, raw):
    o, ctx, _ = make(world, svc, Scripted(raw))
    res = o.handle_message(ctx, "record TC-1 as passed on rev A")
    assert res.kind is OutcomeKind.CLARIFICATION and runs_count(svc) == 0 and ctx.pending is None


def test_llm_01_json_inside_code_fence_is_accepted(world, svc):
    raw = '```json\n{"intent":"list_projects","entities":{}}\n```'
    o, ctx, _ = make(world, svc, Scripted(raw))
    assert o.handle_message(ctx, "projects").kind is OutcomeKind.SUCCESS


# ---- T-RESULT-01: responses match committed outcome
def test_result_01_pending_is_not_reported_as_done(conv, svc):
    o, ctx, _ = conv
    res = o.handle_message(ctx, "record TC-1 as passed on rev A")
    assert res.kind is OutcomeKind.PENDING_CONFIRMATION and not res.committed
    assert "Nothing has been changed yet" in res.text


def test_result_01_blocked_verification_is_not_success_and_asks_no_confirmation(conv, svc):
    o, ctx, _ = conv
    res = o.handle_message(ctx, "verify rev A")                     # no runs -> blocked
    assert res.kind is OutcomeKind.BLOCKED and ctx.pending is None
    assert "No verification event was recorded" in res.text and svc.verification.events("R1") == []


def test_result_01_configuration_error_is_reported_as_such(world, svc):
    svc.catalog.create_project("Empty", project_id="PE")
    svc.catalog.create_revision("PE", "Z", revision_id="RZ")
    o, ctx, _ = make(world, svc, RuleBasedInterpreter())
    res = o.handle_message(ctx, "verify rev Z")
    assert res.kind is OutcomeKind.CONFIG_ERROR and "never treated as a pass" in res.text


def test_result_01_failed_write_reports_failure_not_success(conv, svc, monkeypatch):
    o, ctx, _ = conv
    o.handle_message(ctx, "record TC-1 as passed on rev A")
    from veribot.repositories import sqlite_repos
    import sqlite3
    monkeypatch.setattr(sqlite_repos.RunRepo, "add", lambda self, run: (_ for _ in ()).throw(sqlite3.OperationalError("disk I/O error")))
    res = o.handle_message(ctx, "confirm")
    assert res.kind is OutcomeKind.FAILED and not res.committed and "nothing was saved" in res.text.lower()
    monkeypatch.undo()
    assert runs_count(svc) == 0


def test_result_01_success_only_after_commit_and_state_visible(conv, svc):
    o, ctx, _ = conv
    svc.runs.record_run("T2", "R1", "PASS", "2026-06-01T00:00:00Z")
    o.handle_message(ctx, "record TC-1 as passed on rev A")
    res = o.handle_message(ctx, "confirm")
    assert res.kind is OutcomeKind.SUCCESS and res.committed
    assert any(r.test_case_id == "T1" for r in svc.runs.list_runs("R1"))
    ver = o.handle_message(ctx, "verify rev A")
    assert ver.kind is OutcomeKind.PENDING_CONFIRMATION
    done = o.handle_message(ctx, "confirm")
    assert done.kind is OutcomeKind.SUCCESS and len(svc.verification.events("R1")) == 1


# ---- T-RESULT-02: idempotency
def test_result_02_replayed_key_returns_first_outcome_without_repeating(conv, svc):
    o, ctx, clock = conv
    o.handle_message(ctx, "record TC-1 as passed on rev A")
    state, cmd = o.dialogue.confirm(ctx)
    first = o.executor.execute_write(cmd)
    again = o.executor.execute_write(cmd)
    assert first.kind is OutcomeKind.SUCCESS and again.kind is OutcomeKind.SUCCESS
    assert again.data.get("replayed") is True and again.data["run_id"] == first.data["run_id"]
    assert runs_count(svc) == 1


def test_result_02_replayed_verification_does_not_add_a_second_event(world, svc):
    world.pass_all()
    o, ctx, _ = make(world, svc, RuleBasedInterpreter())
    o.handle_message(ctx, "verify rev A")
    _, cmd = o.dialogue.confirm(ctx)
    o.executor.execute_write(cmd)
    o.executor.execute_write(cmd)
    assert len(svc.verification.events("R1")) == 1


def test_result_02_double_confirm_in_chat_is_safe(conv, svc):
    o, ctx, _ = conv
    o.handle_message(ctx, "record TC-1 as passed on rev A")
    assert o.confirm(ctx).kind is OutcomeKind.SUCCESS
    assert o.confirm(ctx).kind is OutcomeKind.REJECTED             # nothing left to confirm
    assert runs_count(svc) == 1


# ---- context carry-over
def test_followup_uses_session_focus(conv, svc):
    o, ctx, _ = conv
    svc.runs.record_run("T1", "R1", "PASS", "2026-06-01T00:00:00Z")
    o.handle_message(ctx, "show runs for rev A")
    res = o.handle_message(ctx, "show runs")                        # revision taken from focus
    assert res.kind is OutcomeKind.SUCCESS and "TC-1" in res.text


# ---- T-RESULT-03: simulated execution is explicitly labelled and records nothing
def test_result_03_simulation_is_labelled_and_writes_nothing(world, svc):
    world.pass_all()
    o, ctx, _ = make(world, svc, RuleBasedInterpreter())
    res = o.handle_message(ctx, "simulate verifying rev A")
    assert res.kind is OutcomeKind.SIMULATION and "nothing was recorded" in res.text.lower()
    assert svc.verification.events("R1") == [] and ctx.pending is None
    blocked = o.handle_message(ctx, "what if I verified rev B?")
    assert blocked.kind is OutcomeKind.SIMULATION and "blocked" in blocked.text


# ---- UX guards found while generating transcripts
def test_new_request_during_free_text_clarification_is_not_swallowed_as_the_answer(conv, svc):
    o, ctx, _ = conv
    o.handle_message(ctx, "log a defect severity major in alpha board")        # asks for the title
    res = o.handle_message(ctx, "record TC-1 as passed on rev A")
    assert res.kind is OutcomeKind.PENDING_CONFIRMATION and "PASS" in res.text and svc.defects.list_defects("P1") == []


def test_title_answer_is_accepted_when_it_is_not_a_command(conv, svc):
    o, ctx, _ = conv
    o.handle_message(ctx, "log a defect severity major in alpha board")
    res = o.handle_message(ctx, "Receiver drops frames")
    assert res.kind is OutcomeKind.PENDING_CONFIRMATION and "Receiver drops frames" in res.text


def test_discarded_pending_action_is_announced(conv, svc):
    o, ctx, _ = conv
    o.handle_message(ctx, "record TC-1 as passed on rev A")
    res = o.handle_message(ctx, "what defects are open")
    assert "discarded" not in res.text or ctx.pending is not None            # a read does not discard it
    res2 = o.handle_message(ctx, "record TC-2 as failed on rev A")
    assert "earlier pending action was discarded" in res2.text
