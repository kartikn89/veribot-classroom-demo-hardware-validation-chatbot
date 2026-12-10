"""Repository implementations. This is the ONLY module family that contains SQL."""
from __future__ import annotations

import hashlib
import json
import sqlite3
from typing import Iterable

from veribot.domain.types import (
    Defect, DefectStatus, Project, Requirement, RequirementTestLink, Revision, RunResult,
    Severity, TestCase, TestRun, Validity, VerificationEvent,
)
from veribot.errors import NotFound


class _Base:
    def __init__(self, conn: sqlite3.Connection):
        self.c = conn


class ProjectRepo(_Base):
    def add(self, p: Project, created_at: str) -> None:
        self.c.execute("INSERT INTO project(project_id,name,description,created_at) VALUES (?,?,?,?)",
                       (p.project_id, p.name, p.description, created_at))

    def get(self, project_id: str) -> Project | None:
        r = self.c.execute("SELECT * FROM project WHERE project_id=?", (project_id,)).fetchone()
        return Project(r["project_id"], r["name"], r["description"]) if r else None

    def list(self) -> list[Project]:
        return [Project(r["project_id"], r["name"], r["description"])
                for r in self.c.execute("SELECT * FROM project ORDER BY name")]


class RevisionRepo(_Base):
    @staticmethod
    def _row(r) -> Revision:
        return Revision(r["revision_id"], r["project_id"], r["label"], r["description"])

    def add(self, rev: Revision, created_at: str) -> None:
        self.c.execute("INSERT INTO revision(revision_id,project_id,label,description,created_at) VALUES (?,?,?,?,?)",
                       (rev.revision_id, rev.project_id, rev.label, rev.description, created_at))

    def get(self, revision_id: str) -> Revision | None:
        r = self.c.execute("SELECT * FROM revision WHERE revision_id=?", (revision_id,)).fetchone()
        return self._row(r) if r else None

    def list(self, project_id: str | None = None) -> list[Revision]:
        if project_id:
            rows = self.c.execute("SELECT * FROM revision WHERE project_id=? ORDER BY label", (project_id,))
        else:
            rows = self.c.execute("SELECT * FROM revision ORDER BY project_id, label")
        return [self._row(r) for r in rows]


class RequirementRepo(_Base):
    @staticmethod
    def _row(r) -> Requirement:
        return Requirement(r["requirement_id"], r["project_id"], r["req_key"], r["title"], r["description"])

    def add(self, q: Requirement, created_at: str) -> None:
        self.c.execute("INSERT INTO requirement(requirement_id,project_id,req_key,title,description,created_at) "
                       "VALUES (?,?,?,?,?,?)",
                       (q.requirement_id, q.project_id, q.key, q.title, q.description, created_at))

    def get(self, requirement_id: str) -> Requirement | None:
        r = self.c.execute("SELECT * FROM requirement WHERE requirement_id=?", (requirement_id,)).fetchone()
        return self._row(r) if r else None

    def list(self, project_id: str) -> list[Requirement]:
        return [self._row(r) for r in self.c.execute(
            "SELECT * FROM requirement WHERE project_id=? ORDER BY req_key", (project_id,))]


class TestCaseRepo(_Base):
    __test__ = False

    @staticmethod
    def _row(r) -> TestCase:
        return TestCase(r["test_case_id"], r["project_id"], r["test_key"], r["title"], r["description"])

    def add(self, t: TestCase, created_at: str) -> None:
        self.c.execute("INSERT INTO test_case(test_case_id,project_id,test_key,title,description,created_at) "
                       "VALUES (?,?,?,?,?,?)",
                       (t.test_case_id, t.project_id, t.key, t.title, t.description, created_at))

    def get(self, test_case_id: str) -> TestCase | None:
        r = self.c.execute("SELECT * FROM test_case WHERE test_case_id=?", (test_case_id,)).fetchone()
        return self._row(r) if r else None

    def list(self, project_id: str) -> list[TestCase]:
        return [self._row(r) for r in self.c.execute(
            "SELECT * FROM test_case WHERE project_id=? ORDER BY test_key", (project_id,))]


class LinkRepo(_Base):
    def add(self, project_id: str, requirement_id: str, test_case_id: str, is_mandatory: bool) -> None:
        self.c.execute("INSERT INTO requirement_test(requirement_id,test_case_id,project_id,is_mandatory) "
                       "VALUES (?,?,?,?)", (requirement_id, test_case_id, project_id, int(is_mandatory)))

    def list(self, project_id: str) -> list[RequirementTestLink]:
        return [RequirementTestLink(r["requirement_id"], r["test_case_id"], bool(r["is_mandatory"]))
                for r in self.c.execute("SELECT * FROM requirement_test WHERE project_id=? "
                                        "ORDER BY requirement_id, test_case_id", (project_id,))]


