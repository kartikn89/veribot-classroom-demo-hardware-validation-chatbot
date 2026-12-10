"""Assemble report/Group_50_A1_PhaseI_Report.md from the template and generated artefacts, then build the PDF.

Needs pandoc and wkhtmltopdf on PATH for the PDF step (the Markdown is always written).
"""
import re
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "report"


def read(p):
    return (ROOT / p).read_text(encoding="utf-8")


def demote(text, by=1):
    return re.sub(r"^(#{1,5}) ", lambda m: "#" * (len(m.group(1)) + by) + " ", text, flags=re.M)


def strip_h1(text):
    return re.sub(r"^# .*\n", "", text, count=1)


def main():
    md = read("report/report_template.md")
    d1 = strip_h1(read("docs/D1_Requirements/D1_problem_and_use_cases.md"))
    d1 = re.sub(r"^> Sections marked.*\n", "", d1, flags=re.M)
    md = md.replace("@@D1@@", demote(d1, 1))
    tr = ""
    for n in ("UC1_gate_status_explained", "UC2_record_run_with_clarification", "UC4_verify_success_and_blocked",
              "UC5_simulation_and_search", "NEG1_invalid_and_incomplete_input", "NEG2_expired_confirmation"):
        t = read(f"evidence/transcripts/{n}.md")
        tr += demote(t, 2) + "\n\n"
    md = md.replace("@@TRANSCRIPTS@@", tr)
    md = md.replace("@@D4@@", demote(strip_h1(read("docs/D4_Testing/test_plan_and_results.md")), 1))
    md = md.replace("@@TRACE@@", demote(strip_h1(read("docs/D4_Testing/traceability_results.md")), 1))
    md = md.replace("@@LIMITS@@", demote(strip_h1(read("docs/D4_Testing/limitations.md")), 1))
    out = R / "Group_50_A1_PhaseI_Report.md"
    out.write_text(md, encoding="utf-8")
    html = Path(tempfile.gettempdir()) / "group50_report.html"
    subprocess.run(["pandoc", out.name, "-s", "--embed-resources", "--resource-path=.:..", "--css", "report.css",
                    "--metadata", "pagetitle=Group 50 A1 Phase I Report", "-o", str(html)], cwd=R, check=True)
    subprocess.run(["wkhtmltopdf", "--enable-local-file-access", "--page-size", "A4", "--margin-top", "16mm",
                    "--margin-bottom", "16mm", "--margin-left", "14mm", "--margin-right", "14mm", "--quiet",
                    str(html), "Group_50_A1_PhaseI_Report.pdf"], cwd=R, check=True)
    print("Wrote", R / "Group_50_A1_PhaseI_Report.pdf")


if __name__ == "__main__":
    main()
