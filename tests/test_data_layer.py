"""T-DATA-01..04, T-TXN-01/02 (data integrity and transactions)."""
import sqlite3
import threading

import pytest

from veribot.domain.types import Severity
from veribot.errors import IntegrityRejected, NotFound, RepositoryBusy, ValidationRejected


# ---- T-DATA-01: entity persistence, ids, required FKs, retrieval
def test_data_01_entities_persist_and_are_retrievable(world, svc):
    assert svc.catalog.get_revision("R1").project_id == "P1"
    assert [r.label for r in svc.catalog.list_revisions("P1")] == ["A", "B"]
    assert {q.key for q in svc.catalog.list_requirements("P1")} == {"REQ-1", "REQ-2"}
    assert {t.key for t in svc.catalog.list_tests("P1")} == {"TC-1", "TC-2"}


def test_data_01_revision_requires_existing_project(svc):
    with pytest.raises(NotFound):
        svc.catalog.create_revision("NOPE", "A")


def test_foreign_keys_enabled_on_every_connection(db):
    for _ in range(2):
        conn = db.connect()
        assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        conn.close()


# ---- T-DATA-02: link uniqueness and cross-project rejection
def test_data_02_duplicate_link_rejected(world, svc):
    with pytest.raises(IntegrityRejected):
        svc.catalog.link_requirement_test("P1", "Q1", "T1", True)


def test_data_02_cross_project_link_rejected(world, svc):
    with pytest.raises(IntegrityRejected):
        svc.catalog.link_requirement_test("P1", "Q1", "T9", True)      # test from P2
    with pytest.raises(IntegrityRejected):
        svc.catalog.link_requirement_test("P1", "Q9", "T1", True)      # requirement from P2


def test_data_02_scoped_key_unique_per_project_but_reusable_across(world, svc):
    with pytest.raises(IntegrityRejected):
        svc.catalog.create_requirement("P1", "REQ-1", "dup")
    # P2 already uses REQ-1 with another title: allowed because keys are project-scoped


def test_data_02_defect_cannot_link_requirement_of_other_project(world, svc):
    with pytest.raises(IntegrityRejected):
        svc.defects.create_defect("P1", "Bad link", "MAJOR", ["Q9"])


# ---- T-DATA-03: run constraints and association
def test_data_03_run_associates_test_and_revision(world, svc):
    run = world.run("T1", "R1", "PASS", "2026-06-02T10:00:00Z")
    assert (run.test_case_id, run.revision_id, run.project_id) == ("T1", "R1", "P1")
    assert run.result.value == "PASS" and run.validity.value == "VALID" and run.seq >= 1


def test_data_03_run_rejects_cross_project_pair(world, svc):
    with pytest.raises(ValidationRejected):
        world.run("T9", "R1", "PASS", "2026-06-02T10:00:00Z")


def test_data_03_database_check_blocks_cross_project_run_even_if_service_bypassed(world, db):
    conn = db.connect()
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO test_run(test_run_id,project_id,test_case_id,revision_id,result,executed_at) "
                     "VALUES ('X','P1','T9','R1','PASS','2026-06-02T10:00:00Z')")
    conn.close()


@pytest.mark.parametrize("bad", ["", "pass!", "OK", None])
def test_data_03_invalid_result_rejected(world, bad):
    with pytest.raises(ValidationRejected):
        world.run("T1", "R1", bad, "2026-06-02T10:00:00Z")


def test_data_03_bad_timestamp_rejected(world):
    with pytest.raises(ValidationRejected):
        world.run("T1", "R1", "PASS", "yesterday")


def test_data_03_runs_are_append_only(world, db):
    run = world.run("T1", "R1", "PASS", "2026-06-02T10:00:00Z")
    conn = db.connect()
    with pytest.raises(sqlite3.DatabaseError):
        conn.execute("DELETE FROM test_run WHERE test_run_id=?", (run.test_run_id,))
    with pytest.raises(sqlite3.DatabaseError):
        conn.execute("UPDATE test_run SET result='FAIL' WHERE test_run_id=?", (run.test_run_id,))
    conn.close()


