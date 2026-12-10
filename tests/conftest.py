import itertools
from datetime import datetime, timedelta, timezone

import pytest

from veribot.repositories.db import Database
from veribot.services import Services


def make_clock(start="2026-06-01T10:00:00Z"):
    t0 = datetime.strptime(start, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    counter = itertools.count()
    return lambda: (t0 + timedelta(seconds=next(counter))).strftime("%Y-%m-%dT%H:%M:%SZ")


@pytest.fixture
def db(tmp_path):
    d = Database(tmp_path / "t.sqlite3", busy_timeout_s=0.3)
    d.initialise()
    return d


@pytest.fixture
def svc(db):
    return Services.create(db, make_clock())


class World:
    """Small two-project fixture: P1 (gate under test) and P2 (for cross-project checks)."""

    def __init__(self, svc):
        c = svc.catalog
        self.svc = svc
        self.p1 = c.create_project("Alpha Board", project_id="P1")
        self.p2 = c.create_project("Beta Board", project_id="P2")
        self.r1 = c.create_revision("P1", "A", revision_id="R1")
        self.r2 = c.create_revision("P1", "B", revision_id="R2")
        self.q1 = c.create_requirement("P1", "REQ-1", "Transmit data", "TX frames", "Q1")
        self.q2 = c.create_requirement("P1", "REQ-2", "Receive data", "RX frames", "Q2")
        self.t1 = c.create_test_case("P1", "TC-1", "Transmit single byte", test_case_id="T1")
        self.t2 = c.create_test_case("P1", "TC-2", "Receive single byte", test_case_id="T2")
        c.link_requirement_test("P1", "Q1", "T1", True)
        c.link_requirement_test("P1", "Q2", "T2", True)
        self.q_other = c.create_requirement("P2", "REQ-1", "Other project req", requirement_id="Q9")
        self.t_other = c.create_test_case("P2", "TC-1", "Other project test", test_case_id="T9")

    def run(self, test, rev, result, at, **kw):
        return self.svc.runs.record_run(test, rev, result, at, **kw)

    def pass_all(self, rev="R1", at="2026-06-02T10:00:00Z"):
        self.run("T1", rev, "PASS", at)
        self.run("T2", rev, "PASS", at)


@pytest.fixture
def world(svc):
    return World(svc)