class RunRepo(_Base):
    @staticmethod
    def _row(r) -> TestRun:
        return TestRun(r["test_run_id"], r["project_id"], r["test_case_id"], r["revision_id"],
                       RunResult(r["result"]), Validity(r["validity"]), r["executed_at"], r["seq"],
                       r["summary"], r["evidence_ref"])

    _SELECT = "SELECT rowid AS seq, * FROM test_run"

    def add(self, run: TestRun) -> TestRun:
        self.c.execute(
            "INSERT INTO test_run(test_run_id,project_id,test_case_id,revision_id,result,validity,executed_at,"
            "summary,evidence_ref) VALUES (?,?,?,?,?,?,?,?,?)",
            (run.test_run_id, run.project_id, run.test_case_id, run.revision_id, run.result.value,
             run.validity.value, run.executed_at, run.summary, run.evidence_ref))
        return self.get(run.test_run_id)  # type: ignore[return-value]

    def get(self, test_run_id: str) -> TestRun | None:
        r = self.c.execute(f"{self._SELECT} WHERE test_run_id=?", (test_run_id,)).fetchone()
        return self._row(r) if r else None

    def list_for_revision(self, revision_id: str) -> list[TestRun]:
        return [self._row(r) for r in self.c.execute(
            f"{self._SELECT} WHERE revision_id=? ORDER BY executed_at, rowid", (revision_id,))]

    def list_for_test(self, test_case_id: str, revision_id: str | None = None) -> list[TestRun]:
        if revision_id:
            rows = self.c.execute(f"{self._SELECT} WHERE test_case_id=? AND revision_id=? "
                                  "ORDER BY executed_at, rowid", (test_case_id, revision_id))
        else:
            rows = self.c.execute(f"{self._SELECT} WHERE test_case_id=? ORDER BY executed_at, rowid",
                                  (test_case_id,))
        return [self._row(r) for r in rows]

    def invalidate(self, test_run_id: str, reason: str) -> bool:
        cur = self.c.execute("UPDATE test_run SET validity='INVALID', invalid_reason=? "
                             "WHERE test_run_id=? AND validity='VALID'", (reason, test_run_id))
        return cur.rowcount == 1

    def next_sequence_number(self) -> int:
        return self.c.execute("SELECT COUNT(*) FROM test_run").fetchone()[0] + 1


class DefectRepo(_Base):
    def _build(self, r) -> Defect:
        reqs = tuple(x[0] for x in self.c.execute(
            "SELECT requirement_id FROM defect_requirement WHERE defect_id=? ORDER BY requirement_id",
            (r["defect_id"],)))
        return Defect(r["defect_id"], r["project_id"], r["defect_key"], r["title"], Severity(r["severity"]),
                      DefectStatus(r["status"]), r["description"], reqs)

    def add(self, d: Defect, created_at: str) -> None:
        self.c.execute("INSERT INTO defect(defect_id,project_id,defect_key,title,description,severity,status,"
                       "created_at,updated_at) VALUES (?,?,?,?,?,?,?,?,?)",
                       (d.defect_id, d.project_id, d.key, d.title, d.description, d.severity.value,
                        d.status.value, created_at, created_at))
        for rid in d.requirement_ids:
            self.c.execute("INSERT INTO defect_requirement(defect_id,requirement_id,project_id) VALUES (?,?,?)",
                           (d.defect_id, rid, d.project_id))

    def get(self, defect_id: str) -> Defect | None:
        r = self.c.execute("SELECT * FROM defect WHERE defect_id=?", (defect_id,)).fetchone()
        return self._build(r) if r else None

    def list(self, project_id: str) -> list[Defect]:
        return [self._build(r) for r in self.c.execute(
            "SELECT * FROM defect WHERE project_id=? ORDER BY defect_key", (project_id,)).fetchall()]

    def set_status(self, defect_id: str, status: DefectStatus, updated_at: str) -> bool:
        cur = self.c.execute("UPDATE defect SET status=?, updated_at=? WHERE defect_id=?",
                             (status.value, updated_at, defect_id))
        return cur.rowcount == 1

    def next_key_number(self, project_id: str) -> int:
        return self.c.execute("SELECT COUNT(*) FROM defect WHERE project_id=?", (project_id,)).fetchone()[0] + 1


class EventRepo(_Base):
    def add(self, e: VerificationEvent) -> None:
        self.c.execute("INSERT INTO verification_event(event_id,project_id,revision_id,occurred_at,summary,actor) "
                       "VALUES (?,?,?,?,?,?)",
                       (e.event_id, e.project_id, e.revision_id, e.occurred_at, e.summary, e.actor))

    def list(self, revision_id: str) -> list[VerificationEvent]:
        return [VerificationEvent(r["event_id"], r["revision_id"], r["project_id"], r["occurred_at"],
                                  r["summary"], r["actor"])
                for r in self.c.execute("SELECT * FROM verification_event WHERE revision_id=? "
                                        "ORDER BY occurred_at, rowid", (revision_id,))]


