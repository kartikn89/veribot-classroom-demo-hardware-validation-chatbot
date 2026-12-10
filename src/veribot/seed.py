"""Load a project dataset from JSON through the normal services (idempotent).

The same JSON schema is used for the synthetic demo data and for the group's real D1
requirements (docs/D1_Requirements/README.md). Everything goes through services, so the
same validation and composite-FK project checks apply to seed data.
"""
from __future__ import annotations

import json
from pathlib import Path

from veribot.repositories.db import Database
from veribot.services import Services
from veribot.services import indexing  # noqa: F401  (documented dependency of services)


def seed_from_json(services: Services, path: str | Path) -> dict[str, int]:
    """Load one dataset ({"project":...}) or several ({"datasets":[...]})."""
    doc = json.loads(Path(path).read_text(encoding="utf-8"))
    totals: dict[str, int] = {}
    for data in doc.get("datasets", [doc]):
        for k, v in _load_dataset(services, data).items():
            totals[k] = totals.get(k, 0) + v
    return totals


def _load_dataset(services: Services, data: dict) -> dict[str, int]:
    p = data["project"]
    if any(x.project_id == p["project_id"] for x in services.catalog.list_projects()):
        return {"skipped": 1}
    c, r, d = services.catalog, services.runs, services.defects
    pid = p["project_id"]
    c.create_project(p["name"], p.get("description", ""), pid)
    for x in data["revisions"]:
        c.create_revision(pid, x["label"], x.get("description", ""), x["revision_id"])
    for x in data["requirements"]:
        c.create_requirement(pid, x["key"], x["title"], x.get("description", ""), x["requirement_id"])
    for x in data["tests"]:
        c.create_test_case(pid, x["key"], x["title"], x.get("description", ""), x["test_case_id"])
    for x in data["links"]:
        c.link_requirement_test(pid, x["requirement_id"], x["test_case_id"], x.get("mandatory", True))
    for x in data["runs"]:
        r.record_run(x["test_case_id"], x["revision_id"], x["result"], x["executed_at"], x.get("summary", ""),
                     x.get("evidence_ref", ""), x["test_run_id"])
        if not x.get("valid", True):
            r.invalidate_run(x["test_run_id"], x.get("invalid_reason") or "invalidated in seed data")
    for x in data["defects"]:
        d.create_defect(pid, x["title"], x["severity"], x.get("requirement_ids", []), x.get("description", ""),
                        x["key"], x["status"], x["defect_id"])
    return {k: len(v) for k, v in data.items() if isinstance(v, list)}


def build_database(db_path: str, seed_path: str | None = None, busy_timeout_s: float = 5.0) -> Services:
    db = Database(db_path, busy_timeout_s)
    db.initialise()
    services = Services.create(db)
    if seed_path:
        seed_from_json(services, seed_path)
    return services
