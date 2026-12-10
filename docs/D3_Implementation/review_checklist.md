# Review checklist (R-* evidence that needs a human)

Automated checks cover R-ARCH-01 and the automatable part of R-DEP-01 (`tests/test_architecture.py`). The rest is a reviewer's signature, not something to assume.

## R-DATA-01 schema review (Leo Raj / Karthik)
- [ ] Every child table references `(id, project_id)` of its parents (`requirement_test`, `test_run`, `defect_requirement`, `verification_event`).
- [ ] `PRAGMA foreign_keys=ON` on every connection (`Database.connect`) - covered by `test_foreign_keys_enabled_on_every_connection`.
- [ ] Append-only triggers on `test_run` and `verification_event`.
- [ ] Verification and event insert share one `BEGIN IMMEDIATE` transaction (`VerificationService.verify_revision`).

## R-DEP-01 dependency plan (environment owner)
- [ ] Constraints file checked against the real target `pip list`.
- [ ] `--dry-run` plan reviewed for Python 3.12 and 3.13 separately.

## R-DOC-01 documentation consistency (whole group)
- [ ] D2 text vs `08_D3_reconciliation.md` vs code agree; report and video say the same thing.

## R-REPO-01 repository history
- [ ] Each member's commits exist and match `CONTRIBUTIONS.md`; tag `assignment-1` created after final push.
