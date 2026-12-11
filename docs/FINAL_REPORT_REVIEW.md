# Final Phase I Report Review

**Report reviewed:** `docs/Group_50_A1_PhaseI_Final_Report.md`
**Evidence snapshot:** 11 December 2026

## Source and evidence checks

- The report uses the latest committed `CONTRIBUTIONS.md` as the source for individual attribution and commit references. It does not claim Kartik authored the final application, schema, verification engine, or test suite. Leo Raj's supplied institute ID is recorded as `2025ab05281`; the committed table names the same row “S Lourdu Leo,” so the team should confirm that the requested name maps to that row.
- `evidence/test_results/junit.xml` records **126 tests, 0 failures, 0 errors, 0 skips**. This is the report’s authoritative count. `docs/D4_Testing/test_plan_and_results.md` and `docs/D4_Testing/traceability_results.md` corroborate it. Older narrative material includes stale totals (122 and 125), so those documents need reconciliation outside this report.
- Retrieval metrics are copied from `evidence/evaluation/results.md`; the report states dataset size, CPU encoder, query-label timing, and the limited interpretation. No Qwen quality claim is inferred from the rule-based conversation harness.
- The architecture and data-model description follows the current code-to-design comparison, including session-state dialogue, configured stand-in behaviour, derived gate status, transaction revalidation, CPU dense retrieval, and placeholder seed data.
- The report distinguishes Patshala/A10 reconnaissance in Kartik’s contribution record from the separate institutional RunPod/A40 profile. It reports no institutional A40/Qwen validation and uses the user-supplied reason that lab slots were unavailable during final submission.
- Test and transcript artifacts are cited as repository evidence. No tests or application commands were run for this report task.

## Remaining items for the team to confirm

1. Obtain the assignment brief/rubric and verify that every required rubric criterion is addressed; no authoritative rubric was found in the repository evidence reviewed.
2. Confirm the real SBC, approved requirements, test procedures, quantitative thresholds/units, and verification matrix with the domain owner. The current seeded boards are placeholders, and D1 retains notes that SBC-specific requirements were unavailable.
3. Confirm Leo Raj / S Lourdu Leo identity mapping and the institute ID before submission.
4. Add verified demonstration timestamps for members and any missing commit evidence in the contribution record. This report does not fabricate them.
5. Conduct institutional RunPod/A40 environment inventory and Qwen smoke test when lab access is available; confirm the $10 GPU allocation and retain output/screenshots. Current source inventory facts were supplied by the brief, not independently observed.
6. Re-run dependency resolution for both Python 3.13 and institutional Python 3.12 without changing the protected GPU stack. The checked-in CPU-only environments do not prove A40 compatibility.
7. Re-run retrieval on real SBC records with a query set registered before experiments. The current 17-record benchmark is small; later query groups were added after earlier results.
8. Confirm whether project-wide defect blocking is intended or whether defects need a revision-specific association; the current model links defects to requirements and can therefore affect all project revisions.
9. Reconcile stale 122/125 test counts and other outdated environment claims in older documents before treating the repository as one consistent submission package.
10. Confirm institutional AI-use rules and ensure the disclosure reflects every member’s actual use.
11. Add member-specific video timestamps and produce the required final submission PDF if the conversion workflow supports the report’s Mermaid diagrams and preserves the linked evidence layout.

## PDF generation status

The repository contains an older PDF for the draft report, which was left untouched. Available inspection found no Pandoc, LaTeX, wkhtmltopdf, or Python Markdown/PDF library. PowerShell Markdown conversion and a browser are installed, but that fallback does not render the committed Mermaid architecture/sequence diagrams; embedding Mermaid source as code would not satisfy the report’s diagram requirement. Therefore, no new PDF was generated rather than presenting an incomplete render as final. The Markdown report is the new reviewable source; PDF generation remains pending an approved Mermaid-capable renderer or a confirmed export workflow.
