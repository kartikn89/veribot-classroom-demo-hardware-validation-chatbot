"""Test-run recording. Runs are append-only; corrections are made by invalidating a run."""
from __future__ import annotations

from veribot.common import Clock, new_id, parse_ts
from veribot.domain.types import RunResult, TestRun, Validity
from veribot.errors import NotFound, ValidationRejected
from veribot.repositories.db import Database


class RunService:
    def __init__(self, db: Database, clock: Clock):
        self.db, self.clock = db, clock

    def record_run(self, test_case_id: str, revision_id: str, result: str, executed_at: str | None = None,
                   summary: str = "", evidence_ref: str = "", run_id: str | None = None, uow=None) -> TestRun:
        try:
            res = RunResult(str(result).upper())
        except ValueError:
            raise ValidationRejected("Result must be PASS, FAIL or BLOCKED.") from None
        when = executed_at or self.clock()
        try:
            parse_ts(when)
        except ValueError:
            raise ValidationRejected("Timestamp must look like 2026-01-31T14:05:00Z (UTC).") from None
        with self.db.scope(uow) as uow:
            test = uow.tests.get(test_case_id)
            rev = uow.revisions.get(revision_id)
            if not test:
                raise NotFound("Test case was not found.")
            if not rev:
                raise NotFound("Revision was not found.")
            if test.project_id != rev.project_id:
                raise ValidationRejected("The test case and the revision belong to different projects.")
            run = TestRun(run_id or new_id("run"), rev.project_id, test_case_id, revision_id, res,
                          Validity.VALID, when, 0, summary.strip(), evidence_ref.strip())
            return uow.runs.add(run)

    def invalidate_run(self, test_run_id: str, reason: str, uow=None) -> TestRun:
        reason = (reason or "").strip()
        if not reason:
            raise ValidationRejected("A reason is required to invalidate a run.")
        with self.db.scope(uow) as uow:
            run = uow.runs.get(test_run_id)
            if not run:
                raise NotFound("Test run was not found.")
            if run.validity is Validity.INVALID:
                raise ValidationRejected("That run is already invalidated.")
            uow.runs.invalidate(test_run_id, reason)
            return uow.runs.get(test_run_id)  # type: ignore[return-value]

    def list_runs(self, revision_id: str, test_case_id: str | None = None) -> list[TestRun]:
        with self.db.read() as uow:
            if test_case_id:
                return uow.runs.list_for_test(test_case_id, revision_id)
            return uow.runs.list_for_revision(revision_id)
