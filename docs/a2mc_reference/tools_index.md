# A2MC Tool Index (GENERATED; do not hand-edit)

**Regenerate:** `python tools/generate_tool_index.py`

Every script in `tools/` and `scripts/`, with the first line of its own docstring or header comment, and **which agent-facing document or hook names it**. A script named by no skill, memory, reference doc, phase `CLAUDE.md`, top-level doc or hook is an **ORPHAN**: a candidate to be cited from the skill that should own it, or to be retired. `tools_reference.md` is the hand-written narrative reference for a subset; this is the complete one-line lookup.

**317 scripts** (292 CLI, 25 library) · **17 orphans** (5 %)

---

## Orphans

| script | | summary | named by |
|---|---|---|---|
| `scripts/audit_param_list_against_api.py` | CLI | audit_param_list_against_api.py - One-off utility to find renamed/removed | **ORPHAN** |
| `scripts/convert_official_docs.py` | CLI | convert_official_docs.py - Convert FATES tech-doc RST source to Markdown | **ORPHAN** |
| `tools/bayesian_optimization/bo_replay.py` | CLI | Replay validation for the BO loop -- docs/42 stage S1, the GO/NO-GO gate | **ORPHAN** |
| `tools/calendar_blocks.py` | lib | Leap-aware calendar blocking for model history tapes — one implementation, shared | **ORPHAN** |
| `tools/case_parser.py` | lib | case_parser.py - Parse CIME case directories into A2MC ConfigMode | **ORPHAN** |
| `tools/compare_netcdf_science.py` | CLI | Compare two run directories' NetCDF outputs on their DATA, not their bytes | **ORPHAN** |
| `tools/elm_ecosystem_variables.py` | lib | ELM ecosystem-level (site-scalar) output-variable registry for ECO_ targets | **ORPHAN** |
| `tools/extract_ecosystem_series.py` | lib | Ecosystem-level (site-scalar) calibration-target extraction — the ECO_<var> path | **ORPHAN** |
| `tools/extract_land_series.py` | lib | ELM land-column (snow + soil) calibration-target extraction — SNOW_/SOIL_ keys | **ORPHAN** |
| `tools/extract_site_common.py` | lib | Shared readers for the level-dispatched extractors (ecosystem / land site / profile) | **ORPHAN** |
| `tools/land_output_variables.py` | lib | ELM land-column (snow + soil) output-variable registry for SNOW_/SOIL_ targets | **ORPHAN** |
| `tools/param_transforms.py` | CLI | Derived-parameter transforms for the A2MC parameter list (scoping: dev_logs/20260710a) | **ORPHAN** |
| `tools/populate_experiments.py` | CLI | Populate experiment entries into workflow_state.json for Phase 6 resume | **ORPHAN** |
| `tools/reports/inject_speaker_notes.py` | CLI | Inject narration JSON into Marp slide deck as speaker notes | **ORPHAN** |
| `tools/reports/verify_slides.py` | CLI | Verify a Marp slide deck PDF for content overflow | **ORPHAN** |
| `tools/round_paths.py` | CLI | Round-aware path resolution for A2MC calibration artifacts | **ORPHAN** |

---

## All scripts, by purpose

### Checkers and gates

