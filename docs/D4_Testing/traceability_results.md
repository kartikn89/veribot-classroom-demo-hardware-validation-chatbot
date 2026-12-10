# Traceability results (generated from a real pytest run)

Run: `pytest` -> **126/126 tests passed**. Regenerate with `python scripts/trace_report.py`.

Statuses come only from executed tests. `NOT AUTOMATED` rows still need the review or environment evidence named.

| Requirement | Description | Evidence | Status |
|---|---|---|---|
| FR-01 | Projects and hardware revisions | `T-DATA-01` | PASS (2/2 tests) |
|  |  | `R-DATA-01` | NOT AUTOMATED - schema review (see docs/D3_Implementation/review_checklist.md) |
| FR-02 | Requirements, test cases, runs, defects | `T-DATA-01` | PASS (2/2 tests) |
|  |  | `T-DATA-02` | PASS (4/4 tests) |
|  |  | `R-DATA-01` | NOT AUTOMATED - schema review (see docs/D3_Implementation/review_checklist.md) |
| FR-03 | Requirement-test and defect-requirement links | `T-DATA-02` | PASS (4/4 tests) |
|  |  | `T-DATA-03` | PASS (11/11 tests) |
| FR-04 | Runs tied to test case and revision | `T-DATA-03` | PASS (11/11 tests) |
|  |  | `T-GATE-02` | PASS (2/2 tests) |
| FR-05 | Conversational requests for information/actions | `T-CONV-01` | PASS (3/3 tests) |
|  |  | `T-CONV-02` | PASS (3/3 tests) |
|  |  | `T-ORCH-01` | PASS (1/1 tests) |
| FR-06 | Clarify ambiguous requests | `T-CONV-03` | PASS (4/4 tests) |
|  |  | `T-CONV-04` | PASS (7/7 tests) |
| FR-07 | Verification gate | `T-GATE-01` | PASS (2/2 tests) |
|  |  | `T-GATE-02` | PASS (2/2 tests) |
|  |  | `T-GATE-03` | PASS (3/3 tests) |
|  |  | `T-GATE-04` | PASS (1/1 tests) |
|  |  | `T-GATE-05` | PASS (4/4 tests) |
|  |  | `T-GATE-06` | PASS (10/10 tests) |
|  |  | `T-GATE-07` | PASS (2/2 tests) |
|  |  | `T-GATE-08` | PASS (2/2 tests) |
| FR-08 | LLM cannot read/write SQLite or approve verification | `T-BOUNDARY-01` | PASS (4/4 tests) |
|  |  | `R-ARCH-01` | PASS (6/6 tests) |
| FR-09 | Truthful outcome reporting (success / simulation / failure / pending) | `T-RESULT-01` | PASS (5/5 tests) |
|  |  | `T-RESULT-02` | PASS (3/3 tests) |
|  |  | `T-RESULT-03` | PASS (1/1 tests) |
| FR-10 | Validate writes; roll back failures | `T-DATA-04` | PASS (5/5 tests) |
|  |  | `T-TXN-01` | PASS (1/1 tests) |
| NFR-01 | Python, Streamlit, SQLite | `R-ARCH-01` | PASS (6/6 tests) |
|  |  | `T-DATA-01` | PASS (2/2 tests) |
| NFR-02 | Qwen2.5-3B via Transformers (no substitution) | `E-MODEL-01` | NOT AUTOMATED - run scripts/model_smoke.py once on the institutional GPU |
|  |  | `T-LLM-01` | PASS (9/9 tests) |
| NFR-03 | FTS5/BM25 + Sentence Transformers + RRF | `T-RETR-01` | PASS (3/3 tests) |
|  |  | `T-RETR-02` | PASS (5/5 tests) |
|  |  | `T-RETR-03` | PASS (3/3 tests) |
|  |  | `T-RETR-04` | PASS (4/4 tests) |
|  |  | `E-RETR-01` | MEASURED (placeholder corpus, CPU; pre-registered Q01-Q10) - R@5/MRR Hybrid 1.0/0.9, Dense 1.0/0.9, BM25 0.95/0.85. Hybrid vs Dense not distinguishable; see evidence/evaluation/results.md |
| NFR-04 | Custom orchestration, no LangChain/LangGraph | `R-ARCH-01` | PASS (6/6 tests) |
|  |  | `R-DEP-01` | PASS (2/2 tests) |
| NFR-05 | Transaction-safe writes (BEGIN IMMEDIATE) | `T-TXN-01` | PASS (1/1 tests) |
|  |  | `T-TXN-02` | PASS (2/2 tests) |
|  |  | `R-DATA-01` | NOT AUTOMATED - schema review (see docs/D3_Implementation/review_checklist.md) |
| NFR-06 | Institutional stack preserved | `R-DEP-01` | PASS (2/2 tests) |
|  |  | `E-ENV-01` | PARTIAL - local Windows 11 / Python 3.12 recorded in evidence/environment/; institutional GPU pending |
|  |  | `E-MODEL-01` | NOT AUTOMATED - run scripts/model_smoke.py once on the institutional GPU |
| NFR-07 | GPU budget; CPU embeddings | `T-RETR-04` | PASS (4/4 tests) |
|  |  | `E-ENV-01` | PARTIAL - local Windows 11 / Python 3.12 recorded in evidence/environment/; institutional GPU pending |
| NFR-08 | GitHub history preserved | `R-REPO-01` | NOT AUTOMATED - inspect GitHub history by hand |
| NFR-09 | Local Windows 11 / Python version recorded | `E-ENV-01` | PARTIAL - local Windows 11 / Python 3.12 recorded in evidence/environment/; institutional GPU pending |
| NFR-10 | Model cannot access DB | `T-BOUNDARY-01` | PASS (4/4 tests) |
|  |  | `R-ARCH-01` | PASS (6/6 tests) |
| NFR-11 | D2 documentation with Mermaid | `R-DOC-01` | NOT AUTOMATED - cross-document consistency review by the team |

