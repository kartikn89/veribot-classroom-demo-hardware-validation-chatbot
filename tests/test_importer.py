import pytest

from veribot.errors import ValidationRejected
from veribot.importer import import_project


def w(tmp_path, name, text):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return str(p)


def test_import_loads_records_and_mandatory_flags_and_metrics(svc, tmp_path):
    reqs = w(tmp_path, "r.csv", "key,title,description,metric,target,unit\nR-1,Boot time,Boots,boot_time,<=30,s\nR-2,Idle power,Low power,power,<=2.5,W\n")
    tests = w(tmp_path, "t.csv", "key,title,description\nT-1,Cold boot,x\nT-2,Idle power draw,y\nT-3,Extra,z\n")
    matrix = w(tmp_path, "m.csv", "requirement_key,test_key,mandatory\nR-1,T-1,yes\nR-2,T-2,yes\nR-2,T-3,no\n")
    rev = w(tmp_path, "v.csv", "label,description\nA,first\n")
    counts = import_project(svc, "SBC", reqs, tests, matrix, rev, project_id="PX")
    assert counts == {"revisions": 1, "requirements": 2, "tests": 3, "links": 3}
    q = svc.catalog.list_requirements("PX")[0]
    assert "Target: <=30" in q.description and "Unit: s" in q.description
    d = svc.verification.current_decision(svc.catalog.list_revisions("PX")[0].revision_id)
    assert d.mandatory_total == 2 and not d.permitted         # T-3 is optional, so only 2 are mandatory


def test_import_rejects_unknown_matrix_reference(svc, tmp_path):
    reqs = w(tmp_path, "r.csv", "key,title\nR-1,x\n")
    tests = w(tmp_path, "t.csv", "key,title\nT-1,x\n")
    matrix = w(tmp_path, "m.csv", "requirement_key,test_key\nR-9,T-1\n")
    with pytest.raises(ValidationRejected):
        import_project(svc, "Bad", reqs, tests, matrix)
