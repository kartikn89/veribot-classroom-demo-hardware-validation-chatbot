"""Application services container."""
from __future__ import annotations

from dataclasses import dataclass

from veribot.common import Clock, utc_now
from veribot.repositories.db import Database
from veribot.services.catalog import CatalogService
from veribot.services.defects import DefectService
from veribot.services.runs import RunService
from veribot.services.verification import VerificationService


@dataclass
class Services:
    db: Database
    clock: Clock
    catalog: CatalogService
    runs: RunService
    defects: DefectService
    verification: VerificationService

    @classmethod
    def create(cls, db: Database, clock: Clock = utc_now) -> "Services":
        return cls(db, clock, CatalogService(db, clock), RunService(db, clock), DefectService(db, clock),
                   VerificationService(db, clock))