| script | | summary | named by |
|---|---|---|---|
| `scripts/check_adapter_calibration_rounds.py` | CLI | Validate an ADAPTER (non-FATES) calibration_rounds.yaml round vs the live config + CSV | `skill:onboard-case` |
| `scripts/check_surrogate_gate.py` | CLI | Decide the surrogate gate's CONDITION 2 on a completed ensemble, by a bar fixed in advance | `skill:build-surrogate`, `TODO.md`, `docs/a2mc_reference/skills_catalog.md` |
| `tools/check_ats_deck.py` | CLI | check_ats_deck.py -- check an ATS input deck A2MC built or derived, before a run is spent on it | `skill:ats-run-workflow`, `TODO.md` |
| `tools/check_ats_seed_citations.py` | CLI | check_ats_seed_citations.py -- check the ATS curated seed against the source and the deck it cites | `skill:onboard-model`, `skill:rebuild-rag`, `skill:validate-rag-chain` +4 |
| `tools/check_ats_tested_params_in_kb.py` | CLI | Check that every parameter a case TESTS is covered by the ATS knowledge base: deck, graph, seed, citations and wiki | `skill:ats-run-workflow`, `skill:phase0-design`, `skill:validate-rag-chain` +2 |
| `tools/check_bound_source.py` | CLI | Check a parameter list's `bound_source` column against the canonical vocabulary | `skill:literature-review`, `skill:onboard-case`, `skill:phase0-design` +4 |
| `tools/check_calibration_log_conformance.py` | CLI | check_calibration_log_conformance.py — assert a CALIBRATION log matches the `calibration-log` | `hook:remind-kb-before-source.py`, `hook:require-read-and-skill-before-write.py`, `skill:calibration-discipline` +15 |
| `tools/check_calibration_rounds.py` | CLI | Validate an existing calibration_rounds.yaml round against the LIVE A2MC config | `skill:a2mc-init`, `skill:onboard-case`, `docs/a2mc_reference/skills_catalog.md` |
| `tools/check_capability_change_logged.py` | CLI | Flag an A2MC CAPABILITY change that carries no version bump and no dev log | `skill:log`, `hook:pre-commit`, `TODO.md` |
| `tools/check_case_script_tier.py` | CLI | A script reused across phases belongs in the case's TEMPLATE tier, not copied between stem folders | `skill:calibration-discipline`, `skill:onboard-case`, `skill:phase0-design` +10 |
| `tools/check_clone_setup.py` | CLI | Is THIS CLONE wired? One command, instead of remembering four things git cannot carry | `hook:session-start.py`, `skill:a2mc-init`, `skill:create-project-agent` +9 |
| `tools/check_cycle_reports.py` | CLI | Assert that every CLOSED experiment cycle has a cycle report | `skill:calibration-discipline`, `skill:write-report`, `memory:feedback_ecosim_reference_cases_lusignan_teracon` +2 |
| `tools/check_deferred_work_queued.py` | CLI | A log that DEFERS work must route that work into TODO.md, the queue that is actually read | `skill:log`, `hook:pre-commit`, `TODO.md` |
| `tools/check_dev_log_for_version.py` | CLI | Does the version in CLAUDE.md have a dev log that CLAIMS it? | `skill:log`, `memory:feedback_commit_only_your_own_changes`, `hook:pre-commit` |
| `tools/check_doc_claims.py` | CLI | Does any LIVE doc still make a claim we have retired? | `skill:memory-checkup`, `hook:pre-commit`, `AGENTS.md` +2 |
| `tools/check_dvmdostem_seed_citations.py` | CLI | Check the DVM-DOS-TEM curated seed against the source and the model files it cites | `skill:dvmdostem-run-workflow`, `skill:rebuild-rag`, `skill:validate-rag-chain` +2 |
| `tools/check_dvmdostem_tested_params_in_kb.py` | CLI | Check that every parameter a case TESTS is covered by the DVM-DOS-TEM knowledge base: parameter files, graph, seed, citations and wiki | `skill:dvmdostem-run-workflow`, `skill:phase0-design`, `skill:validate-rag-chain` +3 |
| `tools/check_ecosim_seed_citations.py` | CLI | Check that every source citation in the EcoSIM curated seed RESOLVES at the profile's commit | `skill:build-rag-from-scratch`, `skill:inject-knowledge`, `skill:onboard-model` +6 |
| `tools/check_ecosim_tested_params_in_kb.py` | CLI | Check that every parameter a case TESTS is covered by the EcoSIM knowledge base, from source to wiki | `skill:ecosim-run-workflow`, `skill:phase0-design`, `skill:validate-rag-chain` +2 |
| `tools/check_ecosys_seed_citations.py` | CLI | Check the ecosys curated seed against the source, the field map and the output registry it cites | `skill:rebuild-rag`, `skill:validate-rag-chain`, `memory:reference_per_model_kb_build_tools` |
| `tools/check_ecosys_tested_params_in_kb.py` | CLI | Check that every parameter a case TESTS is covered by the ecosys knowledge base: field map, graph, seed, citations and wiki | `skill:ecosys-run-workflow`, `skill:phase0-design`, `skill:validate-rag-chain` +3 |
| `tools/check_figure_captions.py` | CLI | Every figure added to a phase folder carries its own caption and names its script, in git, in the same commit | `skill:calibration-discipline`, `skill:plotting`, `skill:self-evals` +3 |
| `tools/check_graph_coverage.py` | CLI | Which curated relations actually reach a model's knowledge graph — the `wire-knowledge-graph` audit | `skill:rebuild-rag`, `skill:wire-knowledge-graph`, `memory:reference_per_model_kb_build_tools` +2 |
| `tools/check_kb_preserved.py` | CLI | Nothing a committed knowledge base holds may be lost by a later build | `skill:rebuild-rag`, `memory:reference_per_model_kb_build_tools`, `hook:pre-commit` +1 |
| `tools/check_kb_readme.py` | CLI | A model's knowledge-base README names the model commit the knowledge base describes, and every update | `skill:generate-codebase-wiki`, `skill:model-evolution`, `skill:rebuild-rag` +2 |
| `tools/check_kg_html_current.py` | CLI | A knowledge graph's HTML view describes the graph it was rendered from, not an earlier one | `hook:remind-kg-html.py`, `skill:rebuild-rag`, `hook:pre-commit` |
| `tools/check_list_params_in_kb.py` | CLI | Check that every parameter a list samples is covered by the model's knowledge base: seed, graph and wiki | `skill:ats-run-workflow`, `skill:pflotran-run-workflow`, `skill:phase0-design` +2 |
| `tools/check_log_conformance.py` | CLI | check_log_conformance.py — assert a dev/ana log matches the `log` skill's contract | `skill:calibration-log`, `skill:create-project-agent`, `skill:log` +8 |
| `tools/check_log_placeholders.py` | CLI | A rendered log must not carry a PLACEHOLDER where a finding belongs | `skill:calibration-log`, `skill:log`, `hook:pre-commit` +1 |
| `tools/check_memory_bucket.py` | CLI | Validate the git-synced Claude memory bucket (.claude_memory/) | `hook:remind-memory-bucket.py`, `skill:add-skill`, `skill:manage-auto-memory` +16 |
| `tools/check_model_change_ledger.py` | CLI | A `model_change_ledger` row still matches the record it was copied from | `skill:model-evolution`, `hook:pre-commit`, `TODO.md` |
| `tools/check_model_evolution_conformance.py` | CLI | A model-evolution record matches the `model-evolution` skill's step-6 contract | `skill:log`, `skill:model-evolution`, `hook:pre-commit` +1 |
| `tools/check_model_file_parity.py` | CLI | List the files and folders a model's sibling models have and it does not, across each model's own folders | `skill:dvmdostem-run-workflow`, `skill:round-housekeeping`, `skill:setup-discipline` +1 |
| `tools/check_model_onboarding.py` | CLI | Check that a model's onboarding finished: proven by a test run, with its run skill, template and build guide | `hook:require-run-skill-before-submit.py`, `skill:onboard-model`, `skill:phase0-design` +5 |
| `tools/check_model_rag_queries.py` | CLI | Model RAG guard: golden-query content check + count-regression check | `skill:build-rag-from-scratch`, `skill:cherrypick-from-main`, `skill:generate-codebase-wiki` +8 |
| `tools/check_no_devnull.py` | CLI | Refuse the null device on the lines a commit ADDS to a script; lines already there are left alone | `skill:add-tool`, `hook:pre-commit` |
| `tools/check_number_trace.py` | CLI | Does every number a case document states come from a file it can draw on? | `skill:calibration-log`, `skill:write-report`, `hook:pre-commit` +1 |
| `tools/check_offline_log_evidence.py` | CLI | Evidence gate for offline (interactive-agent) phase logs — docs/33 §3a (meta-validation | `skill:calibration-discipline`, `skill:calibration-goal`, `skill:calibration-log` +14 |
| `tools/check_param_branch_sites.py` | CLI | Enumerate EVERY source site that reads a model parameter, with its enclosing subroutine | `hook:remind-kb-before-source.py`, `skill:diagnose-forensics`, `skill:phase3-diagnosis` +3 |
| `tools/check_param_list_against_base.py` | CLI | Check a parameter list against the base parameter files its rows will be written into | `skill:ats-run-workflow`, `skill:dvmdostem-run-workflow`, `skill:ecosim-run-workflow` +5 |
| `tools/check_partition_health.sh` | CLI | Report the partition state behind a user's PENDING jobs, and the blocking REASON census | `skill:dvmdostem-run-workflow`, `skill:ecosys-run-workflow`, `skill:phase0-design` |
| `tools/check_pflotran_seed_citations.py` | CLI | check_pflotran_seed_citations.py - verify every citation in the PFLOTRAN | `skill:build-rag-from-scratch`, `skill:inject-knowledge`, `skill:onboard-model` +7 |
| `tools/check_pflotran_tested_params_in_kb.py` | CLI | Check that every parameter a case TESTS is covered by the PFLOTRAN knowledge base: deck, graph, seed, citations and wiki | `skill:pflotran-run-workflow`, `skill:phase0-design`, `skill:validate-rag-chain` +2 |
| `tools/check_phase0_run_tracking.py` | CLI | A round cannot leave Phase 0 without its full ensemble's run record in the Phase-0 stem folder | `hook:remind-arm-monitoring.py`, `skill:ecosim-run-workflow`, `skill:phase0-design` +5 |
| `tools/check_phase_script_docs.py` | CLI | check_phase_script_docs.py — verify each phases/phaseN_*/CLAUDE.md "Scripts in This | `hook:pre-commit` |
| `tools/check_rag_coverage.py` | CLI | RAG coverage self-test (docs/33 §3c, meta-validation Phase 1). Catches the "a kb_source or a | `skill:build-rag-from-scratch`, `skill:rebuild-rag`, `skill:validate-rag-chain` +4 |
| `tools/check_rag_index_committed.py` | CLI | Assert the COMMITTED RAG index matches the COMMITTED expected_counts | `skill:rebuild-rag`, `skill:sync-downstream`, `skill:validate-rag-chain` +4 |
| `tools/check_rag_queries.py` | CLI | RAG golden-query test (meta-validation, content layer) | `skill:rebuild-rag`, `skill:validate-rag-chain`, `memory:reference_per_model_kb_build_tools` +1 |
| `tools/check_report_conformance.py` | CLI | Check a report under use_cases/<Model>_<Case>/reports/ against the `write-report` contract | `skill:write-report`, `memory:feedback_report_figure_empty_alt_text`, `hook:pre-commit` +1 |
| `tools/check_report_figure_freshness.py` | CLI | A report's embedded figure must still match the canonical figure it cites | `skill:write-report`, `hook:pre-commit`, `TODO.md` |
| `tools/check_report_figures.py` | CLI | A report's figure names the script that produced it in its own caption, and the report carries no copy of that script | `skill:write-report`, `memory:feedback_plot_scripts_canonical_in_phase_results`, `memory:feedback_report_figure_empty_alt_text` +2 |
| `tools/check_report_references.py` | CLI | Check a report's References section: every published work carries a resolvable identifier | `skill:write-report`, `hook:pre-commit`, `TODO.md` |
| `tools/check_resources.py` | CLI | Report FILESYSTEM QUOTA and COMPUTE ALLOCATION headroom, and fail when a planned write won't fit | `hook:session-start.py`, `skill:build-surrogate`, `TODO.md` |
| `tools/check_script_provenance.py` | CLI | A new script in a phase folder names the case template it came from, or says there was none | `skill:calibration-discipline`, `skill:phase0-design`, `skill:phase1-exploration` +8 |
| `tools/check_self_eval_report.py` | CLI | A scheduled self-review series that has ended owes a self-evaluation report | `hook:check-records-on-stop.py`, `skill:calibration-discipline`, `skill:self-evals` +1 |
| `tools/check_settings_hook_commands.py` | CLI | Refuse a hook command in .claude/settings.json that names its hook without the project-directory variable | `skill:update-harness-config`, `hook:pre-commit`, `TODO.md` |
| `tools/check_setup_ready.py` | CLI | Goal-conditional 'is this site ready for Phase 0?' preflight for A2MC setup | `hook:require-run-skill-before-submit.py`, `skill:a2mc-init`, `skill:ats-run-workflow` +22 |
| `tools/check_setup_report.py` | CLI | Does a case have its model setup report, with every required section, a row for the round being designed, and a setup unchanged since its fingerprint? | `hook:require-setup-report-before-ensemble-design.py`, `skill:calibration-discipline`, `skill:onboard-case` +4 |
| `tools/check_shared_core.py` | CLI | Check that the marked shared core of a file is identical to another branch's copy, holds no private block, and fits a byte budget | `skill:cherrypick-from-main` |
| `tools/check_skill_claims.py` | CLI | Verify a log's "Skills and memory invoked" claim against what was ACTUALLY invoked | `hook:require-run-skill-before-submit.py`, `skill:calibration-discipline`, `skill:calibration-log` +10 |
| `tools/check_skill_model_lists.py` | CLI | Check that a skill naming one adapter model's run skill names every adapter model's run skill | `skill:a2mc-init`, `skill:model-evolution`, `skill:onboard-case` +9 |
| `tools/check_skill_registry.py` | CLI | Mechanical skill-registry + contract health check for A2MC (no LLM, no deps) | `skill:add-skill`, `skill:add-tool`, `skill:calibration-discipline` +37 |
| `tools/check_source_notes.py` | CLI | Keep incident detail in the dev logs and out of source docstrings | `hook:pre-commit`, `TODO.md` |
| `tools/check_stage_ready.py` | CLI | Which SETUP STAGE is this clone in, and is that stage mechanically complete? | `hook:remind-setup-stage.py`, `hook:session-start.py`, `skill:a2mc-init` +10 |
| `tools/check_stem_pairing.py` | CLI | Assert the STEM INVARIANT: every `phase_results/{stem}/` has a matching `logs/{stem}.md` | `hook:remind-calibration-discipline.py`, `skill:calibration-discipline`, `skill:calibration-log` +3 |
| `tools/check_template_site_free.py` | CLI | Check that a model's template case carries no site content: the site-free gate for `use_cases/<Model>_template/` | `skill:onboard-model`, `skill:round-housekeeping`, `skill:setup-discipline` +2 |
| `tools/check_tool_routed.py` | CLI | Is every command-line script named by the skill that uses it? A new one must be, at commit | `skill:add-tool`, `hook:pre-commit` |
| `tools/check_version_consistency.py` | CLI | Guard the A2MC version number against collision and drift | `skill:log`, `memory:feedback_commit_only_your_own_changes`, `hook:pre-commit` +2 |
| `tools/check_watcher_state.py` | CLI | Report whether a `watch_slurm_array.sh` watcher is alive, finished, or silently dead | `hook:check-records-on-stop.py`, `hook:remind-arm-monitoring.py`, `skill:arm-hpc-monitoring` +9 |
| `tools/check_workflow_state_offline.py` | CLI | Invariant checker for the offline resume state (`workflow_state_offline_r{RR}.json`) | `hook:remind-calibration-discipline.py`, `hook:session-start.py`, `skill:calibration-discipline` +12 |

### Validators

| script | | summary | named by |
|---|---|---|---|
| `scripts/validate_ats_ensemble.py` | CLI | Validate a materialized ATS ensemble before submission: decks, input files, bounds, baseline and submit scripts | `skill:ats-run-workflow`, `skill:phase0-design` |
| `scripts/validate_dvmdostem_ensemble.py` | CLI | Validate a materialized DVM-DOS-TEM ensemble before submission: parameter folders, run files, bounds, baseline, run scripts and output switches | `skill:dvmdostem-run-workflow`, `skill:phase0-design`, `skill:phase5-testing` +1 |
| `scripts/validate_ecosim_ensemble.py` | CLI | Validate a materialized EcoSIM ensemble before submission — a hard pre-submit gate | `skill:ats-run-workflow`, `skill:diagnose-forensics`, `skill:ecosim-run-workflow` +3 |
| `scripts/validate_ecosys_ensemble.py` | CLI | Validate a materialized ecosys ensemble before submission: decks, sampled values, untouched files, bounds, baseline, run scripts and output switches | `skill:ecosys-run-workflow`, `skill:phase0-design`, `skill:phase5-testing` +2 |
| `scripts/validate_model_ensemble.py` | CLI | Check a materialized ensemble against its sampled matrix, for any adapter model, before it is submitted | `skill:ats-run-workflow`, `skill:dvmdostem-run-workflow`, `skill:ecosim-run-workflow` +2 |
| `scripts/validate_pflotran_ensemble.py` | CLI | Validate a materialized PFLOTRAN ensemble before submission — a hard pre-submit gate | `skill:pflotran-run-workflow`, `skill:phase0-design`, `skill:phase5-testing` +1 |
| `tools/validate_adapter_parity.py` | CLI | Compare each model adapter's ModelSpec field population against its siblings | `skill:cherrypick-from-main`, `memory:feedback_per_model_scripts_not_generic`, `TODO.md` |
| `tools/validate_adapter_parser_contract.py` | CLI | Validate an adapter's parser CONTRACT: call shape, record shape, and field completeness | `TODO.md` |
| `tools/validate_against_observations.py` | CLI | Compare runs with a case's validation data, the observations the case never scores | `skill:phase3-diagnosis` |
| `tools/validate_agent_surface.py` | CLI | validate_agent_surface.py — pre-flight validator for the interactive-agent surface | `skill:add-skill`, `skill:memory-checkup`, `skill:refine-skill` +5 |
| `tools/validate_ats_wiki.py` | CLI | validate_ats_wiki.py — ATS-specific codebase-wiki validator series | `skill:generate-codebase-wiki`, `skill:onboard-model`, `skill:validate-rag-chain` +2 |
| `tools/validate_curated_yaml.py` | CLI | validate_curated_yaml.py - Model-generic curated-relationships YAML validator (V2) | `skill:onboard-model`, `skill:validate-rag-chain`, `skill:wire-knowledge-graph` +4 |
| `tools/validate_dvmdostem_wiki.py` | CLI | Validate the DVM-DOS-TEM codebase wiki against the DVM-DOS-TEM source: boundary, commit pins, and the model's own names | `skill:dvmdostem-run-workflow`, `skill:generate-codebase-wiki`, `memory:reference_per_model_kb_build_tools` |
| `tools/validate_ecosim_wiki.py` | CLI | Validate the EcoSIM codebase wiki against the EcoSIM source: boundary, pins, namelist and field names | `skill:generate-codebase-wiki`, `skill:onboard-model`, `skill:validate-rag-chain` +1 |
| `tools/validate_ecosys_wiki.py` | CLI | Validate the Ecosys codebase wiki against the Ecosys source: boundary, commit pins, and the model's own names | `skill:generate-codebase-wiki`, `memory:reference_per_model_kb_build_tools` |
| `tools/validate_model_memory.py` | CLI | Validate a model's adaptive-memory store against what MemoryManager actually READS | `TODO.md` |
| `tools/validate_model_targets.py` | CLI | Validate a backend-dispatched calibration targets.yaml against a model's output registry | `skill:cherrypick-from-main`, `skill:dvmdostem-run-workflow`, `skill:ecosim-run-workflow` +6 |
| `tools/validate_model_wiki.py` | CLI | The shared part of the per-model codebase-wiki validators: the boundary and pin checks and the driver | `skill:onboard-model` |
| `tools/validate_param_list.py` | CLI | Validate a FATES parameter-list CSV against the model parameter file (docs/37) | `skill:port-param-file`, `memory:feedback_verify_pft_identity_across_versions`, `TODO.md` |
| `tools/validate_pflotran_wiki.py` | CLI | Validate the PFLOTRAN codebase wiki against the PFLOTRAN source: boundary, pins and deck cards | `skill:generate-codebase-wiki`, `skill:onboard-model`, `skill:validate-rag-chain` +1 |
| `tools/validate_restart_script.py` | CLI | Validate auto-generated ELM-FATES ensemble restart scripts | `skill:restart-failed-jobs`, `memory:feedback_build_validators_for_all_pitfalls`, `docs/a2mc_reference/skills_catalog.md` |
| `tools/validate_seed_coverage.py` | CLI | Validate curated-seed COVERAGE: every category has a mechanism, every parameter is reachable | `skill:build-rag-from-scratch`, `skill:inject-knowledge`, `skill:onboard-model` +5 |
| `tools/validate_submission_plan.py` | CLI | Pre-flight validation for a Phase 0 ensemble submission | `skill:offline-testing-workflow`, `skill:phase0-design`, `memory:feedback_build_validators_for_all_pitfalls` +2 |
| `tools/validate_targets_config.py` | CLI | validate_targets_config.py — pre-flight validator for a case's targets.yaml | `skill:a2mc-init`, `skill:onboard-case`, `memory:feedback_build_validators_for_all_pitfalls` +2 |
| `tools/validate_wiki_vs_source.py` | CLI | validate_wiki_vs_source.py - Generic wiki-vs-source validator (adapter-kit V1) | `skill:build-rag-from-scratch`, `skill:dvmdostem-run-workflow`, `skill:generate-codebase-wiki` +5 |

### Builders (RAG, indexes, cases)

| script | | summary | named by |
|---|---|---|---|
| `scripts/build_ats_rag.py` | CLI | Build the ATS RAG/GraphRAG index (default profile ats-88356cde) | `skill:cherrypick-from-main`, `skill:onboard-model`, `skill:rebuild-rag` +4 |
| `scripts/build_dvmdostem_rag.py` | CLI | Build the DVM-DOS-TEM knowledge base (vector index and knowledge graph) for a registered profile | `skill:dvmdostem-run-workflow`, `skill:rebuild-rag`, `memory:reference_per_model_kb_build_tools` +1 |
| `scripts/build_ecosim_rag.py` | CLI | Build the EcoSIM RAG/GraphRAG index for the profile covering the commit in use (tools/kb_profile.py), or --profile | `skill:build-rag-from-scratch`, `skill:inject-knowledge`, `skill:onboard-model` +8 |
| `scripts/build_ecosys_rag.py` | CLI | Build the ecosys knowledge base (vector index and knowledge graph) for a registered profile | `skill:rebuild-rag`, `memory:reference_per_model_kb_build_tools`, `TODO.md` |
| `scripts/build_pflotran_rag.py` | CLI | Build the PFLOTRAN RAG index for the profile covering the commit in use (tools/kb_profile.py), or --profile | `skill:build-rag-from-scratch`, `skill:inject-knowledge`, `skill:onboard-model` +6 |
| `scripts/build_rag_index.py` | CLI | Build RAG and GraphRAG indexes for the A2MC version-association infrastructure | `skill:build-rag-from-scratch`, `skill:inject-knowledge`, `skill:onboard-model` +17 |

### Extraction

| script | | summary | named by |
|---|---|---|---|
| `scripts/extract_and_plot_adapter_ensemble.py` | CLI | Extract + plot an ADAPTER (non-FATES) model ensemble's trajectories | `skill:phase1-exploration`, `skill:phase2-screening` |
| `scripts/extract_ats_outputs.py` | CLI | extract_ats_outputs.py — build ats_output_info_<commit>.cdl, the ATS output registry | `skill:generate-codebase-wiki`, `memory:reference_per_model_kb_build_tools`, `TODO.md` |
| `scripts/extract_ats_trajectories.py` | CLI | Extract per-case daily series from an ATS ensemble's observation files, for every series target of a targets file | `skill:ats-run-workflow`, `skill:build-surrogate` |
| `scripts/extract_crossed_ensemble_targets.py` | CLI | Extract the scored-target Y-matrix for a CROSSED TR{N}MG{M} adapter ensemble | `skill:compare-calibration-rounds` |
| `scripts/extract_dvmdostem_outputs.py` | CLI | Build dvmdostem_output_info_<commit>.json, the commit-pinned registry of DVM-DOS-TEM's output variables | `skill:dvmdostem-run-workflow`, `skill:generate-codebase-wiki`, `memory:reference_per_model_kb_build_tools` |
| `scripts/extract_dvmdostem_trajectories.py` | CLI | Extract per-case time series from a DVM-DOS-TEM ensemble's output files, for every target of a targets file | `skill:build-surrogate`, `skill:dvmdostem-run-workflow`, `docs/a2mc_reference/skills_catalog.md` |
| `scripts/extract_ecosim_outputs.py` | CLI | extract_ecosim_outputs.py - Build ecosim_output_info_<commit>.cdl from a | `skill:build-rag-from-scratch`, `skill:generate-codebase-wiki`, `skill:onboard-model` +4 |
| `scripts/extract_ecosim_trajectories.py` | CLI | Extract per-case DAILY FLUX trajectories from an EcoSIM ensemble's h0 tapes | `skill:build-surrogate`, `skill:ecosim-run-workflow` |
| `scripts/extract_ecosys_outputs.py` | CLI | Check the ecosys output registry against the files a real run wrote, and inventory what it wrote | `skill:ecosys-run-workflow`, `skill:generate-codebase-wiki`, `memory:reference_per_model_kb_build_tools` +1 |
| `scripts/extract_ecosys_trajectories.py` | CLI | Extract per-case daily series from an ecosys ensemble's output files, for every target of a targets file | `skill:build-surrogate`, `skill:ecosys-run-workflow`, `docs/a2mc_reference/skills_catalog.md` |
| `scripts/extract_elm_outputs.py` | CLI | extract_elm_outputs.py - Build elm_output_info_<commit>.cdl from ELM source | `skill:build-rag-from-scratch`, `skill:generate-codebase-wiki`, `memory:reference_per_model_kb_build_tools` +5 |
| `scripts/extract_flat_ensemble_targets.py` | CLI | Extract the scored-target Y-matrix for a FLAT `<prefix>case{N}` adapter ensemble | `skill:build-surrogate`, `skill:compare-calibration-rounds`, `skill:ecosys-run-workflow` +6 |
| `scripts/extract_pflotran_outputs.py` | CLI | extract_pflotran_outputs.py — Build pflotran_output_info_<commit>.json, the | `skill:build-rag-from-scratch`, `skill:generate-codebase-wiki`, `skill:onboard-model` +2 |
| `scripts/extract_pflotran_trajectories.py` | CLI | Extract per-case OUTFLOW CONCENTRATION trajectories from a PFLOTRAN ensemble's `*-mas.dat` tapes | `skill:build-surrogate`, `skill:pflotran-run-workflow` |
| `tools/extract_ADSP_RGSP_slim.py` | CLI | extract_ADSP_RGSP_slim.py — fast 2-variable extractor for spinup phases | `skill:arm-hpc-monitoring`, `skill:scientific-analysis`, `memory:feedback_elm_history_files_are_elm_h0` +1 |
| `tools/extract_and_plot_selected_cases.py` | CLI | extract_and_plot_selected_cases.py — extract + V0-check + overlay-plot a SMALL | `skill:compare-calibration-rounds`, `skill:ecosim-run-workflow`, `skill:offline-testing-workflow` +8 |
| `tools/extract_ecosystem_series.py` | lib | Ecosystem-level (site-scalar) calibration-target extraction — the ECO_<var> path | **ORPHAN** |
| `tools/extract_knowledge.py` | CLI | Knowledge Extraction Module for A2MC | `CLAUDE.md`, `docs/a2mc_reference/tools_reference.md`, `phases/phase6_refinement/CLAUDE.md` |
| `tools/extract_land_series.py` | lib | ELM land-column (snow + soil) calibration-target extraction — SNOW_/SOIL_ keys | **ORPHAN** |
| `tools/extract_monthly_variables_FATES.py` | CLI | Extract All Variables from Monthly ELM-FATES Output (Comprehensive) | `skill:arm-hpc-monitoring`, `skill:compare-calibration-rounds`, `skill:offline-testing-workflow` +7 |
| `tools/extract_site_common.py` | lib | Shared readers for the level-dispatched extractors (ecosystem / land site / profile) | **ORPHAN** |

### Plotting

| script | | summary | named by |
|---|---|---|---|
| `tools/plot_ensemble_cases.py` | CLI | Ensemble case visualization — whole-ensemble biomass vs validation targets | `skill:compare-calibration-rounds`, `skill:dvmdostem-run-workflow`, `skill:phase0-design` +7 |
| `tools/plot_kb_network.py` | CLI | Draw the FULL mechanism network of a set of parameters: the knowledge graph's edges plus its gaps | `skill:query-knowledge-base`, `skill:write-report`, `TODO.md` |

### Generators

| script | | summary | named by |
|---|---|---|---|
| `scripts/generate_adapter_calibration_rounds.py` | CLI | Generate a calibration_rounds.yaml round entry for an ADAPTER (non-FATES) model | `skill:onboard-case`, `skill:phase0-design`, `TODO.md` |
| `tools/generate_calibration_rounds.py` | CLI | Scaffold a calibration_rounds.yaml round entry FROM the sourced A2MC configs | `skill:a2mc-init`, `skill:onboard-case`, `skill:phase0-design` |
| `tools/generate_config_graph.py` | CLI | Generate A2MC's configuration knowledge graph: who sets and reads each `A2MC_*` variable, what it | `skill:onboard-model`, `skill:setup-discipline`, `hook:pre-commit` +3 |
| `tools/generate_harness_graph.py` | CLI | Regenerate the harness network: what the agent writes, what governs it, what refuses a commit | `skill:add-skill`, `skill:create-project-agent`, `skill:update-harness-config` +2 |
| `tools/generate_skill_graph.py` | CLI | Regenerate the interactive skill-network graph from the skills on disk | `skill:create-project-agent`, `skill:update-harness-config`, `hook:pre-commit` +1 |
| `tools/generate_tool_index.py` | CLI | Index every script in `tools/` and `scripts/`, and name the ORPHANS no agent-facing doc mentions | `hook:remind-existing-tools.py`, `hook:session-start.py`, `skill:add-tool` +4 |
| `tools/reports/generate_presentation.py` | CLI | A2MC Session Presentation Generator | `memory:MEMORY`, `memory:reference_presentation_pipeline`, `CLAUDE.md` |
| `tools/reports/generate_video.py` | CLI | A2MC Session Report Video Generator | `memory:reference_presentation_pipeline`, `CLAUDE.md` |

### Submission

| script | | summary | named by |
|---|---|---|---|
| `scripts/submit_adapter_ensemble_batched.py` | CLI | Submit an adapter ensemble in WAVES that respect the scheduler's submission ceiling | `skill:arm-hpc-monitoring`, `skill:phase0-design`, `TODO.md` |
| `tools/submit_ensemble.sh` | CLI | A2MC Submit Ensemble Script | `hook:block-unregistered-sbatch.py`, `CLAUDE.md`, `TODO.md` +2 |
| `tools/submit_experiment.sh` | CLI | A2MC Submit Experiment Script | `skill:offline-testing-workflow`, `memory:feedback_trace_full_flow`, `memory:project_hpc_experiment_flow` +1 |
| `tools/submit_run.py` | CLI | Submit a run with sbatch AND register it in the case's run ledger, in one step | `hook:block-unregistered-sbatch.py`, `hook:require-run-skill-before-submit.py`, `skill:arm-hpc-monitoring` +20 |

### Runners

| script | | summary | named by |
|---|---|---|---|
| `scripts/run_ats_smoke_ensemble.py` | CLI | Submit a two-case ATS ensemble at the corners of a parameter list, to test the backend on a live scheduler | `skill:ats-run-workflow`, `skill:onboard-model` |
| `scripts/run_dvmdostem_smoke_ensemble.py` | CLI | Stage and submit a two-case DVM-DOS-TEM smoke run: every listed parameter at its lower bound, and every one at its upper | `skill:dvmdostem-run-workflow`, `docs/a2mc_reference/skills_catalog.md` |
| `scripts/run_ecosim_smoke_ensemble.py` | CLI | Submit a tiny REAL EcoSIM ensemble to validate the backend against live Slurm | `skill:ats-run-workflow`, `skill:ecosim-run-workflow`, `skill:pflotran-run-workflow` +2 |
| `scripts/run_ecosys_smoke_ensemble.py` | CLI | Stage and submit a two-case Ecosys smoke run: every listed parameter at its lower bound, and every one at its upper | `skill:ecosys-run-workflow`, `docs/a2mc_reference/skills_catalog.md` |
| `scripts/run_pflotran_smoke_ensemble.py` | CLI | Submit a two-case PFLOTRAN ensemble at the corners of a parameter list, to test the backend on a live scheduler | `skill:onboard-model`, `skill:pflotran-run-workflow` |
| `scripts/run_smoke_ensemble.py` | CLI | Generic model-dispatched smoke-ensemble runner | `skill:ats-run-workflow`, `skill:dvmdostem-run-workflow`, `skill:ecosim-run-workflow` +4 |
| `tools/run_template_validator.py` | CLI | run_template_validator.py - V5 of the A2MC adapter-kit validator suite | `skill:onboard-model` |

### Diagnostics

| script | | summary | named by |
|---|---|---|---|
| `scripts/diagnose_surrogate.py` | CLI | Diagnose one attempt of a surrogate build from its saved predictions on the VALIDATION partition | `skill:build-surrogate`, `TODO.md` |
| `tools/diagnose_ensemble_status.py` | CLI | Diagnose and restart incomplete ELM-FATES ensemble simulations | `skill:onboard-session`, `skill:phase0-design`, `skill:phase1-exploration` +11 |
| `tools/diagnose_qos_failures.py` | CLI | Diagnose which (case, phase) submissions failed when an auto-generated | `skill:arm-hpc-monitoring`, `skill:restart-failed-jobs` |

### Knowledge promotion

| script | | summary | named by |
|---|---|---|---|
| `tools/promote_diagnostic_script.py` | CLI | Promote a reusable diagnostic/analysis script to the permanent library | `skill:calibration-discipline`, `skill:phase3-diagnosis`, `skill:phase6-refinement` +5 |
| `tools/promote_knowledge.py` | CLI | Promote a CASE discovery into its MODEL's knowledge base — the executor the arrow never had | `skill:round-housekeeping`, `memory:feedback_no_case_state_in_memory`, `CLAUDE.md` +1 |
| `tools/promote_surrogate.py` | CLI | The HUMAN GATE between a surrogate that measured well and a surrogate that may be USED | `skill:build-surrogate`, `TODO.md`, `docs/a2mc_reference/skills_catalog.md` |

### Sync

| script | | summary | named by |
|---|---|---|---|

### Other

| script | | summary | named by |
|---|---|---|---|
| `scripts/_wrap_deregister.py` | CLI | Remove dropped skills from the destination's registries | `docs/a2mc_reference/skills_catalog.md` |
| `scripts/_wrap_merge_settings.py` | CLI | Merge the framework's Claude Code hook registrations into a project repo's settings file | `skill:create-project-agent`, `docs/a2mc_reference/skills_catalog.md` |
| `scripts/_wrap_root_docs.py` | CLI | Compose a calibrating project's root CLAUDE.md, README.md and AGENTS.md: its banner on top, the | `skill:create-project-agent`, `docs/a2mc_reference/skills_catalog.md` |
| `scripts/_wrap_scaffold.sh` | CLI | visibility: public | `skill:create-project-agent`, `docs/a2mc_reference/skills_catalog.md` |
| `scripts/ats_worklist.py` | CLI | Emit the list of ATS ensemble cases that still need to run | `skill:ats-run-workflow`, `skill:phase0-design` |
| `scripts/audit_param_list_against_api.py` | CLI | audit_param_list_against_api.py - One-off utility to find renamed/removed | **ORPHAN** |
| `scripts/convert_official_docs.py` | CLI | convert_official_docs.py - Convert FATES tech-doc RST source to Markdown | **ORPHAN** |
| `scripts/create_adapter_parameter_sample.py` | CLI | Generate a parameter sample for an ADAPTER (non-FATES) model's Phase 0 | `hook:require-setup-report-before-ensemble-design.py`, `skill:build-surrogate`, `skill:dvmdostem-run-workflow` +7 |
| `scripts/curated_seed_builder.py` | CLI | curated_seed_builder.py - Implements Recipe G1 from | `skill:build-rag-from-scratch`, `skill:onboard-model`, `memory:reference_per_model_kb_build_tools` +3 |
| `scripts/derive_ats_deck.py` | CLI | derive_ats_deck.py -- derive one ATS input deck from another by a declared, recorded spec | `skill:ats-run-workflow`, `TODO.md` |
| `scripts/dvmdostem_worklist.py` | CLI | Emit the list of DVM-DOS-TEM ensemble cases that still need to run | `skill:dvmdostem-run-workflow`, `skill:phase0-design`, `skill:restart-adapter-ensemble` +1 |
| `scripts/ecosim_worklist.py` | CLI | Build the TODO worklist for a node-packed EcoSIM ensemble run | `skill:ecosim-run-workflow`, `skill:phase0-design`, `TODO.md` |
| `scripts/ecosys_worklist.py` | CLI | Emit the list of ecosys ensemble cases that still need to run | `skill:ecosys-run-workflow`, `skill:phase0-design`, `skill:restart-adapter-ensemble` +1 |
| `scripts/fit_ensemble_surrogate.py` | CLI | Fit, validate and save a surrogate from a completed A2MC ensemble | `skill:build-surrogate`, `TODO.md`, `docs/a2mc_reference/skills_catalog.md` |
| `scripts/given_data_sensitivity.py` | CLI | Sensitivity indices computed DIRECTLY on a space-filling ensemble — no surrogate, no special design | `skill:build-surrogate`, `skill:ecosim-run-workflow`, `skill:phase0-design` +2 |
| `scripts/init_adapter.py` | CLI | init_adapter.py - Walk a new modeler through the A2MC adapter pipeline | `skill:build-rag-from-scratch`, `skill:onboard-model`, `skill:setup-discipline` +5 |
| `scripts/materialize_adapter_crossed.py` | CLI | Materialize a CROSSED adapter ensemble: a primary-surface Morris matrix (N trait rows) | `TODO.md` |
| `scripts/materialize_adapter_ensemble.py` | CLI | Materialize an ADAPTER (non-FATES) model's Phase-0 ensemble from a sampled matrix | `hook:require-setup-report-before-ensemble-design.py`, `skill:ats-run-workflow`, `skill:dvmdostem-run-workflow` +8 |
| `scripts/model_generate_bounds.py` | CLI | Generate a provisional parameter list, with bounds set around each baseline, for any onboarded model | `skill:ats-run-workflow`, `skill:dvmdostem-run-workflow`, `skill:ecosim-run-workflow` +8 |
| `scripts/pflotran_worklist.py` | CLI | Emit the list of PFLOTRAN ensemble cases that still need to run | `skill:pflotran-run-workflow`, `skill:phase0-design`, `TODO.md` |
| `scripts/rag_bump.py` | CLI | rag_bump.py - Orchestrate a RAG profile bump (T1 / T2 / T3) | `docs/a2mc_reference/rag_build_roadmap.md`, `docs/a2mc_reference/user_guide.md`, `docs/a2mc_reference/version_association_howto.md` +1 |
| `scripts/rag_list.py` | CLI | rag_list.py - List registered RAG milestones | `skill:a2mc-init`, `TODO.md`, `docs/a2mc_reference/user_guide.md` +2 |
| `scripts/rag_match.py` | CLI | rag_match.py - Match a user's E3SM checkout to a milestone, with bump advisor | `skill:a2mc-init`, `skill:onboard-case`, `skill:query-knowledge-base` +7 |
| `scripts/repin_ats_wiki.py` | CLI | repin_ats_wiki.py -- carry the ATS codebase wiki to another ATS commit, re-pinning every citation | `skill:generate-codebase-wiki`, `memory:reference_per_model_kb_build_tools`, `TODO.md` |
| `scripts/repin_dvmdostem_wiki.py` | CLI | Carry the DVM-DOS-TEM codebase wiki to another DVM-DOS-TEM commit, in a new directory, re-pinning every citation | `skill:dvmdostem-run-workflow`, `skill:generate-codebase-wiki`, `memory:reference_per_model_kb_build_tools` |
| `scripts/repin_ecosim_wiki.py` | CLI | Carry the EcoSIM codebase wiki to another EcoSIM commit, in a new directory, re-pinning every citation | `skill:generate-codebase-wiki`, `memory:reference_per_model_kb_build_tools` |
| `scripts/repin_ecosys_wiki.py` | CLI | Carry the Ecosys codebase wiki to another Ecosys commit, in a new directory, re-pinning every citation | `skill:generate-codebase-wiki`, `memory:reference_per_model_kb_build_tools` |
| `scripts/repin_model_wiki.py` | CLI | The shared part of the EcoSIM and PFLOTRAN wiki re-pinners: carry a codebase wiki to another commit | `skill:onboard-model` |
| `scripts/repin_pflotran_wiki.py` | CLI | Carry the PFLOTRAN codebase wiki to another PFLOTRAN commit, in a new directory, re-pinning every citation | `skill:generate-codebase-wiki`, `memory:reference_per_model_kb_build_tools` |
| `scripts/seed_memory_from_yaml.py` | CLI | Seed A2MC Memory from User-Curated YAML File | `skill:inject-knowledge`, `docs/a2mc_reference/user_guide.md` |
| `scripts/setup_clone.sh` | CLI | setup_clone.sh — one-time per-clone setup for an A2MC clone | `hook:remind-setup-stage.py`, `hook:session-start.py`, `skill:a2mc-init` +13 |
| `scripts/surrogate_sobol_indices.py` | CLI | Compute Sobol' indices by running a large Saltelli design through a FITTED SURROGATE | `skill:build-surrogate`, `TODO.md`, `docs/a2mc_reference/skills_catalog.md` |
| `scripts/verify_mode_aware.py` | CLI | verify_mode_aware.py - Mode-aware RAG retrieval verification harness | `docs/a2mc_reference/mode_aware_howto.md`, `docs/a2mc_reference/mode_aware_workflow.md`, `docs/a2mc_reference/rag_validation_workflow.md` +2 |
| `scripts/verify_phase4.py` | CLI | verify_phase4.py - Phase 4 closeout verification | `docs/a2mc_reference/user_guide.md`, `docs/a2mc_reference/version_association_howto.md`, `docs/a2mc_reference/version_association_workflow.md` |
| `scripts/wrap_for_project_agent.sh` | CLI | visibility: public | `skill:create-project-agent`, `TODO.md`, `docs/a2mc_reference/skills_catalog.md` |
| `scripts/write_trajectory_acceptance.py` | CLI | Write a sequence emulator's `acceptance.json` from its saved predictions, through the shared writer | `skill:build-surrogate`, `TODO.md` |
| `tools/adapter_conformance_validator.py` | CLI | adapter_conformance_validator.py - Validate an adapter scaffold against the | `skill:cherrypick-from-main`, `skill:onboard-model`, `TODO.md` |
| `tools/adopt_project_harness.py` | CLI | Adopt the project-harness templates into a project agent's own folder | `skill:create-project-agent` |
| `tools/agent_benchmark.py` | CLI | Cold-start agent benchmark: check the item bank, sample it, render a prompt, grade, score, compare | `skill:self-evals`, `TODO.md` |
| `tools/ats_evaluate_case.py` | CLI | Score one finished ATS case against a case's targets.yaml, through the ATS backend's own reductions | `skill:ats-run-workflow` |
| `tools/ats_validate_against_observations.py` | CLI | Compare an ATS run with its case's validation data, month by month, through the shared validation driver | `skill:phase3-diagnosis` |
| `tools/auto_rebuild.py` | lib | auto_rebuild.py - Tier-aware drift handler for the orchestrator alignment hook | `docs/a2mc_reference/rag_build_roadmap.md`, `docs/a2mc_reference/user_guide.md`, `docs/a2mc_reference/version_association_howto.md` |
| `tools/backfill_model_template.py` | CLI | Build a model's template case from its first real case plus the shared `use_cases/TEMPLATE/` | `skill:onboard-case`, `skill:onboard-model`, `skill:round-housekeeping` +3 |
| `tools/bayesian_optimization/acquisition.py` | lib | Feasibility-weighted expected improvement on the violation `V` -- docs/42 stage S2 | `skill:build-surrogate`, `TODO.md` |
| `tools/bayesian_optimization/bo_closed_loop.py` | CLI | The closed loop on the physics model -- docs/42 stage S4 | `skill:build-surrogate`, `TODO.md` |
| `tools/bayesian_optimization/bo_loop.py` | CLI | The dry propose step on a completed ensemble -- docs/42 stage S3 | `skill:build-surrogate`, `TODO.md` |
| `tools/bayesian_optimization/bo_replay.py` | CLI | Replay validation for the BO loop -- docs/42 stage S1, the GO/NO-GO gate | **ORPHAN** |
| `tools/bayesian_optimization/objective.py` | CLI | The normalized-violation objective `V` -- docs/42 stage S0 | `skill:build-surrogate`, `TODO.md` |
| `tools/binary_archive_manifest.py` | CLI | Generate and VERIFY the manifest of archived model binaries | `skill:ats-run-workflow`, `skill:model-evolution`, `skill:pflotran-run-workflow` +4 |
| `tools/calendar_blocks.py` | lib | Leap-aware calendar blocking for model history tapes — one implementation, shared | **ORPHAN** |
| `tools/case_parser.py` | lib | case_parser.py - Parse CIME case directories into A2MC ConfigMode | **ORPHAN** |
| `tools/case_script_index.py` | CLI | Generate, or check, the index in a case's `scripts/` and `case_template/` READMEs from each file's own first line | `hook:remind-template-index.py`, `skill:add-tool`, `skill:calibration-discipline` +13 |
| `tools/case_state.py` | CLI | Keep a case's board of open items, CASE_STATE.json, and render the case TODO.md from it | `hook:check-records-on-stop.py`, `hook:remind-governing-checks.py`, `hook:require-read-and-skill-before-write.py` +15 |
| `tools/codebase_wiki_validator.py` | CLI | codebase_wiki_validator.py - Validate a codebase wiki against the source tree | `skill:generate-codebase-wiki`, `skill:onboard-model`, `skill:validate-rag-chain` +6 |
| `tools/compare_netcdf_science.py` | CLI | Compare two run directories' NetCDF outputs on their DATA, not their bytes | **ORPHAN** |
| `tools/compare_rounds.py` | CLI | Cross-Round Comparison Tool for Subset Replay | `skill:compare-calibration-rounds` |
| `tools/config.py` | CLI | A2MC Configuration Module | `skill:calibration-discipline`, `skill:offline-testing-workflow`, `skill:phase6-refinement` +14 |
| `tools/config_graph.py` | CLI | Who SETS and who READS an A2MC_* configuration variable — the repo's own config graph | `skill:onboard-model`, `hook:pre-commit`, `TODO.md` |
| `tools/cost_functions.py` | CLI | Cost Functions for A2MC Calibration | `skill:ecosys-run-workflow`, `skill:phase2-screening`, `memory:reference_calibration_vs_validation_data_taxonomy` +4 |
| `tools/count_param_list.py` | CLI | Print the number of sampled parameters (Morris/Sobol columns) in a parameter list | `TODO.md` |
| `tools/create_case.sh` | CLI | A2MC Create Case Script | `skill:ecosim-run-workflow`, `skill:offline-testing-workflow`, `skill:phase0-design` +11 |
| `tools/create_use_case.py` | CLI | Scaffold a new use case directory from use_cases/TEMPLATE (or an existing case) | `skill:a2mc-init`, `skill:onboard-case`, `skill:onboard-model` +6 |
| `tools/cross_milestone_validator.py` | CLI | cross_milestone_validator.py - Compare applies_in: tagging across milestones | `docs/a2mc_reference/mode_aware_howto.md`, `docs/a2mc_reference/mode_aware_workflow.md`, `docs/a2mc_reference/rag_validation_workflow.md` +1 |
| `tools/describe_mode.py` | CLI | describe_mode.py — print the active A2MC run configuration ("mode") | `skill:compare-calibration-rounds`, `skill:model-code-trace`, `skill:onboard-case` +9 |
| `tools/downstream.py` | lib | Is this tree a downstream copy of A2MC, or the development repo? | `skill:sync-downstream`, `memory:reference_artifact_visibility_map`, `hook:pre-commit` +1 |
| `tools/draft_benchmark_items.py` | CLI | Draft agent-benchmark item candidates from the lapses that self-review logs record, ranked and counted by mistake class | `skill:self-evals`, `TODO.md` |
| `tools/dvmdostem_evaluate_case.py` | CLI | Score one finished DVM-DOS-TEM case against a case's targets.yaml, through the DVM-DOS-TEM backend's own reductions | `skill:dvmdostem-run-workflow`, `skill:phase1-exploration`, `docs/a2mc_reference/skills_catalog.md` |
| `tools/dvmdostem_validate_against_observations.py` | CLI | Compare a DVM-DOS-TEM run with its case's validation data, month by month, through the shared validation driver | `skill:phase3-diagnosis` |
| `tools/ecosim_check_input_compat.py` | CLI | Pre-submit input↔binary compatibility check for EcoSIM | `memory:feedback_per_model_scripts_not_generic`, `TODO.md` |
| `tools/ecosim_evaluate_case.py` | CLI | EcoSIM obs<->sim alignment + case evaluation — thin shim (roadmap L3.1) | `skill:ecosim-run-workflow`, `memory:feedback_per_model_scripts_not_generic`, `TODO.md` |
| `tools/ecosim_param_source_map.py` | CLI | Resolve EcoSIM parameter-file names to every source site that reads and uses them, at one COMMIT | `skill:generate-codebase-wiki`, `skill:validate-rag-chain`, `memory:reference_per_model_kb_build_tools` |
| `tools/ecosim_validate_against_observations.py` | CLI | Compare an EcoSIM run with its case's validation data, month by month, through the shared validation driver | `skill:phase3-diagnosis` |
| `tools/ecosys_evaluate_case.py` | CLI | Score one finished Ecosys case against a case's targets.yaml, through the Ecosys backend's own reductions | `skill:ecosys-run-workflow`, `docs/a2mc_reference/skills_catalog.md` |
| `tools/ecosys_validate_against_observations.py` | CLI | Compare an ecosys run with its case's validation data, month by month, through the shared validation driver | `skill:ecosys-run-workflow`, `skill:phase3-diagnosis`, `docs/a2mc_reference/skills_catalog.md` |
| `tools/elm_ecosystem_variables.py` | lib | ELM ecosystem-level (site-scalar) output-variable registry for ECO_ targets | **ORPHAN** |
| `tools/ensemble_auto_monitor.sh` | CLI | ensemble_auto_monitor.sh — A2MC generic HPC ensemble auto-monitor | `skill:arm-hpc-monitoring`, `skill:offline-testing-workflow`, `skill:phase0-design` +2 |
| `tools/estab_exp_make_param_files.py` | CLI | PFT10 Establishment Experiment — Variant Param File Generator | `skill:offline-testing-workflow` |
| `tools/evaluate_case.py` | lib | Evaluate a Single Case Against Validation Targets | `skill:a2mc-init`, `skill:onboard-case`, `memory:project_adapter_kit_branch_strategy` +4 |
| `tools/fates_output_variables.py` | lib | FATES Output Variable Registry - Single Source of Truth | `memory:reference_calibration_vs_validation_data_taxonomy`, `docs/a2mc_reference/fates_data_reference.md` |
| `tools/fates_utils.py` | lib | FATES Data Utilities for A2MC | `memory:feedback_performance_experiment_is_the_objective`, `memory:project_adapter_kit_branch_strategy`, `CLAUDE.md` +3 |
| `tools/figure_provenance.py` | CLI | Save a figure together with its provenance and a caption draft, in one call | `hook:check-records-on-stop.py`, `skill:calibration-discipline`, `skill:plotting` +3 |
| `tools/fill_param_list_columns.py` | CLI | Fill a parameter list's `default` column from the model checkout's parameter files and its `baseline` column from the case's base files | `skill:onboard-case`, `skill:onboard-model`, `skill:phase0-design` +1 |
| `tools/graph_gaps.py` | CLI | Check and promote KNOWLEDGE-GRAPH GAP CANDIDATES: nodes and edges the model's graph lacks | `skill:inject-knowledge`, `skill:phase6-refinement`, `skill:query-knowledge-base` +4 |
| `tools/harness_query.py` | CLI | Ask the harness what governs a path, what depends on a thing, and where a contract lives | `hook:remind-governing-checks.py`, `skill:add-skill`, `skill:create-project-agent` +5 |
| `tools/hpc_utils.py` | lib | HPC Utilities for A2MC | `CLAUDE.md`, `docs/a2mc_reference/user_guide.md` |
| `tools/kb_build_guards.py` | lib | The guards an adapter knowledge-base build runs on itself, and the stage it builds in | `hook:remind-per-model-kb-tools.py`, `skill:build-rag-from-scratch`, `skill:rebuild-rag` +1 |
| `tools/kb_index_sync.py` | lib | Bring a knowledge base's vector index in line with the chunks its inputs now produce, in proportion | `skill:rebuild-rag`, `memory:reference_per_model_kb_build_tools` |
| `tools/kb_network.py` | CLI | Query the knowledge base for the parameter-mechanism-output network around a set of names | `hook:remind-kb-before-source.py`, `hook:remind-per-model-kb-tools.py`, `skill:diagnose-forensics` +12 |
| `tools/kb_patch.py` | CLI | Patch a registered knowledge base IN PLACE for a small change to the model source | `skill:generate-codebase-wiki`, `skill:model-evolution`, `skill:onboard-model` +3 |
| `tools/kb_profile.py` | CLI | Resolve which registered knowledge-base profile describes the model commit in use | `hook:remind-governing-checks.py`, `hook:remind-per-model-kb-tools.py`, `skill:build-rag-from-scratch` +14 |
| `tools/land_output_variables.py` | lib | ELM land-column (snow + soil) output-variable registry for SNOW_/SOIL_ targets | **ORPHAN** |
| `tools/mode_metadata_validator.py` | CLI | mode_metadata_validator.py - Tier 4 of the RAG validation triangle | `memory:feedback_build_validators_for_all_pitfalls`, `docs/a2mc_reference/codebase_wiki_generation_roadmap.md`, `docs/a2mc_reference/mode_aware_howto.md` +4 |
| `tools/model_archive_build.sh` | CLI | model_archive_build.sh — archive a model's built executable, keyed by branch+commit | `skill:a2mc-init`, `skill:onboard-case`, `skill:onboard-model` +2 |
| `tools/model_build_lineage.py` | CLI | Generate a model's build lineage, MODEL_BUILDS.md in its template: which archived build each case's finished rounds ran, what each build changes, and which records and knowledge-base patches describe it | `skill:model-evolution`, `skill:onboard-case`, `skill:phase0-design` +2 |
| `tools/model_check_input_compat.py` | CLI | Generic pre-submit input↔binary version-compat guard for ANY onboarded model | `skill:diagnose-forensics`, `skill:ecosim-version-drift`, `skill:onboard-case` +4 |
| `tools/model_ensemble_status.py` | CLI | Ensemble status monitor for a model's standalone-run ensemble | `skill:arm-hpc-monitoring`, `skill:calibration-discipline`, `skill:diagnose-forensics` +8 |
| `tools/model_evaluate_case.py` | CLI | Generic model-dispatched obs<->sim alignment + case evaluation (roadmap L3.1) | `skill:diagnose-forensics`, `skill:onboard-model`, `TODO.md` |
| `tools/model_knowledge_store.py` | lib | Resolve and load the MODEL layer of A2MC's adaptive memory | `skill:onboard-case`, `skill:query-knowledge-base`, `CLAUDE.md` +1 |
| `tools/model_preflight.py` | CLI | Generic model preflight — version + PFT inventory for ANY onboarded model | `skill:a2mc-init`, `skill:onboard-case`, `skill:onboard-model` +5 |
| `tools/model_script_set.py` | CLI | The set of scripts every onboarded model has, and whether one model has each of them | `skill:onboard-case`, `skill:onboard-model`, `skill:setup-discipline` +2 |
| `tools/model_validate_against_observations.py` | lib | Read an adapter model's run month by month for the validation comparison, and run the shared driver with that reader | `skill:onboard-model`, `skill:phase3-diagnosis`, `TODO.md` |
| `tools/model_version.py` | CLI | model_version.py - Detect ELM + FATES git state from an E3SM checkout | `docs/a2mc_reference/version_association_workflow.md` |
| `tools/modify_fates_parameters.py` | CLI | FATES Parameter Modification Tool | `skill:add-fates-parameter`, `skill:offline-testing-workflow`, `skill:phase0-design` +6 |
| `tools/optimize_function.py` | lib | Optimize Parameter Sets Using Multi-Target Cost Function | `skill:onboard-case`, `CLAUDE.md`, `TODO.md` +2 |
| `tools/package_surrogate.py` | CLI | Bundle a trained surrogate into something a person who does not have A2MC can actually load | `skill:build-surrogate`, `docs/a2mc_reference/skills_catalog.md` |
| `tools/param_spec.py` | CLI | Canonical FATES parameter-list loader (docs/37 — parameter-naming refactor) | `skill:onboard-case`, `skill:onboard-model`, `skill:phase0-design` +1 |
| `tools/param_transforms.py` | CLI | Derived-parameter transforms for the A2MC parameter list (scoping: dev_logs/20260710a) | **ORPHAN** |
| `tools/pflotran_evaluate_case.py` | CLI | PFLOTRAN obs<->sim alignment + case evaluation (the model's parallel of | `skill:pflotran-run-workflow`, `skill:phase1-exploration`, `skill:phase6-refinement` +1 |
| `tools/pflotran_validate_against_observations.py` | CLI | Compare a PFLOTRAN run with its case's validation data, month by month, through the shared validation driver | `skill:phase3-diagnosis` |
| `tools/phase_logger.py` | CLI | Phase Logger for A2MC Workflow | `skill:calibration-log`, `skill:write-report`, `memory:feedback_ask_where_else_this_contract_lives` +6 |
| `tools/populate_experiments.py` | CLI | Populate experiment entries into workflow_state.json for Phase 6 resume | **ORPHAN** |
| `tools/port_param_file.py` | CLI | Port a calibrated parameter file across model (e.g. FATES API) versions | `skill:port-param-file`, `memory:feedback_port_tuned_base_param_file_across_versions`, `docs/a2mc_reference/skills_catalog.md` |
| `tools/prior_art.py` | CLI | Has this been investigated before? Search a case's logs and REPORT THEIR CORRECTION STATUS | `skill:build-surrogate`, `skill:calibration-discipline`, `skill:phase3-diagnosis` +1 |
| `tools/profile_completeness_validator.py` | CLI | profile_completeness_validator.py - Statistical coverage check for a built profile | `docs/a2mc_reference/mode_aware_howto.md`, `docs/a2mc_reference/mode_aware_workflow.md`, `docs/a2mc_reference/rag_validation_workflow.md` +1 |
| `tools/rag_diff.py` | CLI | rag_diff.py - Compare two A2MC RAG/GraphRAG profiles and emit a Markdown diff report | `skill:onboard-model`, `skill:validate-rag-chain`, `memory:feedback_per_model_scripts_not_generic` +6 |
| `tools/rag_manifest.py` | CLI | rag_manifest.py - Milestone registry CRUD | `docs/a2mc_reference/version_association_workflow.md` |
| `tools/rag_metadata.py` | CLI | rag_metadata.py - Read / write per-RAG-profile metadata | `docs/a2mc_reference/version_association_workflow.md` |
| `tools/rag_refresh.py` | lib | rag_refresh.py - Pure-Python T1 metadata refresh for a registered RAG profile | `docs/a2mc_reference/user_guide.md` |
| `tools/rag_selector.py` | CLI | rag_selector.py - Match a user's ELM-FATES checkout to a registered milestone | `memory:reference_per_model_kb_build_tools`, `docs/a2mc_reference/version_association_workflow.md` |
| `tools/read_reduced.py` | CLI | read_reduced.py -- resolve the CORRECT time-axis reduction for a model output variable | `TODO.md` |
| `tools/record_run_status.py` | CLI | record_run_status.py -- the per-simulation RUN LEDGER, written in real time by Phase 5 | `hook:check-records-on-stop.py`, `skill:arm-hpc-monitoring`, `skill:build-surrogate` +8 |
| `tools/regen_ensemble_milestone_plot.sh` | CLI | regen_ensemble_milestone_plot.sh — A2MC generic milestone ensemble-plot regen | `skill:arm-hpc-monitoring`, `skill:compare-calibration-rounds`, `skill:phase0-design` +3 |
| `tools/render_kg_html.py` | CLI | Render a RAG profile's knowledge graph as self-contained interactive HTML pages | `hook:remind-kg-html.py`, `skill:model-evolution`, `skill:onboard-model` +4 |
| `tools/render_report_pdfs.sh` | CLI | Render a case's markdown reports to PDF, each beside its markdown with the same stem | `skill:markdown-to-pdf` |
| `tools/reply_number_check.py` | CLI | Find the numbers and clock times in a turn's final reply that nothing the turn read contains | `hook:check-reply-numbers.py`, `skill:self-evals`, `TODO.md` |
| `tools/reports/inject_speaker_notes.py` | CLI | Inject narration JSON into Marp slide deck as speaker notes | **ORPHAN** |
| `tools/reports/verify_slides.py` | CLI | Verify a Marp slide deck PDF for content overflow | **ORPHAN** |
| `tools/retired_names.py` | CLI | Retired A2MC_* configuration names, each with its successor, and the refusal every reader runs | `skill:sync-downstream`, `TODO.md` |
| `tools/review_pending_knowledge.py` | CLI | review_pending_knowledge.py — human-in-the-loop curation of proposed Tier-3 knowledge | `skill:calibration-discipline`, `skill:curate-knowledge`, `skill:inject-knowledge` +6 |
| `tools/round_binary.py` | CLI | Which binary a round's NEW runs must use, whether a run is bound to it, and which verified changes await a decision | `skill:ecosim-run-workflow`, `skill:phase4-hypothesis`, `skill:phase5-testing` +3 |
| `tools/round_paths.py` | CLI | Round-aware path resolution for A2MC calibration artifacts | **ORPHAN** |
| `tools/score_adapter_variants.py` | CLI | Score a set of adapter-model experiment variants against a case's validation targets | `TODO.md` |
| `tools/screen_model_ensemble.py` | CLI | Rank an ensemble's cases against the case's validation targets, from the Phase 1 Y matrix | `skill:ecosys-run-workflow`, `skill:onboard-model`, `skill:phase2-screening` +1 |
| `tools/script_effects.py` | CLI | What a script WRITES, DELETES and EXECUTES, read from its code: the lines to know before running it | `hook:remind-read-script-before-run.py`, `memory:MEMORY`, `memory:feedback_read_a_script_end_to_end_before_running_or_editing` +2 |
| `tools/self_eval_report.py` | CLI | A self-evaluation report's data and figures: a review series' scores beside the work, the PI's messages and the context compactions, and its lapses dated one by one | `skill:calibration-discipline`, `skill:self-evals`, `TODO.md` |
| `tools/self_eval_score.py` | CLI | Score a self-review log out of 100 from its tagged findings: each finding deducts its class's weight, scaled by who caught it | `hook:require-read-and-skill-before-write.py`, `skill:calibration-discipline`, `skill:self-evals` +4 |
| `tools/session_report.py` | lib | Session Report Generator | `skill:calibration-log`, `CLAUDE.md`, `TODO.md` |
| `tools/session_tmpdir.py` | lib | The TMPDIR a Claude Code session in this clone hands to the agent's shell -- one definition, read | `hook:block-forbidden-writes.py`, `hook:session-start.py`, `memory:feedback_no_temp_files_on_home_use_cfs` |
| `tools/setup_fingerprint.py` | CLI | Record, or check against the current files, the fingerprint of a case's setup: every input its model declares as setup, hashed from the case's sourced config | `skill:onboard-case`, `skill:phase0-design`, `skill:round-housekeeping` +2 |
| `tools/skill_graph.py` | CLI | The skill graph — answer "when I invoke skill X, which skills are related, and did I miss one?" | `TODO.md` |
| `tools/skill_models.py` | CLI | Which models does a skill belong to, and which skills does a model list need? | `skill:add-skill`, `skill:create-project-agent`, `skill:port-param-file` +2 |
| `tools/smoke_test_skills.py` | CLI | Tier-2 deterministic smoke harness for the A2MC interactive-agent skill layer | `skill:add-skill`, `skill:refine-skill`, `TODO.md` |
| `tools/snapshot_validator.py` | CLI | snapshot_validator.py - End-to-end snapshot test of mode-aware retrieval | `docs/a2mc_reference/mode_aware_howto.md`, `docs/a2mc_reference/mode_aware_workflow.md`, `docs/a2mc_reference/rag_validation_workflow.md` +1 |
| `tools/split_benchmark_provenance.py` | CLI | Split an agent-benchmark item bank into the bank that can ship and a private record of where each item came from | `skill:self-evals`, `TODO.md` |
| `tools/stamp_figure_provenance.py` | CLI | Which version of its script drew this figure, and has the computation changed since? | `skill:plotting` |
| `tools/step_preflight.py` | CLI | Before a step starts: the procedure, templates, memories and checks that govern it, and the mistakes this case made in steps like it | `hook:remind-existing-tools.py`, `hook:remind-governing-checks.py`, `hook:require-preflight-before-new-stem.py` +7 |
| `tools/subdaily_window_reduce.py` | lib | Growing-season, fixed-hour-window mean — a model-agnostic array reducer | `TODO.md` |
| `tools/surrogate_build_ledger.py` | CLI | The record of one surrogate build: its declarations, its attempts, its one final test and its exit | `skill:build-surrogate`, `TODO.md` |
| `tools/targets_loader.py` | lib | Generic validation-target loader (framework-level, site-agnostic) | `skill:onboard-model`, `memory:feedback_placeholder_targets_structure_not_values`, `TODO.md` |
| `tools/validation_series.py` | lib | Read and check a case's validation spec: the observations a round compares with but never scores | `skill:phase3-diagnosis`, `TODO.md` |
| `tools/verify_parameter_file.py` | CLI | Verify FATES Parameter File Against Ensemble Matrix | `skill:offline-testing-workflow`, `TODO.md` |
| `tools/watch_slurm_array.sh` | CLI | Watch a SLURM job array and publish its state to a FILE, not only to a log | `hook:check-records-on-stop.py`, `skill:arm-hpc-monitoring`, `skill:ats-run-workflow` +4 |
| `tools/whoami.py` | CLI | Who is this session working with? Resolve it, do not guess it | `hook:greet-on-setup.py`, `skill:a2mc-init`, `skill:calibration-log` +6 |
| `tools/workflow_state_offline.py` | CLI | Offline-agent resume state (docs/31) | `skill:calibration-discipline`, `skill:calibration-goal`, `skill:calibration-log` +11 |
| `tools/workflow_status.py` | CLI | Master Workflow Status Tracker for A2MC | `CLAUDE.md`, `docs/a2mc_reference/tools_reference.md` |
| `tools/write_phase_log.py` | CLI | Write an offline calibration PHASE LOG and its paired artifact folder, from one payload | `hook:require-read-and-skill-before-write.py`, `skill:calibration-log`, `AGENTS.md` +1 |
| `tools/yaml_wiki_validator.py` | CLI | yaml_wiki_validator.py - Validate curated_relationships.yaml against the codebase wiki | `skill:cherrypick-from-main`, `skill:onboard-model`, `skill:validate-rag-chain` +9 |

