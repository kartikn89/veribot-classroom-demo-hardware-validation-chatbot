"""T-GATE-01..08: the deterministic verification gate."""
import pytest

from veribot.domain.types import OutcomeKind
from veribot.services.verification import evaluate_verification, load_evidence


def codes(decision):
    return [b.code for b in decision.blockers]


def test_gate_01_zero_mandatory_tests_is_configuration_error(svc):
    svc.catalog.create_project("Empty", project_id="PE")
    svc.catalog.create_revision("PE", "A", revision_id="RE")
    res = svc.verification.verify_revision("RE")
    assert res.kind is OutcomeKind.CONFIG_ERROR and res.event is None
    assert codes(res.decision) == ["NO_MANDATORY_TESTS"] and not res.decision.permitted


def test_gate_01_only_optional_links_is_still_configuration_error(world, svc):
    svc.catalog.create_project("Opt", project_id="PO")
    svc.catalog.create_revision("PO", "A", revision_id="RO")
    svc.catalog.create_requirement("PO", "R", "r", requirement_id="QO")
    svc.catalog.create_test_case("PO", "T", "t", test_case_id="TO")
    svc.catalog.link_requirement_test("PO", "QO", "TO", False)
    assert svc.verification.current_decision("RO").configuration_error


def test_gate_02_no_valid_run_blocks_as_incomplete(world, svc):
    world.run("T1", "R1", "PASS", "2026-06-02T10:00:00Z")           # T2 never run
    d = svc.verification.current_decision("R1")
    assert not d.permitted and codes(d) == ["NOT_EXECUTED"]


def test_gate_02_only_invalidated_runs_blocks(world, svc):
    r = world.run("T1", "R1", "PASS", "2026-06-02T10:00:00Z")
    world.run("T2", "R1", "PASS", "2026-06-02T10:00:00Z")
    svc.runs.invalidate_run(r.test_run_id, "bad setup")
    assert codes(svc.verification.current_decision("R1")) == ["NOT_EXECUTED"]


def test_gate_03_newest_valid_pass_satisfies_and_later_fail_overrides(world, svc):
    world.run("T1", "R1", "FAIL", "2026-06-02T10:00:00Z")
    world.run("T1", "R1", "PASS", "2026-06-03T10:00:00Z")           # retest passes
    world.run("T2", "R1", "PASS", "2026-06-03T10:00:00Z")
    assert svc.verification.current_decision("R1").permitted
    world.run("T1", "R1", "FAIL", "2026-06-04T10:00:00Z")           # newer valid FAIL overrides
    assert codes(svc.verification.current_decision("R1")) == ["TEST_FAILED"]


def test_gate_03_newer_blocked_overrides_pass(world, svc):
    world.pass_all()
    world.run("T2", "R1", "BLOCKED", "2026-06-05T10:00:00Z")
    assert codes(svc.verification.current_decision("R1")) == ["TEST_BLOCKED"]


def test_gate_03_equal_timestamps_use_insertion_order_tiebreak(world, svc):
    world.run("T1", "R1", "PASS", "2026-06-02T10:00:00Z")
    world.run("T1", "R1", "FAIL", "2026-06-02T10:00:00Z")           # same instant, inserted later
    world.run("T2", "R1", "PASS", "2026-06-02T10:00:00Z")
    assert codes(svc.verification.current_decision("R1")) == ["TEST_FAILED"]


def test_gate_04_invalid_newer_run_is_ignored(world, svc):
    world.pass_all(at="2026-06-02T10:00:00Z")
    bad = world.run("T1", "R1", "FAIL", "2026-06-09T10:00:00Z")
    assert not svc.verification.current_decision("R1").permitted
    svc.runs.invalidate_run(bad.test_run_id, "mis-recorded")
    assert svc.verification.current_decision("R1").permitted


def test_gate_05_other_revision_runs_do_not_count(world, svc):
    world.pass_all(rev="R1")
    assert svc.verification.current_decision("R1").permitted
    d = svc.verification.current_decision("R2")                    # no runs on R2
    assert codes(d) == ["NOT_EXECUTED", "NOT_EXECUTED"]


def test_gate_05_other_project_links_and_tests_never_count(world, svc):
    world.pass_all()
    svc.catalog.link_requirement_test("P2", "Q9", "T9", True)      # mandatory in P2 only
    assert svc.verification.current_decision("R1").permitted       # P1 revision unaffected


def test_gate_05_optional_link_is_not_part_of_the_gate(world, svc):
    t3 = svc.catalog.create_test_case("P1", "TC-3", "Optional extra", test_case_id="T3")
    svc.catalog.link_requirement_test("P1", "Q1", "T3", False)
    world.pass_all()
    d = svc.verification.current_decision("R1")
    assert d.permitted and d.mandatory_total == 2


