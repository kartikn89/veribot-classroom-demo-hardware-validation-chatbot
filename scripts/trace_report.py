"""Generate docs/D4_Testing/traceability_results.md from a REAL pytest run (junit XML).

    python scripts/trace_report.py
Status is derived only from executed tests. IDs with no automated test are listed as NOT AUTOMATED with the
reason (review / environment evidence that a person must collect). Nothing is assumed to pass.
"""
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
XML = ROOT / "evidence" / "test_results" / "junit.xml"
OUT = ROOT / "docs" / "D4_Testing" / "traceability_results.md"

FR = [  # (id, requirement, evidence ids) - copied from docs/D2_Architecture/01_requirements_traceability.md
    ("FR-01", "Projects and hardware revisions", ["T-DATA-01", "R-DATA-01"]),
    ("FR-02", "Requirements, test cases, runs, defects", ["T-DATA-01", "T-DATA-02", "R-DATA-01"]),
    ("FR-03", "Requirement-test and defect-requirement links", ["T-DATA-02", "T-DATA-03"]),
    ("FR-04", "Runs tied to test case and revision", ["T-DATA-03", "T-GATE-02"]),
    ("FR-05", "Conversational requests for information/actions", ["T-CONV-01", "T-CONV-02", "T-ORCH-01"]),
    ("FR-06", "Clarify ambiguous requests", ["T-CONV-03", "T-CONV-04"]),
    ("FR-07", "Verification gate", [f"T-GATE-0{i}" for i in range(1, 9)]),
    ("FR-08", "LLM cannot read/write SQLite or approve verification", ["T-BOUNDARY-01", "R-ARCH-01"]),
    ("FR-09", "Truthful outcome reporting (success / simulation / failure / pending)", ["T-RESULT-01", "T-RESULT-02", "T-RESULT-03"]),
    ("FR-10", "Validate writes; roll back failures", ["T-DATA-04", "T-TXN-01"]),
    ("NFR-01", "Python, Streamlit, SQLite", ["R-ARCH-01", "T-DATA-01"]),
    ("NFR-02", "Qwen2.5-3B via Transformers (no substitution)", ["E-MODEL-01", "T-LLM-01"]),
    ("NFR-03", "FTS5/BM25 + Sentence Transformers + RRF", ["T-RETR-01", "T-RETR-02", "T-RETR-03", "T-RETR-04", "E-RETR-01"]),
    ("NFR-04", "Custom orchestration, no LangChain/LangGraph", ["R-ARCH-01", "R-DEP-01"]),
    ("NFR-05", "Transaction-safe writes (BEGIN IMMEDIATE)", ["T-TXN-01", "T-TXN-02", "R-DATA-01"]),
    ("NFR-06", "Institutional stack preserved", ["R-DEP-01", "E-ENV-01", "E-MODEL-01"]),
    ("NFR-07", "GPU budget; CPU embeddings", ["T-RETR-04", "E-ENV-01"]),
    ("NFR-08", "GitHub history preserved", ["R-REPO-01"]),
    ("NFR-09", "Local Windows 11 / Python version recorded", ["E-ENV-01"]),
    ("NFR-10", "Model cannot access DB", ["T-BOUNDARY-01", "R-ARCH-01"]),
    ("NFR-11", "D2 documentation with Mermaid", ["R-DOC-01"]),
]
# Automated mapping from test names to catalogue IDs
ARCH_IDS = {"test_sql_and_sqlite_only_in_repositories": ["R-ARCH-01"], "test_domain_and_policy_have_no_ui_model_or_sqlite_dependencies": ["R-ARCH-01"],
            "test_model_adapters_and_nlp_have_no_database_access": ["R-ARCH-01", "T-BOUNDARY-01"],
            "test_ui_does_not_touch_sql_or_repositories_directly": ["R-ARCH-01"],
            "test_custom_orchestration_no_langchain_or_langgraph": ["R-ARCH-01", "R-DEP-01"],
            "test_verification_policy_is_a_pure_function_with_no_clock_or_io": ["R-ARCH-01"],
            "test_confirm_verification_is_not_a_model_proposable_shortcut": ["T-BOUNDARY-01"],
            "test_r_dep_01_requirements_pin_institutional_stack_and_do_not_pin_torch": ["R-DEP-01"]}
MANUAL = {"R-DATA-01": "schema review (see docs/D3_Implementation/review_checklist.md)", "R-REPO-01": "inspect GitHub history by hand",
          "R-DOC-01": "cross-document consistency review by the team", "E-ENV-01": "run scripts/env_inventory.py on each machine",
          "E-MODEL-01": "run scripts/model_smoke.py once on the institutional GPU", "E-RETR-01": "run evaluation/run_evaluation.py --dense where the embedding model is available"}


def ids_for(name: str) -> list[str]:
    m = re.match(r"test_(gate|data|txn|conv|retr|llm|orch|boundary|result)_(\d\d)", name)
    out = [f"T-{m.group(1).upper()}-{m.group(2)}"] if m else []
    return out + ARCH_IDS.get(name, [])


def main():
    XML.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run([sys.executable, "-m", "pytest", f"--junitxml={XML}", "-q"], cwd=ROOT, capture_output=True, text=True)
    tree = ET.parse(XML)
    res = defaultdict(lambda: {"pass": 0, "fail": 0, "tests": []})
    total = passed = 0
    for tc in tree.iter("testcase"):
        total += 1
        ok = not any(c.tag in ("failure", "error") for c in tc) and not any(c.tag == "skipped" for c in tc)
        passed += ok
        name = tc.get("name").split("[")[0]
        for tid in ids_for(name):
            res[tid]["pass" if ok else "fail"] += 1
            if name not in res[tid]["tests"]:
                res[tid]["tests"].append(name)

    def status(tid):
        if tid in res:
            r = res[tid]
            return ("FAIL" if r["fail"] else "PASS") + f" ({r['pass']}/{r['pass'] + r['fail']} tests)"
        return "NOT AUTOMATED - " + MANUAL.get(tid, "no test written")

    lines = ["# Traceability results (generated from a real pytest run)", "",
             f"Run: `pytest` -> **{passed}/{total} tests passed**. Regenerate with `python scripts/trace_report.py`.", "",
             "Statuses come only from executed tests. `NOT AUTOMATED` rows still need the review or environment evidence named.", "",
             "| Requirement | Description | Evidence | Status |", "|---|---|---|---|"]
    for rid, desc, evid in FR:
        for i, e in enumerate(evid):
            lines.append(f"| {rid if i == 0 else ''} | {desc if i == 0 else ''} | `{e}` | {status(e)} |")
    lines += ["", "## Catalogue IDs with automated tests", "", "| ID | Status | Tests |", "|---|---|---|"]
    for tid in sorted(res):
        lines.append(f"| `{tid}` | {status(tid)} | {', '.join(res[tid]['tests'][:4])}{' …' if len(res[tid]['tests']) > 4 else ''} |")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    (ROOT / "evidence" / "test_results" / "pytest_summary.txt").write_text(proc.stdout[-1500:], encoding="utf-8")
    print(f"{passed}/{total} passed; wrote {OUT.relative_to(ROOT)}")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
