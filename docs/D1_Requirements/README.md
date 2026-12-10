# D1 - Requirements: status and how the real data gets in

## Status (be honest in the report)
- **Raj's SBC requirements** and **Karthik's verification matrix with quantified metrics** were **not available in the repository** when D3 was built (`docs/D1_Requirements/` was empty on `main`, and the group confirmed the requirements task was not pushed yet).
- The application therefore ships with a small **PLACEHOLDER** dataset (`data/seed/placeholder_boards.json`: "Alpha Board" and "Beta Board"). It contains **no real specification and no real metric**. Every record says so.
- Nothing in the code is specific to any board. Loading the real data needs no code change.

## Loading the real SBC data (about five minutes)
1. Export Raj's requirements and Karthik's verification matrix to CSV using the headers in `templates/` (extra columns such as `metric`, `target`, `unit`, `acceptance_criteria`, `source` are appended to the record text, so they are searchable and appear in answers).
2. Run:
   ```
   python scripts/import_csv.py --name "<project name>" --requirements reqs.csv --tests tests.csv --matrix matrix.csv --revisions revisions.csv --db data/sbc.sqlite3
   ```
   `matrix.csv` is the requirement-to-test table; `mandatory` is `yes`/`no`. The importer rejects a matrix row that names an unknown requirement or test, and the database rejects cross-project links.
3. Start the app against that database: `VERIBOT_DATABASE_PATH=data/sbc.sqlite3 streamlit run app.py`.
4. Re-run `python evaluation/run_evaluation.py` after replacing the evaluation datasets with prompts and labelled retrieval queries written from the real requirements (see `docs/D4_Testing/limitations.md`).

## D1 document
`D1_problem_and_use_cases.md` is a **draft** written from the D2 documents and the working system. The sections marked **[FROM RAJ]** must be replaced with his real problem statement, user list and measurable objectives before submission.