class ExecLogRepo(_Base):
    def get(self, key: str) -> dict | None:
        r = self.c.execute("SELECT * FROM tool_execution_log WHERE idempotency_key=?", (key,)).fetchone()
        return dict(r) if r else None

    def put(self, key: str, session_id: str, operation: str, target: str, outcome: str, error_code: str,
            message: str, result: dict, created_at: str) -> None:
        self.c.execute(
            "INSERT INTO tool_execution_log(idempotency_key,session_id,operation,target,outcome,error_code,"
            "message,result_json,created_at) VALUES (?,?,?,?,?,?,?,?,?)",
            (key, session_id, operation, target, outcome, error_code, message,
             json.dumps(result, default=str), created_at))

    def count(self) -> int:
        return self.c.execute("SELECT COUNT(*) FROM tool_execution_log").fetchone()[0]


def text_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


class SearchRepo(_Base):
    """FTS5/BM25 index, embedding rows and index lifecycle."""

    def upsert_doc(self, source_type: str, source_id: str, project_id: str, text: str) -> bool:
        """Insert/refresh the document in doc table + FTS. Returns True if the text changed."""
        h = text_hash(text)
        old = self.c.execute("SELECT text_hash FROM search_doc WHERE source_type=? AND source_id=?",
                             (source_type, source_id)).fetchone()
        if old and old["text_hash"] == h:
            return False
        self.c.execute("DELETE FROM search_fts WHERE source_type=? AND source_id=?", (source_type, source_id))
        self.c.execute("DELETE FROM search_embedding WHERE source_type=? AND source_id=?", (source_type, source_id))
        self.c.execute("INSERT OR REPLACE INTO search_doc(source_type,source_id,project_id,text,text_hash) "
                       "VALUES (?,?,?,?,?)", (source_type, source_id, project_id, text, h))
        self.c.execute("INSERT INTO search_fts(text,source_type,source_id,project_id) VALUES (?,?,?,?)",
                       (text, source_type, source_id, project_id))
        return True

    def delete_doc(self, source_type: str, source_id: str) -> None:
        for sql in ("DELETE FROM search_fts WHERE source_type=? AND source_id=?",
                    "DELETE FROM search_embedding WHERE source_type=? AND source_id=?",
                    "DELETE FROM search_doc WHERE source_type=? AND source_id=?"):
            self.c.execute(sql, (source_type, source_id))

    def all_docs(self, project_id: str | None = None) -> list[dict]:
        if project_id:
            rows = self.c.execute("SELECT * FROM search_doc WHERE project_id=? ORDER BY source_type, source_id",
                                  (project_id,))
        else:
            rows = self.c.execute("SELECT * FROM search_doc ORDER BY source_type, source_id")
        return [dict(r) for r in rows]

    def fts_query(self, match_expr: str, project_id: str | None, limit: int) -> list[dict]:
        """BM25-ranked hits (best first). bm25() is lower-is-better in SQLite."""
        sql = ("SELECT source_type, source_id, bm25(search_fts) AS score FROM search_fts "
               "WHERE search_fts MATCH ?")
        args: list = [match_expr]
        if project_id:
            sql += " AND project_id = ?"
            args.append(project_id)
        sql += " ORDER BY score, source_id LIMIT ?"
        args.append(limit)
        return [dict(r) for r in self.c.execute(sql, args)]

    def put_embedding(self, source_type: str, source_id: str, model: str, dim: int, h: str, blob: bytes) -> None:
        self.c.execute("INSERT OR REPLACE INTO search_embedding(source_type,source_id,model,dim,text_hash,vector) "
                       "VALUES (?,?,?,?,?,?)", (source_type, source_id, model, dim, h, blob))

    def embeddings(self, model: str, project_id: str | None = None) -> list[dict]:
        sql = ("SELECT e.source_type, e.source_id, e.dim, e.vector FROM search_embedding e "
               "JOIN search_doc d ON d.source_type=e.source_type AND d.source_id=e.source_id "
               "AND d.text_hash=e.text_hash WHERE e.model=?")
        args: list = [model]
        if project_id:
            sql += " AND d.project_id=?"
            args.append(project_id)
        return [dict(r) for r in self.c.execute(sql + " ORDER BY e.source_type, e.source_id", args)]

    def docs_missing_embedding(self, model: str) -> list[dict]:
        return [dict(r) for r in self.c.execute(
            "SELECT d.* FROM search_doc d LEFT JOIN search_embedding e ON e.source_type=d.source_type "
            "AND e.source_id=d.source_id AND e.model=? AND e.text_hash=d.text_hash WHERE e.source_id IS NULL "
            "ORDER BY d.source_type, d.source_id", (model,))]


def ensure_found(obj, what: str):
    if obj is None:
        raise NotFound(f"{what} was not found.")
    return obj