def test_data_03_invalidated_run_cannot_be_revalidated(world, svc, db):
    run = world.run("T1", "R1", "PASS", "2026-06-02T10:00:00Z")
    svc.runs.invalidate_run(run.test_run_id, "wrong bitstream")
    conn = db.connect()
    with pytest.raises(sqlite3.DatabaseError):
        conn.execute("UPDATE test_run SET validity='VALID' WHERE test_run_id=?", (run.test_run_id,))
    conn.close()
    with pytest.raises(ValidationRejected):
        svc.runs.invalidate_run(run.test_run_id, "again")


def test_data_03_verification_events_immutable(world, svc, db):
    world.pass_all()
    res = svc.verification.verify_revision("R1")
    conn = db.connect()
    with pytest.raises(sqlite3.DatabaseError):
        conn.execute("DELETE FROM verification_event WHERE event_id=?", (res.event.event_id,))
    conn.close()


# ---- T-DATA-04: invalid commands leave no partial writes
def test_data_04_defect_with_bad_link_rolls_back_whole_defect(world, svc):
    before = len(svc.defects.list_defects("P1"))
    with pytest.raises(IntegrityRejected):
        svc.defects.create_defect("P1", "Half written?", "MAJOR", ["Q1", "Q9"])
    assert len(svc.defects.list_defects("P1")) == before


@pytest.mark.parametrize("sev", ["SEVERE", "", "trivial"])
def test_data_04_invalid_severity_rejected(world, svc, sev):
    with pytest.raises(ValidationRejected):
        svc.defects.create_defect("P1", "x", sev, [])


def test_data_04_empty_title_rejected(world, svc):
    with pytest.raises(ValidationRejected):
        svc.defects.create_defect("P1", "  ", "MAJOR", [])


def test_defect_status_update_and_validation(world, svc):
    d = svc.defects.create_defect("P1", "Odd parity", "major", ["Q1"])
    assert d.severity is Severity.MAJOR and d.status.value == "OPEN"
    assert svc.defects.update_status(d.defect_id, "resolved").status.value == "RESOLVED"
    with pytest.raises(ValidationRejected):
        svc.defects.update_status(d.defect_id, "DONE")
    with pytest.raises(NotFound):
        svc.defects.update_status("nope", "OPEN")


# ---- T-TXN-01: atomic evaluation + event
def test_txn_01_event_failure_rolls_back_and_is_not_success(world, svc, monkeypatch):
    world.pass_all()
    from veribot.repositories import sqlite_repos

    def boom(self, e):
        raise sqlite3.IntegrityError("simulated event write failure")

    monkeypatch.setattr(sqlite_repos.EventRepo, "add", boom)
    with pytest.raises(IntegrityRejected):
        svc.verification.verify_revision("R1")
    monkeypatch.undo()
    assert svc.verification.events("R1") == []


# ---- T-TXN-02: concurrent writer cannot change evidence inside the verification unit-of-work
def test_txn_02_writer_lock_blocks_concurrent_evidence_change(world, svc, db):
    world.pass_all()
    errors = []

    with db.unit_of_work(write=True) as uow:           # this is what verify_revision holds
        uow.runs.list_for_revision("R1")

        def other_writer():
            try:
                svc.runs.record_run("T1", "R1", "FAIL", "2026-06-03T10:00:00Z")
            except Exception as exc:                    # noqa: BLE001
                errors.append(exc)

        th = threading.Thread(target=other_writer)
        th.start()
        th.join()
    assert len(errors) == 1 and isinstance(errors[0], RepositoryBusy)
    # After the lock is released the writer succeeds.
    svc.runs.record_run("T1", "R1", "FAIL", "2026-06-03T10:00:00Z")


def test_txn_02_busy_verification_returns_retryable_error_without_event(world, svc, db):
    world.pass_all()
    with db.unit_of_work(write=True):
        with pytest.raises(RepositoryBusy):
            svc.verification.verify_revision("R1")
    assert svc.verification.events("R1") == []
