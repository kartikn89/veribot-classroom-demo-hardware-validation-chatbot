"""Import a project's requirements / tests / verification matrix from CSV files.

Columns (header row required, extra columns are kept as text in the description):
  requirements.csv : key, title, description[, acceptance_criteria, metric, target, unit, source]
  tests.csv        : key, title, description[, procedure, expected_result, metric, target, unit]
  matrix.csv       : requirement_key, test_key, mandatory      (mandatory: yes/no/true/false/1/0, default yes)
  revisions.csv    : label, description  (optional)

Quantitative acceptance data (metric/target/unit/acceptance_criteria) is appended to the record text so it is
searchable and shown in answers. Everything goes through the normal services, so project-consistency
and validation rules apply exactly as for chat/form input.
"""
from __future__ import annotations

import csv
from pathlib import Path

from veribot.errors import ValidationRejected
from veribot.services import Services

_EXTRA = ("acceptance_criteria", "metric", "target", "unit", "procedure", "expected_result", "source", "priority")
_TRUE = {"yes", "y", "true", "1", "mandatory", "m", "must"}
_FALSE = {"no", "n", "false", "0", "optional", "o", "should", "may"}


def _rows(path: str | Path):
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        for i, row in enumerate(reader, start=2):
            yield i, {(k or "").strip().lower(): (v or "").strip() for k, v in row.items()}


def _text(row: dict) -> str:
    parts = [row.get("description", "")]
    parts += [f"{k.replace('_', ' ').title()}: {row[k]}" for k in _EXTRA if row.get(k)]
    return " ".join(p for p in parts if p)


def import_project(services: Services, project_name: str, requirements_csv: str, tests_csv: str, matrix_csv: str,
                   revisions_csv: str | None = None, project_id: str | None = None, description: str = "") -> dict:
    c = services.catalog
    proj = c.create_project(project_name, description, project_id)
    pid = proj.project_id
    counts = {"revisions": 0, "requirements": 0, "tests": 0, "links": 0}
    if revisions_csv:
        for _, r in _rows(revisions_csv):
            c.create_revision(pid, r["label"], r.get("description", "")); counts["revisions"] += 1
    req_ids, test_ids = {}, {}
    for line, r in _rows(requirements_csv):
        if not r.get("key") or not r.get("title"):
            raise ValidationRejected(f"requirements.csv line {line}: 'key' and 'title' are required.")
        q = c.create_requirement(pid, r["key"], r["title"], _text(r)); req_ids[r["key"]] = q.requirement_id
        counts["requirements"] += 1
    for line, r in _rows(tests_csv):
        if not r.get("key") or not r.get("title"):
            raise ValidationRejected(f"tests.csv line {line}: 'key' and 'title' are required.")
        t = c.create_test_case(pid, r["key"], r["title"], _text(r)); test_ids[r["key"]] = t.test_case_id
        counts["tests"] += 1
    for line, r in _rows(matrix_csv):
        rk, tk = r.get("requirement_key", ""), r.get("test_key", "")
        if rk not in req_ids or tk not in test_ids:
            raise ValidationRejected(f"matrix.csv line {line}: unknown requirement '{rk}' or test '{tk}'.")
        flag = r.get("mandatory", "yes").lower() or "yes"
        if flag not in _TRUE | _FALSE:
            raise ValidationRejected(f"matrix.csv line {line}: mandatory must be yes/no (got '{flag}').")
        c.link_requirement_test(pid, req_ids[rk], test_ids[tk], flag in _TRUE); counts["links"] += 1
    return counts
