"""Builds the searchable text for each source record and keeps the lexical index in step.

FTS5 rows are written in the SAME transaction as the source change. Embedding rows are
invalidated by the same call and recomputed lazily on CPU by the retrieval coordinator.
"""
from __future__ import annotations

from veribot.domain.types import Defect, Requirement, Revision, TestCase


def _clean(*parts: str) -> str:
    return " ".join(p.strip() for p in parts if p and p.strip())


def index_requirement(uow, q: Requirement) -> None:
    uow.search.upsert_doc("requirement", q.requirement_id, q.project_id, _clean(q.key, q.title, q.description))


def index_test(uow, t: TestCase) -> None:
    uow.search.upsert_doc("test_case", t.test_case_id, t.project_id, _clean(t.key, t.title, t.description))


def index_defect(uow, d: Defect) -> None:
    uow.search.upsert_doc("defect", d.defect_id, d.project_id,
                          _clean(d.key, d.title, d.description, d.severity.value, d.status.value))


def index_revision(uow, r: Revision) -> None:
    uow.search.upsert_doc("revision", r.revision_id, r.project_id, _clean(r.label, r.description))
