# Getting this into the shared GitHub repository (with honest history)

The build could not push to GitHub (no account linked to the session). Do this yourselves:

1. Clone `kartikn89/veribot-classroom-demo-hardware-validation-chatbot` and create a branch `d3-implementation`.
2. Copy the files from the ZIP over the clone (the D2 documents are unchanged; `.gitignore` and `README.md` are updated).
3. **First commit - the AI-generated baseline, described truthfully**, e.g. `Add D3 baseline generated with Claude from D2 documents (placeholder data, 122 tests)`. Do not split it into fake per-person commits and do not back-date anything.
4. Each member then makes **real** commits in their own module as they review, fix, extend and test it (examples: load Raj's CSV data; run `model_smoke.py`; run the dense benchmark; add screenshots). Small, readable messages.
5. Run `python scripts/trace_report.py`, commit the regenerated `docs/D4_Testing/traceability_results.md`.
6. When everyone has finished: tag `assignment-1`, push the tag, and put the repository URL in the report.