def test_gate_05_test_mandatory_through_any_mandatory_link(world, svc):
    svc.catalog.link_requirement_test("P1", "Q2", "T1", False)     # extra optional link to T1
    world.run("T2", "R1", "PASS", "2026-06-02T10:00:00Z")
    assert codes(svc.verification.current_decision("R1")) == ["NOT_EXECUTED"]   # T1 still mandatory via Q1


@pytest.mark.parametrize("sev,status,blocks", [
    ("CRITICAL", "OPEN", True), ("MAJOR", "OPEN", True), ("CRITICAL", "IN_PROGRESS", True),
    ("MAJOR", "IN_PROGRESS", True), ("MINOR", "OPEN", False), ("MINOR", "IN_PROGRESS", False),
    ("MAJOR", "RESOLVED", False), ("CRITICAL", "CLOSED", False),
])
def test_gate_06_defect_blocking_matrix(world, svc, sev, status, blocks):
    world.pass_all()
    svc.defects.create_defect("P1", "defect", sev, ["Q1"], status=status)
    d = svc.verification.current_decision("R1")
    assert d.permitted is (not blocks)
    assert (codes(d) == ["DEFECT_BLOCKS"]) is blocks


def test_gate_06_defect_without_linked_requirement_does_not_block(world, svc):
    world.pass_all()
    svc.defects.create_defect("P1", "unlinked", "CRITICAL", [])
    assert svc.verification.current_decision("R1").permitted


def test_gate_06_defect_in_other_project_does_not_block(world, svc):
    world.pass_all()
    svc.defects.create_defect("P2", "other project", "CRITICAL", ["Q9"])
    assert svc.verification.current_decision("R1").permitted


def test_gate_07_new_defect_and_invalidation_take_effect_immediately_history_kept(world, svc):
    world.pass_all()
    first = svc.verification.verify_revision("R1")
    assert first.kind is OutcomeKind.SUCCESS
    d = svc.defects.create_defect("P1", "regression", "MAJOR", ["Q1"])
    assert not svc.verification.current_decision("R1").permitted          # current status changed
    assert len(svc.verification.events("R1")) == 1                        # history not erased
    svc.defects.update_status(d.defect_id, "CLOSED")
    assert svc.verification.current_decision("R1").permitted


def test_gate_07_invalidating_sole_valid_pass_blocks_but_earlier_valid_pass_may_remain(world, svc):
    world.run("T2", "R1", "PASS", "2026-06-02T10:00:00Z")
    sole = world.run("T1", "R1", "PASS", "2026-06-02T10:00:00Z")
    svc.runs.invalidate_run(sole.test_run_id, "x")
    assert codes(svc.verification.current_decision("R1")) == ["NOT_EXECUTED"]
    # Variant: earlier valid PASS, newer PASS invalidated -> earlier one becomes authoritative
    world2_old = world.run("T1", "R2", "PASS", "2026-06-02T10:00:00Z")
    world.run("T2", "R2", "PASS", "2026-06-02T10:00:00Z")
    newer = world.run("T1", "R2", "PASS", "2026-06-03T10:00:00Z")
    svc.runs.invalidate_run(newer.test_run_id, "x")
    d = svc.verification.current_decision("R2")
    assert d.permitted and any(s.run_id == world2_old.test_run_id for s in d.standings)


def test_gate_08_success_writes_event_blocked_does_not(world, svc):
    blocked = svc.verification.verify_revision("R1")
    assert blocked.kind is OutcomeKind.BLOCKED and blocked.event is None
    assert svc.verification.events("R1") == []
    world.pass_all()
    ok = svc.verification.verify_revision("R1", actor="session-1")
    assert ok.kind is OutcomeKind.SUCCESS and ok.event.actor == "session-1"
    assert [e.event_id for e in svc.verification.events("R1")] == [ok.event.event_id]


def test_gate_08_verifying_twice_records_two_events_both_history(world, svc):
    world.pass_all()
    svc.verification.verify_revision("R1")
    svc.verification.verify_revision("R1")
    assert len(svc.verification.events("R1")) == 2


def test_verify_unknown_revision_is_not_found(svc):
    from veribot.errors import NotFound
    with pytest.raises(NotFound):
        svc.verification.verify_revision("nope")


def test_evaluator_is_pure_over_immutable_evidence(world, svc):
    world.pass_all()
    with svc.db.read() as uow:
        ev = load_evidence(uow, "R1")
    a, b = evaluate_verification(ev), evaluate_verification(ev)
    assert a == b and a.permitted
    with pytest.raises(Exception):
        ev.revision.label = "tampered"          # frozen dataclass
