"""Verification policy (pure) and verify_revision (transactional).

Gate rules (docs/D2_Architecture/02_system_architecture.md):
  G0 zero configured mandatory tests            -> configuration error, never a pass
  G1 mandatory test has no VALID run for revision -> NOT_EXECUTED (blocks)
  G2 newest VALID run is FAIL / BLOCKED          -> TEST_FAILED / TEST_BLOCKED (blocks)
  G3 OPEN|IN_PROGRESS CRITICAL|MAJOR defect linked to a requirement of the project -> DEFECT_BLOCKS
Newest = greatest executed_at; ties are broken by insertion sequence (decision D-TIE, documented).
INVALID runs are ignored. MINOR / RESOLVED / CLOSED defects never block.
"""
from __future__ import annotations

from veribot.common import Clock, new_id
from veribot.domain.types import (
    BLOCKING_SEVERITIES, BLOCKING_STATUSES, Blocker, OutcomeKind, RunResult, TestStanding, Validity,
    VerificationDecision, VerificationEvent, VerificationEvidence, VerificationResult,
)
from veribot.errors import NotFound
from veribot.repositories.db import Database


def evaluate_verification(ev: VerificationEvidence) -> VerificationDecision:
    """Pure function: immutable evidence in, decision out. No SQL, no clock, no model."""
    pid = ev.revision.project_id
    tests = {t.test_case_id: t for t in ev.tests if t.project_id == pid}
    req_ids = {q.requirement_id for q in ev.requirements if q.project_id == pid}
    req_key = {q.requirement_id: q.key for q in ev.requirements}
    mandatory_ids = sorted({l.test_case_id for l in ev.links
                            if l.is_mandatory and l.test_case_id in tests and l.requirement_id in req_ids})

    if not mandatory_ids:
        b = Blocker("NO_MANDATORY_TESTS",
                    f"No mandatory tests are configured for project {pid}; verification cannot be evaluated "
                    "(configuration error).", (ev.revision.revision_id,))
        return VerificationDecision(ev.revision.revision_id, False, True, (b,), (), 0, 0)

    blockers: list[Blocker] = []
    standings: list[TestStanding] = []
    for tid in mandatory_ids:
        t = tests[tid]
        valid = [r for r in ev.runs if r.test_case_id == tid and r.revision_id == ev.revision.revision_id
                 and r.project_id == pid and r.validity is Validity.VALID]
        if not valid:
            standings.append(TestStanding(tid, t.key, "NOT_EXECUTED"))
            blockers.append(Blocker("NOT_EXECUTED", f"{t.key} has no valid run for {ev.revision.label}.", (tid,)))
            continue
        newest = max(valid, key=lambda r: (r.executed_at, r.seq))
        standings.append(TestStanding(tid, t.key, newest.result.value, newest.test_run_id, newest.executed_at))
        if newest.result is RunResult.FAIL:
            blockers.append(Blocker("TEST_FAILED", f"{t.key}: newest valid run {newest.test_run_id} FAILED.",
                                    (tid, newest.test_run_id)))
        elif newest.result is RunResult.BLOCKED:
            blockers.append(Blocker("TEST_BLOCKED", f"{t.key}: newest valid run {newest.test_run_id} is BLOCKED.",
                                    (tid, newest.test_run_id)))

    for d in ev.defects:
        if d.project_id != pid or d.severity not in BLOCKING_SEVERITIES or d.status not in BLOCKING_STATUSES:
            continue
        linked = [r for r in d.requirement_ids if r in req_ids]
        if linked:
            keys = ", ".join(req_key[r] for r in linked)
            blockers.append(Blocker("DEFECT_BLOCKS",
                                    f"{d.key} ({d.severity.value}, {d.status.value}) is linked to "
                                    f"{keys}: {d.title}", (d.defect_id, *linked)))

    passed = sum(1 for s in standings if s.status == "PASS")
    return VerificationDecision(ev.revision.revision_id, not blockers, False, tuple(blockers),
                                tuple(standings), len(mandatory_ids), passed)


def load_evidence(uow, revision_id: str) -> VerificationEvidence:
    rev = uow.revisions.get(revision_id)
    if not rev:
        raise NotFound("Revision was not found.")
    pid = rev.project_id
    return VerificationEvidence(rev, tuple(uow.links.list(pid)), tuple(uow.tests.list(pid)),
                                tuple(uow.requirements.list(pid)), tuple(uow.runs.list_for_revision(revision_id)),
                                tuple(uow.defects.list(pid)))


class VerificationService:
    def __init__(self, db: Database, clock: Clock):
        self.db, self.clock = db, clock

    def current_decision(self, revision_id: str) -> VerificationDecision:
        """Read-only dynamic evaluation of CURRENT evidence. Writes nothing."""
        with self.db.read() as uow:
            return evaluate_verification(load_evidence(uow, revision_id))

    def verify_revision(self, revision_id: str, actor: str = "", uow=None) -> VerificationResult:
        """BEGIN IMMEDIATE: load evidence, evaluate, and on success insert the event, one transaction.

        The writer lock is held from the first read to COMMIT, so no other writer can change runs or
        defects between evaluation and event insertion. Any failure rolls everything back.
        """
        with self.db.scope(uow) as uow:
            decision = evaluate_verification(load_evidence(uow, revision_id))
            if decision.configuration_error:
                return VerificationResult(decision, None, OutcomeKind.CONFIG_ERROR)
            if not decision.permitted:
                return VerificationResult(decision, None, OutcomeKind.BLOCKED)
            rev = uow.revisions.get(revision_id)
            event = VerificationEvent(new_id("vev"), revision_id, rev.project_id, self.clock(),  # type: ignore[union-attr]
                                      decision.summary(), actor)
            uow.events.add(event)
        return VerificationResult(decision, event, OutcomeKind.SUCCESS)

    def events(self, revision_id: str) -> list[VerificationEvent]:
        with self.db.read() as uow:
            return uow.events.list(revision_id)
