# Prayogshala / submission checklist (nothing here is done by the build)

- [ ] Confirm whether BITS Prayogshala is the RunPod A40 machine and whether the Qwen requirement came from faculty.
- [ ] `scripts/env_inventory.py` run locally and on the institutional machine; outputs in `evidence/environment/`.
- [ ] Dry-run install plan reviewed; protected PyTorch unchanged.
- [ ] `scripts/model_smoke.py` run once; `scripts/generate_transcripts.py --qwen` run; transcripts committed.
- [ ] Real SBC data loaded (Raj/Karthik CSVs); evaluation datasets rewritten and `evaluation/run_evaluation.py --dense` run.
- [ ] Screenshots of the running app and environment saved under `evidence/screenshots/` (taken by you; never fabricated).
- [ ] Contribution table, commit hashes and video timestamps filled truthfully.
- [ ] Video 12-20 min, all four members run their own module; uploaded to Microsoft Stream; link and permissions tested.
- [ ] Report PDF named as the assignment requires; GitHub URL and tag `assignment-1` included.
- [ ] No real API keys/tokens in the repo (`tests/test_architecture.py::test_no_secrets_in_repo_tree` helps).
