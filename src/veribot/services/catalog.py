"""Deterministic services for projects, revisions, requirements, tests and links."""
from __future__ import annotations

from veribot.common import Clock, new_id
from veribot.domain.types import Project, Requirement, Revision, TestCase
from veribot.errors import NotFound, ValidationRejected
from veribot.repositories.db import Database
from veribot.services import indexing


def _need(value: str, name: str) -> str:
    value = (value or "").strip()
    if not value:
        raise ValidationRejected(f"{name} must not be empty.")
    return value


class CatalogService:
    def __init__(self, db: Database, clock: Clock):
        self.db, self.clock = db, clock

    # ------------------------------------------------------------------ writes
    def create_project(self, name: str, description: str = "", project_id: str | None = None) -> Project:
        p = Project(project_id or new_id("prj"), _need(name, "Project name"), description.strip())
        with self.db.unit_of_work() as uow:
            uow.projects.add(p, self.clock())
        return p

    def create_revision(self, project_id: str, label: str, description: str = "",
                        revision_id: str | None = None) -> Revision:
        r = Revision(revision_id or new_id("rev"), project_id, _need(label, "Revision label"), description.strip())
        with self.db.unit_of_work() as uow:
            if not uow.projects.get(project_id):
                raise NotFound("Project was not found.")
            uow.revisions.add(r, self.clock())
            indexing.index_revision(uow, r)
        return r

    def create_requirement(self, project_id: str, key: str, title: str, description: str = "",
                           requirement_id: str | None = None) -> Requirement:
        q = Requirement(requirement_id or new_id("req"), project_id, _need(key, "Requirement key"),
                        _need(title, "Requirement title"), description.strip())
        with self.db.unit_of_work() as uow:
            if not uow.projects.get(project_id):
                raise NotFound("Project was not found.")
            uow.requirements.add(q, self.clock())
            indexing.index_requirement(uow, q)
        return q

    def create_test_case(self, project_id: str, key: str, title: str, description: str = "",
                         test_case_id: str | None = None) -> TestCase:
        t = TestCase(test_case_id or new_id("tc"), project_id, _need(key, "Test key"),
                     _need(title, "Test title"), description.strip())
        with self.db.unit_of_work() as uow:
            if not uow.projects.get(project_id):
                raise NotFound("Project was not found.")
            uow.tests.add(t, self.clock())
            indexing.index_test(uow, t)
        return t

    def link_requirement_test(self, project_id: str, requirement_id: str, test_case_id: str,
                              is_mandatory: bool = True) -> None:
        """Composite FKs reject a link whose requirement or test is from another project."""
        with self.db.unit_of_work() as uow:
            uow.links.add(project_id, requirement_id, test_case_id, is_mandatory)

    # ------------------------------------------------------------------ reads
    def list_projects(self) -> list[Project]:
        with self.db.read() as uow:
            return uow.projects.list()

    def list_revisions(self, project_id: str | None = None) -> list[Revision]:
        with self.db.read() as uow:
            return uow.revisions.list(project_id)

    def get_revision(self, revision_id: str) -> Revision:
        with self.db.read() as uow:
            r = uow.revisions.get(revision_id)
        if not r:
            raise NotFound("Revision was not found.")
        return r

    def list_requirements(self, project_id: str) -> list[Requirement]:
        with self.db.read() as uow:
            return uow.requirements.list(project_id)

    def list_tests(self, project_id: str) -> list[TestCase]:
        with self.db.read() as uow:
            return uow.tests.list(project_id)

    def list_links(self, project_id: str):
        with self.db.read() as uow:
            return uow.links.list(project_id)