## Catalogue IDs with automated tests

| ID | Status | Tests |
|---|---|---|
| `R-ARCH-01` | PASS (6/6 tests) | test_sql_and_sqlite_only_in_repositories, test_domain_and_policy_have_no_ui_model_or_sqlite_dependencies, test_model_adapters_and_nlp_have_no_database_access, test_ui_does_not_touch_sql_or_repositories_directly … |
| `R-DEP-01` | PASS (2/2 tests) | test_custom_orchestration_no_langchain_or_langgraph, test_r_dep_01_requirements_pin_institutional_stack_and_do_not_pin_torch |
| `T-BOUNDARY-01` | PASS (4/4 tests) | test_model_adapters_and_nlp_have_no_database_access, test_confirm_verification_is_not_a_model_proposable_shortcut, test_boundary_01_hostile_model_output_cannot_write_or_verify, test_boundary_01_model_cannot_skip_confirmation_for_writes |
| `T-CONV-01` | PASS (3/3 tests) | test_conv_01_single_inference_two_separately_validated_outputs, test_conv_01_bad_intent_object_is_rejected_even_if_entities_are_fine, test_conv_01_unsupported_intent_never_executes |
| `T-CONV-02` | PASS (3/3 tests) | test_conv_02_outage_blocks_natural_language_and_executes_nothing, test_conv_02_no_adapter_configured_is_reported_as_unavailable, test_conv_02_structured_verification_works_during_outage_with_confirmation |
| `T-CONV-03` | PASS (4/4 tests) | test_conv_03_ambiguous_test_name_asks_and_writes_nothing, test_conv_03_missing_slot_asks_for_it, test_conv_03_ambiguous_revision_across_projects_lists_projects, test_conv_03_unknown_reference_never_guesses |
| `T-CONV-04` | PASS (7/7 tests) | test_conv_04_clarified_action_is_revalidated_then_requires_confirmation, test_conv_04_pending_action_expires_after_ten_minutes, test_conv_04_confirmation_within_ttl_works, test_conv_04_session_reset_and_restart_drop_pending_action … |
| `T-DATA-01` | PASS (2/2 tests) | test_data_01_entities_persist_and_are_retrievable, test_data_01_revision_requires_existing_project |
| `T-DATA-02` | PASS (4/4 tests) | test_data_02_duplicate_link_rejected, test_data_02_cross_project_link_rejected, test_data_02_scoped_key_unique_per_project_but_reusable_across, test_data_02_defect_cannot_link_requirement_of_other_project |
| `T-DATA-03` | PASS (11/11 tests) | test_data_03_run_associates_test_and_revision, test_data_03_run_rejects_cross_project_pair, test_data_03_database_check_blocks_cross_project_run_even_if_service_bypassed, test_data_03_invalid_result_rejected … |
| `T-DATA-04` | PASS (5/5 tests) | test_data_04_defect_with_bad_link_rolls_back_whole_defect, test_data_04_invalid_severity_rejected, test_data_04_empty_title_rejected |
| `T-GATE-01` | PASS (2/2 tests) | test_gate_01_zero_mandatory_tests_is_configuration_error, test_gate_01_only_optional_links_is_still_configuration_error |
| `T-GATE-02` | PASS (2/2 tests) | test_gate_02_no_valid_run_blocks_as_incomplete, test_gate_02_only_invalidated_runs_blocks |
| `T-GATE-03` | PASS (3/3 tests) | test_gate_03_newest_valid_pass_satisfies_and_later_fail_overrides, test_gate_03_newer_blocked_overrides_pass, test_gate_03_equal_timestamps_use_insertion_order_tiebreak |
| `T-GATE-04` | PASS (1/1 tests) | test_gate_04_invalid_newer_run_is_ignored |
| `T-GATE-05` | PASS (4/4 tests) | test_gate_05_other_revision_runs_do_not_count, test_gate_05_other_project_links_and_tests_never_count, test_gate_05_optional_link_is_not_part_of_the_gate, test_gate_05_test_mandatory_through_any_mandatory_link |
| `T-GATE-06` | PASS (10/10 tests) | test_gate_06_defect_blocking_matrix, test_gate_06_defect_without_linked_requirement_does_not_block, test_gate_06_defect_in_other_project_does_not_block |
| `T-GATE-07` | PASS (2/2 tests) | test_gate_07_new_defect_and_invalidation_take_effect_immediately_history_kept, test_gate_07_invalidating_sole_valid_pass_blocks_but_earlier_valid_pass_may_remain |
| `T-GATE-08` | PASS (2/2 tests) | test_gate_08_success_writes_event_blocked_does_not, test_gate_08_verifying_twice_records_two_events_both_history |
| `T-LLM-01` | PASS (9/9 tests) | test_llm_01_malformed_output_cannot_dispatch_anything, test_llm_01_json_inside_code_fence_is_accepted |
| `T-ORCH-01` | PASS (1/1 tests) | test_orch_01_executor_refuses_non_allowlisted_and_unconfirmed |
| `T-RESULT-01` | PASS (5/5 tests) | test_result_01_pending_is_not_reported_as_done, test_result_01_blocked_verification_is_not_success_and_asks_no_confirmation, test_result_01_configuration_error_is_reported_as_such, test_result_01_failed_write_reports_failure_not_success … |
| `T-RESULT-02` | PASS (3/3 tests) | test_result_02_replayed_key_returns_first_outcome_without_repeating, test_result_02_replayed_verification_does_not_add_a_second_event, test_result_02_double_confirm_in_chat_is_safe |
| `T-RESULT-03` | PASS (1/1 tests) | test_result_03_simulation_is_labelled_and_writes_nothing |
| `T-RETR-01` | PASS (3/3 tests) | test_retr_01_rrf_formula_k60, test_retr_01_tie_break_is_stable_source_id_order, test_retr_01_duplicates_within_a_list_count_once |
| `T-RETR-02` | PASS (5/5 tests) | test_retr_02_hits_have_ids_scores_and_provenance, test_retr_02_lexical_only_when_no_encoder_and_says_so, test_retr_02_project_scope_filters_results, test_retr_02_explicit_lexical_and_dense_strategies … |
| `T-RETR-03` | PASS (3/3 tests) | test_retr_03_source_change_is_searchable_immediately, test_retr_03_rebuild_removes_stale_documents, test_retr_03_embeddings_recomputed_only_for_changed_text |
| `T-RETR-04` | PASS (4/4 tests) | test_retr_04_encoder_requests_cpu_device, test_retr_04_model_load_failure_degrades_to_lexical_and_reports_it, test_retr_04_encoder_prefers_local_cache_then_falls_back_to_hub, test_retr_04_local_only_never_downloads_when_constructor_lacks_cache_flag |
| `T-TXN-01` | PASS (1/1 tests) | test_txn_01_event_failure_rolls_back_and_is_not_success |
| `T-TXN-02` | PASS (2/2 tests) | test_txn_02_writer_lock_blocks_concurrent_evidence_change, test_txn_02_busy_verification_returns_retryable_error_without_event |
