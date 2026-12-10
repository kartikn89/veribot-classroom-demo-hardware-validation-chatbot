from __future__ import annotations

import re

from veribot.common import Clock, new_id
from veribot.domain.types import Defect, DefectStatus, Severity
from veribot.errors import NotFound, ValidationRejected
from veribot.repositories.db import Database
from veribot.services import indexing


class DefectService:
    def __init__(self, db: Database, clock: Clock):
        self.db, self.clock = db, clock

    def create_defect(self, project_id: str, title: str, severity: str, requirement_ids: list[str],
                      description: str = "", key: str | None = None, status: str = "OPEN",
                      defect_id: str | None = None, uow=None) -> Defect:
        title = (title or "").strip()
        if not title:
            raise ValidationRejected("Defect title must not be empty.")
        try:
            sev, st = Severity(str(severity).upper()), DefectStatus(str(status).upper())
        except ValueError:
            raise ValidationRejected("Severity must be CRITICAL, MAJOR or MINOR; status OPEN, IN_PROGRESS, "
                                     "RESOLVED or CLOSED.") from None
        with self.db.scope(uow) as uow:
            if not uow.projects.get(project_id):
                raise NotFound("Project was not found.")
            existing = {d.key for d in uow.defects.list(project_id)}
            prefix, width, n = "DEF-", 3, 0
            for k in sorted(existing):
                m = re.match(r"^(.*?)(\d+)$", k)
                if m and int(m.group(2)) >= n:
                    prefix, width, n = m.group(1), len(m.group(2)), int(m.group(2))
            n += 1
            dkey = key or f"{prefix}{n:0{width}d}"
            while dkey in existing:
                n += 1
                dkey = f"{prefix}{n:0{width}d}"
            d = Defect(defect_id or new_id("def"), project_id, dkey, title, sev, st, description.strip(),
                       tuple(dict.fromkeys(requirement_ids)))
            uow.defects.add(d, self.clock())     # composite FK rejects cross-project requirements
            indexing.index_defect(uow, d)
            return uow.defects.get(d.defect_id)  # type: ignore[return-value]

    def update_status(self, defect_id: str, status: str, uow=None) -> Defect:
        try:
            st = DefectStatus(str(status).upper())
        except ValueError:
            raise ValidationRejected("Status must be OPEN, IN_PROGRESS, RESOLVED or CLOSED.") from None
        with self.db.scope(uow) as uow:
            if not uow.defects.get(defect_id):
                raise NotFound("Defect was not found.")
            uow.defects.set_status(defect_id, st, self.clock())
            d = uow.defects.get(defect_id)
            indexing.index_defect(uow, d)  # type: ignore[arg-type]
            return d  # type: ignore[return-value]

    def list_defects(self, project_id: str) -> list[Defect]:
        with self.db.read() as uow:
            return uow.defects.list(project_id)
