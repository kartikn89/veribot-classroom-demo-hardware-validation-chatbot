"""Allowlisted tool executor. Only typed, confirmed commands reach deterministic services.

Reads run directly. Writes need a ConfirmedCommand, are checked for expiry and idempotency inside the
SAME transaction as the change, and are reported as success only after COMMIT.
"""
from __future__ import annotations

import json

from veribot.common import Clock
from veribot.dialogue.manager import ConfirmedCommand
from veribot.domain.types import OperationResult, OutcomeKind, READ_INTENTS, WRITE_INTENTS
from veribot.errors import IntegrityRejected, NotFound, PersistenceFailure, RepositoryBusy, ValidationRejected
from veribot.retrieval.coordinator import RetrievalCoordinator
from veribot.services import Services
from veribot.common import parse_ts


class ToolExecutor:
    ALLOWED_READS = frozenset(READ_INTENTS)
    ALLOWED_WRITES = frozenset(WRITE_INTENTS)

    def __init__(self, services: Services, retrieval: RetrievalCoordinator, clock: Clock):
        self.s, self.retrieval, self.clock = services, retrieval, clock

    # ------------------------------------------------------------------ reads
    def execute_read(self, intent: str, args: dict) -> OperationResult:
        if intent not in self.ALLOWED_READS:
            return OperationResult(OutcomeKind.UNSUPPORTED, "That operation is not an allowed read.",
                                   error_code="NOT_ALLOWLISTED")
        try:
            return getattr(self, f"_r_{intent}")(args)
        except (NotFound, ValidationRejected) as exc:
            return OperationResult(OutcomeKind.REJECTED, str(exc), error_code=exc.code)
        except RepositoryBusy as exc:
            return OperationResult(OutcomeKind.FAILED, str(exc), error_code=exc.code)
        except PersistenceFailure as exc:
            return OperationResult(OutcomeKind.FAILED, str(exc), error_code=exc.code)

    def _r_list_projects(self, a):
        rows = [{"project_id": p.project_id, "name": p.name, "description": p.description}
                for p in self.s.catalog.list_projects()]
        return OperationResult(OutcomeKind.SUCCESS, f"{len(rows)} project(s).", {"projects": rows})

    def _r_list_revisions(self, a):
        revs = self.s.catalog.list_revisions(a.get("project_id"))
        names = {p.project_id: p.name for p in self.s.catalog.list_projects()}
        rows = [{"revision_id": r.revision_id, "label": r.label, "project": names.get(r.project_id, r.project_id),
                 "description": r.description} for r in revs]
        return OperationResult(OutcomeKind.SUCCESS, f"{len(rows)} revision(s).", {"revisions": rows})

    def _r_show_revision_status(self, a):
        rev = self.s.catalog.get_revision(a["revision_id"])
        d = self.s.verification.current_decision(a["revision_id"])
        events = self.s.verification.events(a["revision_id"])
        return OperationResult(OutcomeKind.CONFIG_ERROR if d.configuration_error else
                               (OutcomeKind.SUCCESS if d.permitted else OutcomeKind.BLOCKED),
                               d.summary(), {"revision": {"label": rev.label, "revision_id": rev.revision_id},
                                             "permitted": d.permitted, "configuration_error": d.configuration_error,
                                             "blockers": [{"code": b.code, "message": b.message} for b in d.blockers],
                                             "standings": [{"test": s.test_key, "status": s.status} for s in d.standings],
                                             "passed": d.mandatory_passed, "total": d.mandatory_total,
                                             "last_event": events[-1].occurred_at if events else None,
                                             "event_count": len(events)})

    def _r_simulate_verification(self, a):
        """Dry run: evaluates the real gate on current evidence but records NOTHING (explicit simulation)."""
        rev = self.s.catalog.get_revision(a["revision_id"])
        d = self.s.verification.current_decision(a["revision_id"])
        return OperationResult(OutcomeKind.SIMULATION, d.summary(),
                               {"revision": rev.label, "would_succeed": d.permitted, "configuration_error": d.configuration_error,
                                "blockers": [b.message for b in d.blockers]})

    def _r_list_runs(self, a):
        runs = self.s.runs.list_runs(a["revision_id"], a.get("test_case_id"))
        rev = self.s.catalog.get_revision(a["revision_id"])
        tests = {t.test_case_id: t for t in self.s.catalog.list_tests(rev.project_id)}
        rows = [{"run_id": r.test_run_id, "test": tests[r.test_case_id].key if r.test_case_id in tests else r.test_case_id,
                 "result": r.result.value, "validity": r.validity.value, "executed_at": r.executed_at,
                 "summary": r.summary} for r in runs]
        return OperationResult(OutcomeKind.SUCCESS, f"{len(rows)} run(s).", {"runs": rows, "revision": rev.label})

    def _r_list_defects(self, a):
        projects = [p for p in self.s.catalog.list_projects() if not a.get("project_id") or p.project_id == a["project_id"]]
        reqs = {q.requirement_id: q.key for p in projects for q in self.s.catalog.list_requirements(p.project_id)}
        rows = [{"key": d.key, "title": d.title, "severity": d.severity.value, "status": d.status.value,
                 "requirements": [reqs.get(r, r) for r in d.requirement_ids], "project": p.name}
                for p in projects for d in self.s.defects.list_defects(p.project_id)]
        return OperationResult(OutcomeKind.SUCCESS, f"{len(rows)} defect(s).", {"defects": rows})

    def _r_show_requirement(self, a):
        with self.s.db.read() as uow:
            q = uow.requirements.get(a["requirement_id"])
            if not q:
                raise NotFound("Requirement was not found.")
            links = [l for l in uow.links.list(q.project_id) if l.requirement_id == q.requirement_id]
            tests = {t.test_case_id: t for t in uow.tests.list(q.project_id)}
        return OperationResult(OutcomeKind.SUCCESS, q.title, {"requirement": {"key": q.key, "title": q.title,
                               "description": q.description, "tests": [{"key": tests[l.test_case_id].key,
                               "mandatory": l.is_mandatory} for l in links if l.test_case_id in tests]}})

    def _r_show_test_case(self, a):
        with self.s.db.read() as uow:
            t = uow.tests.get(a["test_case_id"])
            if not t:
                raise NotFound("Test case was not found.")
            links = [l for l in uow.links.list(t.project_id) if l.test_case_id == t.test_case_id]
            reqs = {q.requirement_id: q for q in uow.requirements.list(t.project_id)}
        return OperationResult(OutcomeKind.SUCCESS, t.title, {"test": {"key": t.key, "title": t.title,
                               "description": t.description, "requirements": [{"key": reqs[l.requirement_id].key,
                               "mandatory": l.is_mandatory} for l in links if l.requirement_id in reqs]}})

    def _r_search(self, a):
        r = self.retrieval.search(a["query"], a.get("project_id"), top_k=5)
        return OperationResult(OutcomeKind.SUCCESS, f"{len(r.hits)} result(s) ({r.mode}).",
                               {"mode": r.mode, "notes": r.notes, "hits": [
                                   {"type": h.source_type, "id": h.source_id, "key": h.key, "title": h.title,
                                    "ranks": h.ranks, "score": round(h.score, 5)} for h in r.hits]})

    # ------------------------------------------------------------------ writes
    def execute_write(self, cmd: ConfirmedCommand) -> OperationResult:
        if cmd.intent not in self.ALLOWED_WRITES:
            return OperationResult(OutcomeKind.UNSUPPORTED, "That operation is not an allowed write.",
                                   error_code="NOT_ALLOWLISTED")
        if not cmd.confirmed:
            return OperationResult(OutcomeKind.REJECTED, "Not confirmed; nothing was changed.", error_code="UNCONFIRMED")
        if parse_ts(self.clock()) >= parse_ts(cmd.expires_at):
            return OperationResult(OutcomeKind.EXPIRED, "The confirmation expired; nothing was changed. "
                                   "Please make the request again.", error_code="EXPIRED")
        try:
            with self.s.db.unit_of_work(write=True) as uow:
                prior = uow.exec_log.get(cmd.idempotency_key)
                if prior:                                   # duplicate key: return first outcome, do nothing
                    data = json.loads(prior["result_json"])
                    data["replayed"] = True
                    return OperationResult(OutcomeKind(prior["outcome"]), prior["message"], data, prior["error_code"])
                result = getattr(self, f"_w_{cmd.intent}")(cmd.args, uow, cmd.session_id)
                uow.exec_log.put(cmd.idempotency_key, cmd.session_id, cmd.intent, _target(cmd.args),
                                 result.kind.value, result.error_code, result.message, result.data, self.clock())
            return result                                    # reached only after COMMIT
        except RepositoryBusy as exc:                        # retryable: not logged, key stays reusable
            return OperationResult(OutcomeKind.FAILED, str(exc), error_code=exc.code)
        except (NotFound, ValidationRejected, IntegrityRejected) as exc:
            res = OperationResult(OutcomeKind.REJECTED, str(exc), error_code=exc.code)
        except PersistenceFailure as exc:
            res = OperationResult(OutcomeKind.FAILED, str(exc), error_code=exc.code)
        self._log_failure(cmd, res)
        return res

    def _log_failure(self, cmd: ConfirmedCommand, res: OperationResult) -> None:
        try:
            with self.s.db.unit_of_work(write=True) as uow:
                if not uow.exec_log.get(cmd.idempotency_key):
                    uow.exec_log.put(cmd.idempotency_key, cmd.session_id, cmd.intent, _target(cmd.args),
                                     res.kind.value, res.error_code, res.message, {}, self.clock())
        except Exception:                                    # noqa: BLE001  (audit is best-effort here)
            pass

    def _w_record_run(self, a, uow, sid):
        run = self.s.runs.record_run(a["test_case_id"], a["revision_id"], a["result"], None, a.get("summary", ""),
                                     uow=uow)
        return OperationResult(OutcomeKind.SUCCESS, f"Recorded {run.result.value} run {run.test_run_id}.",
                               {"run_id": run.test_run_id, "result": run.result.value, "executed_at": run.executed_at})

    def _w_invalidate_run(self, a, uow, sid):
        run = self.s.runs.invalidate_run(a["run_id"], a["reason"], uow=uow)
        return OperationResult(OutcomeKind.SUCCESS, f"Run {run.test_run_id} was marked INVALID.",
                               {"run_id": run.test_run_id})

    def _w_create_defect(self, a, uow, sid):
        d = self.s.defects.create_defect(a["project_id"], a["title"], a["severity"], a.get("requirement_ids", []),
                                         a.get("description", ""), uow=uow)
        return OperationResult(OutcomeKind.SUCCESS, f"Created defect {d.key} ({d.severity.value}, {d.status.value}).",
                               {"defect_id": d.defect_id, "key": d.key})

    def _w_update_defect_status(self, a, uow, sid):
        d = self.s.defects.update_status(a["defect_id"], a["status"], uow=uow)
        return OperationResult(OutcomeKind.SUCCESS, f"{d.key} is now {d.status.value}.",
                               {"defect_id": d.defect_id, "key": d.key, "status": d.status.value})

    def _w_verify_revision(self, a, uow, sid):
        res = self.s.verification.verify_revision(a["revision_id"], actor=sid, uow=uow)
        data = {"blockers": [b.message for b in res.decision.blockers], "summary": res.decision.summary()}
        if res.kind is OutcomeKind.SUCCESS:
            data["event_id"], data["occurred_at"] = res.event.event_id, res.event.occurred_at
            return OperationResult(OutcomeKind.SUCCESS, "Verification event recorded.", data)
        return OperationResult(res.kind, res.decision.summary(), data, "NO_MANDATORY_TESTS"
                               if res.kind is OutcomeKind.CONFIG_ERROR else "GATE_BLOCKED")


def _target(args: dict) -> str:
    return ",".join(str(args[k]) for k in ("revision_id", "test_case_id", "run_id", "defect_id", "project_id") if k in args)
