# A2MC configuration card

GENERATED FILE. Do not edit. Regenerate: `python tools/generate_config_graph.py`. The hand-written meanings are in `docs/a2mc_graph/config_data.yaml`; who sets and reads each variable comes from `tools/config_graph.py`.

## 1. The rule

Every `A2MC_*` variable is one of three kinds, compared by what it means, never by how its name ends:

- **shared**: one name for every model that has the quantity, set in the config files;
- **concept**: a quantity every model has in its own form. A2MC code reads the shared name `A2MC_MODEL_<ROLE>`; each site config sets it from its model's own `A2MC_<MODEL>_<ROLE>` on the next line, and each model's `spec.py` declares the binding;
- **model-only**: a quantity only one model has.

## 2. Layers, in override order

Machine config (`a2mc_noncime_config.sh`), then the site config (`use_cases/<Model>_<Case>/config/<case>_config.sh`), which overrides with a plain `export`, then a round wrapper (`<case>_config_r<N>.sh`), which sources the site config and overrides it again. Template site configs carry placeholders. Run templates and job scripts read values; a Python setter derives a value at run time.

## 3. Shared variables, by category

### Paths: the A2MC checkout, the model checkout, simulation output, extracted results

Shared. One name for every model; each user and case sets the value in the config files.

| variable | meaning | set in | asked by |
|---|---|---|---|
| `A2MC_BASE_INPUT_DIR` | The folder of the base model inputs a case's runs start from: the deck or namelist and every file it names. PFLOTRAN cases set it; EcoSIM and ATS name their inputs by absolute paths inside the namelist or deck. Replaced `A2MC_PFLOTRAN_CASE_DIR` (v2.668). | template site config |  |
| `A2MC_BINARY_ARCHIVE_ROOT` | The folder holding each model's archived binaries, one `<Model>/build_archive` folder per model (the display name in its `spec.py`). The machine config carries a placeholder; a case's site config sets it. Read by `tools/binary_archive_manifest.py` and `tools/model_archive_build.sh`. | machine config (non-CIME), template site config | onboard-model Step 0a |
| `A2MC_DIR` | Set by `tools/populate_experiments.py` to the repository root (with `setdefault`); no tracked code reads it. | set at run time |  |
| `A2MC_EXTRACTED_DATA` | Folder the extracted results are written to. | script or job file, template site config |  |
| `A2MC_MODEL_PATH` | The model's source checkout. Required; it also selects the knowledge-base profile (`rag/milestones.json`). | machine config (CIME), template site config | onboard-model Step 0a; required |
| `A2MC_OUTPUT_DIR` | This round's ensemble output folder, derived from `A2MC_OUTPUT_ROOT`; each case is `A2MC_OUTPUT_DIR/<case>`. | set at run time, template site config |  |
| `A2MC_OUTPUT_ROOT` | Root folder for simulation output. Asked of the user at setup; the site config sets it. | machine config (CIME), template site config | onboard-case round 1A; required |
| `A2MC_ROOT` | The A2MC checkout's root. The machine configs set it from their own location. | machine config (CIME), machine config (non-CIME), script or job file, template site config |  |
| `A2MC_SCRATCH_ROOT` | Scratch root for `tools/hpc_utils.py`. Set by nothing. | nothing |  |

### Model, case, site and round identity

Shared. They say which model, case and round the configs describe.

| variable | meaning | set in | asked by |
|---|---|---|---|
| `A2MC_CALIBRATION_ROUND` | The calibration round number. Set by round wrappers and at run time. | set at run time |  |
| `A2MC_MODEL` | The adapter model the case runs: `ecosim`, `pflotran` or `ats`. Unset means the built-in FATES path (`models/registry.py`). | template site config |  |
| `A2MC_MODEL_VERSION` | The registry's explicit override for which knowledge-base profile of the model to load, after `A2MC_RAG_ACTIVE` (`models/registry.py`, "Rare (mostly for dev/test)"). Set by nothing, by design. Not the model commit a round runs, which is the concept `A2MC_MODEL_COMMIT`. | nothing |  |
| `A2MC_ROUND_CONFIG` | Path of the round wrapper, kept separate from `A2MC_SITE_CONFIG`, which names the base config. | nothing |  |
| `A2MC_RUN_TYPE` | How the round's runs start, such as `spin_up_then_run`; recorded for the round and read by one script. | nothing |  |
| `A2MC_SITE_CONFIG` | Absolute path of the site config itself; read by the setup gate and `ConfigMode` as the sign a site config was sourced. | template site config |  |
| `A2MC_SITE_DESCRIPTION` | One line describing the site. Set, never read. | template site config |  |
| `A2MC_SITE_LAT` | Site latitude, decimal degrees. Set, never read. | template site config |  |
| `A2MC_SITE_LON` | Site longitude, decimal degrees. Set, never read. | template site config |  |
| `A2MC_SITE_NAME` | The site's name. | template site config |  |
| `A2MC_USE_CASE_DIR` | The case folder, `use_cases/<Model>_<Case>/`. | machine config (CIME), machine config (non-CIME), template site config |  |

### Parameter files and the parameter list

Shared. The base files each case's perturbed parameter files are written from. A model with several parameter files uses the numbered surfaces.

| variable | meaning | set in | asked by |
|---|---|---|---|
| `A2MC_BASE_PARAM_FILE` | The base parameter file each case's perturbed file is written from (the primary surface). For ATS and PFLOTRAN it is the input deck itself. | template site config |  |
| `A2MC_BASE_PARAM_FILE_3` | The tertiary base file (for EcoSIM, the microbial parameters). | nothing |  |
| `A2MC_BASE_PARAM_FILE_4` | The quaternary base file (for EcoSIM, the grid and soil file); unset unless a round samples soil properties. | nothing |  |
| `A2MC_MODIFIED_PARAM_FILE` | Placeholder in the `models/_template` CIME run templates, linked as `user_param_file.nc`; set by nothing. | nothing |  |
| `A2MC_PARAM_LIST_FILE` | The parameter list: names, bounds and where each bound came from. | template site config |  |
| `A2MC_SECONDARY_PARAM_FILE` | The secondary base file (for EcoSIM, the management file). Read through the `SECONDARY_ENV_NAMES` tuple at `scripts/create_adapter_parameter_sample.py:319`, which no name pattern sees. | nothing |  |
| `A2MC_SECONDARY_SWEEP` | A crossed sweep over a secondary parameter, such as `PPI:40,120,200,280`, for `scripts/materialize_adapter_crossed.py`. | nothing |  |

### Sampling and ensemble design

Shared. How the parameter space is sampled, how big the ensemble is and how its cases are named.

| variable | meaning | set in | asked by |
|---|---|---|---|
| `A2MC_CASE_LIST_FILE` | A file listing the cases to analyse; read by the orchestrator, Phase 1 and one tool; set by nothing. | nothing |  |
| `A2MC_CASE_NAME_PATTERN` | Case name pattern: `{N}` is the member index, `{PHASE}` the spin-up phase. | script or job file, set at run time, template site config |  |
| `A2MC_ENSEMBLE_MATRIX_FILE` | The sample matrix Phase 0 writes: one row per case, one column per parameter. | template site config |  |
| `A2MC_ENSEMBLE_NAME` | Name of this round's ensemble, identifying the config and the round. | template site config |  |
| `A2MC_ENSEMBLE_PREFIX` | Prefix of the ensemble's case names. | template site config |  |
| `A2MC_N_PARAMS` | Number of parameters in the list. | machine config (CIME), machine config (non-CIME), template site config |  |
| `A2MC_N_SAMPLES` | The design's sample count, its only name since the two older spellings were retired on 2026-11-12 (v2.667). Whether a design uses it depends on `A2MC_SAMPLING_SCHEME`. | machine config (CIME), machine config (non-CIME) |  |
| `A2MC_N_TRAJECTORIES` | For the `morris` scheme only: the number of trajectories. | machine config (CIME), machine config (non-CIME), template site config |  |
| `A2MC_SALIB_PROBLEM_FILE` | The SALib problem file Phase 0 writes beside the sample. | template site config |  |
| `A2MC_SAMPLING_SCHEME` | The sampling design: `morris`, `sobol`, `sobol_seq` or `lhs`. | machine config (CIME), machine config (non-CIME), template site config |  |
| `A2MC_SOBOL_SECOND_ORDER` | For the `sobol` scheme only: whether its design includes second-order terms. | nothing |  |
| `A2MC_SOBOL_SEQ_VALID_SAMPLES` | For the `sobol_seq` scheme only: size of the held-out design used to validate a surrogate. | nothing |  |
| `A2MC_SOBOL_SEQ_VALID_SEED` | Scramble seed of that held-out sequence; a different seed is what makes it independent. | nothing |  |
| `A2MC_TOTAL_ENSEMBLE` | Total ensemble size, computed from the scheme. | template site config |  |
| `A2MC_VALID_MATRIX_FILE` | The held-out sample matrix, drawn with a different scramble seed. | nothing |  |

### Validation targets and scoring windows

Shared. What the runs are scored against, and over which years.

| variable | meaning | set in | asked by |
|---|---|---|---|
| `A2MC_OBS_MONTH` | Observation month for the same (default 7); set by nothing. | nothing |  |
| `A2MC_OBS_YEAR` | Observation year for scoring a FATES experiment (default 2016); set by nothing. | nothing |  |
| `A2MC_VALIDATION_END_YEAR` | Last calendar year of the model run, written into the round record as the run's span (`sim_years`). Not the scored window, which each target names in its own `window_years`. A FATES case sets it and nothing reads it. | template site config |  |
| `A2MC_VALIDATION_FILE` | An older targets-file name read by `tools/config.py`; set by nothing. | nothing |  |
| `A2MC_VALIDATION_START_YEAR` | Calendar year of the model run's first output record (for EcoSIM, `run.nml`'s `start_date`), the anchor that places each record in its calendar year when a target gives no `start_year`. Not the scored window, which each target names in its own `window_years`; setting the first scored year here scores the wrong years without any error. A FATES case sets it and nothing reads it. | template site config |  |
| `A2MC_VALIDATION_TARGETS` | The case's calibration targets file, the targets every run is scored against (`validation/targets.yaml`). The case's validation data, which the runs are not scored against, are a separate spec, `validation/validation_series.yaml`. | template site config |  |

### Run mode and scheduler

Shared. Where and how cases run: on a scheduler or a workstation, and with what resources.

| variable | meaning | set in | asked by |
|---|---|---|---|
| `A2MC_DRY_RUN` | Makes the EcoSIM and PFLOTRAN backends prepare a submission without submitting it. | set at run time |  |
| `A2MC_EXEC_MODE` | Where simulations run: `hpc` (submitted to the scheduler) or `local` (a workstation such as a Mac). Asked at setup; the backends refuse it unset. | machine config (non-CIME) | a2mc-init Step 0; required |
| `A2MC_EXPECTED_CASE_SECONDS` | Measured run time of one case, used to size packed jobs. | nothing |  |
| `A2MC_HPC_ACCOUNT` | The allocation each job is charged to. | template site config | onboard-case round 1A; required |
| `A2MC_HPC_CPUS_PER_TASK` | CPUs per task. | machine config (non-CIME), template site config |  |
| `A2MC_HPC_MPI_RANKS` | MPI ranks per case. | machine config (non-CIME), template site config |  |
| `A2MC_HPC_NODES` | Nodes per job. | machine config (non-CIME), template site config |  |
| `A2MC_HPC_QUEUE` | The scheduler queue or quality of service. | template site config |  |
| `A2MC_HPC_WALLTIME` | Each job's time limit, set from a first test run's measured time. | template site config |  |
| `A2MC_LOCAL_WORKERS` | In local mode, how many cases run at once (default the smaller of 4 and the CPU count). Read by EcoSIM only. | nothing |  |
| `A2MC_MPI_LAUNCH` | MPI launcher prefix for the plain ATS run script written when no run template is named; set by nothing. | nothing |  |
| `A2MC_OMP_NUM_THREADS` | OpenMP threads per rank (default 1). | template site config |  |

### Calibration loop: limits, counters and replay

Shared. The three loop limits, the loop position passed to the logger, and the FATES-era subset replay.

| variable | meaning | set in | asked by |
|---|---|---|---|
| `A2MC_AGENT_MODE` | `online` (session-folder log layout) or `offline` (dated topic stems) for `PhaseLogger`. | set at run time |  |
| `A2MC_CONFIDENCE_THRESHOLD` | Hypothesis confidence that ends skip-testing early (0 to 1). | machine config (CIME), machine config (non-CIME) |  |
| `A2MC_EXPERIMENT_COUNT` | The loop's experiment-cycle counter, passed to `PhaseLogger`. | nothing |  |
| `A2MC_ITERATION` | The skip-testing iteration, passed to `PhaseLogger`. | set at run time |  |
| `A2MC_MAX_EXPERIMENTS` | Most experiment cycles (Phase 3 to 6) in a round. | machine config (CIME), machine config (non-CIME) |  |
| `A2MC_MAX_SKIP_TESTING` | Most skip-testing cycles (Phase 3 to 4) in one experiment cycle. | machine config (CIME), machine config (non-CIME) |  |
| `A2MC_MAX_SURROGATE_ATTEMPTS` | Most attempts in one surrogate build (docs/49). Set in both machine configs; nothing reads it yet. | machine config (CIME), machine config (non-CIME) |  |
| `A2MC_REPLAY_OVERRIDES` | Subset replay: parameter overrides applied to the replayed cases. | nothing |  |
| `A2MC_REPLAY_RANKING_METRIC` | Subset replay: the ranking metric (default `composite_nrmse`). | nothing |  |
| `A2MC_REPLAY_SOURCE_PARAM_DIR` | Subset replay: that round's parameter files. | nothing |  |
| `A2MC_REPLAY_SOURCE_PARAM_PATTERN` | Subset replay: their filename pattern. | nothing |  |
| `A2MC_REPLAY_SOURCE_ROUND` | Subset replay: the earlier round whose top cases Phase 0 re-runs. | nothing |  |
| `A2MC_REPLAY_SOURCE_STATE` | Subset replay: that round's state file. | nothing |  |
| `A2MC_REPLAY_TOP_N` | Subset replay: how many top cases (default 200). | nothing |  |
| `A2MC_SESSION_ID` | The online run's session id, used in log paths and memory records. | set at run time |  |
| `A2MC_SKIP_TESTING_COUNT` | The skip-testing counter, passed to `PhaseLogger`. | nothing |  |

### AI provider

Shared, set in both machine configs, for the online agent's API calls.

| variable | meaning | set in | asked by |
|---|---|---|---|
| `A2MC_AI_API_KEY_ENV` | Name of the environment variable holding the API key; derived from the provider when empty. | machine config (CIME), machine config (non-CIME) |  |
| `A2MC_AI_BASE_URL` | API base URL override, for custom endpoints. | machine config (CIME), machine config (non-CIME) |  |
| `A2MC_AI_DIAG_MAX_TOKENS` | Response token limit for Phase 3 diagnosis calls. | machine config (CIME), machine config (non-CIME) |  |
| `A2MC_AI_MAX_TOKENS` | Response token limit for most calls. | machine config (CIME), machine config (non-CIME) |  |
| `A2MC_AI_MODEL` | The model name; derived from the provider when unset. | machine config (CIME), machine config (non-CIME) |  |
| `A2MC_AI_PROVIDER` | `anthropic`, `openai` or `cborg`. | machine config (CIME), machine config (non-CIME) |  |

### Knowledge base and memory

Shared, except the two FATES definition files.

| variable | meaning | set in | asked by |
|---|---|---|---|
| `A2MC_FATES_OUTPUT_DEF_FILE` | FATES output definition file for the same; set by nothing. | nothing |  |
| `A2MC_FATES_PARAM_DEF_FILE` | FATES parameter definition file for the FATES graph builder (`rag/graph_builder.py`); set by nothing. | nothing |  |
| `A2MC_MEMORY_WRITE_MODE` | `MemoryManager`'s write mode, `interactive` or `propose`; set by nothing. | nothing |  |
| `A2MC_RAG_ACTIVE` | The active knowledge-base profile; the orchestrator's alignment hook sets it from `A2MC_MODEL_PATH`, or a site config pins it. | set at run time, template site config |  |
| `A2MC_RAG_AUTO_REBUILD` | Whether the orchestrator rebuilds the RAG when it detects drift (default false). | machine config (CIME), machine config (non-CIME) |  |
| `A2MC_RAG_DIR` | Root of the RAG storage (default `<repo>/rag`). | machine config (CIME), machine config (non-CIME), set at run time, template site config |  |
| `A2MC_RAG_T3_AUTO_DISTANCE` | Largest FATES API-epoch distance rebuilt automatically (default 100); set by nothing. | nothing |  |

### User and environment

Shared. Who is running A2MC, and with which Python environment, on which machine.

| variable | meaning | set in | asked by |
|---|---|---|---|
| `A2MC_MACHINE` | The machine's name (`pm-cpu` on Perlmutter); read by CIME case creation. | machine config (CIME), machine config (non-CIME) |  |
| `A2MC_MACH_USER` | The user's login username on this machine (on an HPC machine, their HPC username); the account, not the person, whose name is `A2MC_USER_NAME`. Detected and confirmed at setup and recorded per clone in the gitignored `.mach_user` by `tools/whoami.py --set-mach-user`; without a record, `$USER`, then the login account. | machine config (non-CIME) | a2mc-init Step 0 |
| `A2MC_USER_NAME` | The person's name for Author lines, resolved by `tools/whoami.py`. | machine config (CIME), machine config (non-CIME) |  |
| `A2MC_VENV` | The Python environment the machine configs activate. | machine config (CIME), machine config (non-CIME) |  |

### Tool options: monitoring, plotting, packed and task-farm job scripts

Set on a tool's command line or environment for one run of that tool, not in the config files.

| variable | meaning | set in | asked by |
|---|---|---|---|
| `A2MC_AUTOMON_LOG_DIR` | Ensemble monitor: its log folder. | nothing |  |
| `A2MC_CENSUS_JOBIDS` | The job ids read from that file, for the census script. | nothing |  |
| `A2MC_ENSEMBLE_LABEL` | Ensemble monitor: label in its messages. | script or job file |  |
| `A2MC_EXTRACTED_NC_GLOB` | Ensemble monitor: the glob matching extracted files. | script or job file |  |
| `A2MC_LAUNCH_TIME` | Ensemble monitor: when the ensemble was launched. | script or job file |  |
| `A2MC_MAX_CASE_NUM` | Ensemble monitor: highest case number counted. | script or job file |  |
| `A2MC_MILESTONE_STEP` | Ensemble monitor: completed cases between plot regenerations (default 250). | script or job file |  |
| `A2MC_NEEDS_LIST_FILE` | Ensemble monitor: the list of cases still needing extraction. | nothing |  |
| `A2MC_PACKED_CASE_TIMEOUT_S` | Packed-node job script: time limit per case. | nothing |  |
| `A2MC_PACKED_REQUIRED_SYMBOL` | Packed-node job script: a symbol the binary must contain, as a lineage check. | nothing |  |
| `A2MC_PACKED_RESERVE_S` | Packed-node job script: time kept in reserve before the job ends. | nothing |  |
| `A2MC_PACKED_WORKERS` | Packed-node job script: cases run at once per node (default 128). | nothing |  |
| `A2MC_PACKED_WORKLIST` | Packed-node job script: the list of cases to run. | nothing |  |
| `A2MC_PLOT_EXTRA_DIR` | Workflow diagram script (`plot/visualize_a2mc_horizontal.py`): an extra output folder. | nothing |  |
| `A2MC_PLOT_OUTPUT_DIR` | Milestone plot tool: output folder. | script or job file |  |
| `A2MC_PLOT_PREFIX` | Milestone plot tool: file name prefix. | script or job file |  |
| `A2MC_PLOT_SCRIPT_DIR` | Milestone plot tool: folder of the plotting script. | script or job file |  |
| `A2MC_POLL_INTERVAL_SECONDS` | Ensemble monitor: seconds between checks (default 1800). | script or job file |  |
| `A2MC_REGEN_HELPER` | Ensemble monitor: the script that regenerates the milestone plot. | script or job file |  |
| `A2MC_REPLY_NUMBER_CHECK` | The mode of the reply-number check, the Stop hook `.claude/hooks/check-reply-numbers.py`, which runs `tools/reply_number_check.py` at the end of an interactive session's turn to find numbers in the final reply that nothing the turn read holds. `remind` (the default, when unset) shows them to the user as a system message; `block` stops the turn once with them as the reason to continue; `off` does nothing. Read from the coding agent's environment; no config file sets it. | nothing |  |
| `A2MC_TARGET_TOTAL` | Ensemble monitor: how many cases to expect. | script or job file |  |
| `A2MC_TRANS_RESTART_PATH` | Ensemble monitor: the glob of the restart file that shows a FATES case finished. | script or job file |  |
| `A2MC_WATCHER_SNAPSHOT` | Set by the job watcher's run-scoped copy of itself, so the copy does not copy itself again. | script or job file |  |

## 4. Concept variables

| concept | meaning | ats | dvmdostem | ecosim | ecosys | pflotran |
|---|---|---|---|---|---|---|
| `A2MC_MODEL_BINARY` | The model executable a case runs, an archived copy rather than the live build path. Per model because each model builds its own executable, in its own tree. | `A2MC_ATS_BINARY` | `A2MC_DVMDOSTEM_BINARY` | `A2MC_ECOSIM_BINARY` | `A2MC_ECOSYS_BINARY` | `A2MC_PFLOTRAN_BINARY` |
| `A2MC_MODEL_BINARY_SHA256` | The executable's SHA256, checked by a job script when the job starts. Per model because only models whose job scripts verify the binary at run time bind it. | not bound | `A2MC_DVMDOSTEM_BINARY_SHA256` | `A2MC_ECOSIM_BINARY_SHA256` | `A2MC_ECOSYS_BINARY_SHA256` | not bound |
| `A2MC_MODEL_COMMIT` | The model commit a case's runs are built at, recorded in each round's record. Per model because each model has its own repository and history. | `A2MC_ATS_COMMIT` | `A2MC_DVMDOSTEM_COMMIT` | `A2MC_ECOSIM_COMMIT` | `A2MC_ECOSYS_COMMIT` | `A2MC_PFLOTRAN_COMMIT` |
| `A2MC_MODEL_MODULES` | The runtime environment a run script sets up before the model: module loads or a sourced file. Per model because each model was built against its own toolchain. | `A2MC_ATS_MODULES` | `A2MC_DVMDOSTEM_MODULES` | `A2MC_ECOSIM_MODULES` | `A2MC_ECOSYS_MODULES` | `A2MC_PFLOTRAN_MODULES` |
| `A2MC_MODEL_POST_RUN_HOOK` | Shell lines a run script runs after the model. Per model because each model has its own clean-up steps. | `A2MC_ATS_POST_RUN_HOOK` | `A2MC_DVMDOSTEM_POST_RUN_HOOK` | `A2MC_ECOSIM_POST_RUN_HOOK` | `A2MC_ECOSYS_POST_RUN_HOOK` | `A2MC_PFLOTRAN_POST_RUN_HOOK` |
| `A2MC_MODEL_PRE_RUN_HOOK` | Shell lines a run script runs before the model. Per model because each model has its own preparation steps. | `A2MC_ATS_PRE_RUN_HOOK` | `A2MC_DVMDOSTEM_PRE_RUN_HOOK` | `A2MC_ECOSIM_PRE_RUN_HOOK` | `A2MC_ECOSYS_PRE_RUN_HOOK` | `A2MC_PFLOTRAN_PRE_RUN_HOOK` |
| `A2MC_MODEL_RUNTEMPLATE` | The template the backend renders into each case's run script. Per model because each model is launched differently. | `A2MC_ATS_RUNTEMPLATE` | `A2MC_DVMDOSTEM_RUNTEMPLATE` | `A2MC_ECOSIM_RUNTEMPLATE` | `A2MC_ECOSYS_RUNTEMPLATE` | `A2MC_PFLOTRAN_RUNTEMPLATE` |

- **ats** binds no `A2MC_MODEL_BINARY_SHA256`: ATS has no binary hash checked at run time: its runs are bound to the round's recorded binary at submission, by tools/submit_run.py through tools/round_binary.py, and no job script checks a hash when it runs.
- **pflotran** binds no `A2MC_MODEL_BINARY_SHA256`: PFLOTRAN has no binary hash checked at run time: its runs are bound to the round's recorded binary at submission, by tools/submit_run.py through tools/round_binary.py, and no job script checks a hash when it runs.

## 5. Model-only variables

| variable | models | meaning |
|---|---|---|
| `A2MC_AMANZI_PATH` |  | The Amanzi tree, the framework ATS is built in, for resolving `[amanzi: path:N]` citations in `tools/check_ats_seed_citations.py` (added 2026-11-06, 20261106i). Not the ATS checkout, which `A2MC_MODEL_PATH` names three levels below it. Set by nothing: the checker takes `--amanzi`, or derives the tree from the ATS checkout three folders up. Kept as an ATS-only variable (PI, 2026-11-12); if two-level paths turn out to help map the knowledge base, or one host model carries several physics models, it may become one binding of a concept variable `A2MC_<HOSTMODEL>_PATH`, with none for EcoSIM and PFLOTRAN. |
| `A2MC_ATS_DECK` | ats | Site-config helper: the case's ATS input deck, which `A2MC_BASE_PARAM_FILE` defaults to. Only the site configs read it; no tool or backend does. |
| `A2MC_ATS_TPL_DOWNLOADS` | ats | Where the ATS build bootstrap downloads its third-party libraries (build time only). |
| `A2MC_DVMDOSTEM_BASE_DIR` |  | Site-config helper: a DVM-DOS-TEM case's BASE working directory, made once with the model's own tools (`pyddt-swd`, `pyddt-runmask`, `pyddt-outspec`). `A2MC_BASE_PARAM_FILE` defaults to its `parameters/` folder, and the backend copies its `config/` and `run-mask.nc` into every case. Only the site configs read it. |
| `A2MC_DVMDOSTEM_CMT` | dvmdostem | The community type (CMT) a DVM-DOS-TEM case calibrates: the number of the block the model reads in each `parameters/cmt_*.txt` file, passed to the binary as `--force-cmt`. Set in the case's site config; read by `models/dvmdostem/backend.py` and its parameter parser. No default: a case is one community type. |
| `A2MC_DVMDOSTEM_RUN_ARGS` | dvmdostem | The arguments a DVM-DOS-TEM case runs the binary with, apart from the community type: the years of the five run stages and the log level (`-p 100 -e 1000 -s 0 -t 0 -n 0 -l fatal` is pre-run, equilibrium, spin-up, transient, scenario). It is the model's run-length control. Set in the case's site config; read by `models/dvmdostem/backend.py`. |
| `A2MC_DVMDOSTEM_TOOLS_ENV` |  | The environment holding DVM-DOS-TEM's Python tools, the `pyddt-*` commands (`models/dvmdostem/BUILD.md`). Read by `stage_variants_from_base.py` in the model's case template, which takes its default output-selection tool from `$A2MC_DVMDOSTEM_TOOLS_ENV/bin/pyddt-outspec`; its `--outspec-tool` option overrides that. No config file sets it yet, so unset it gives `/bin/pyddt-outspec`, and the script refuses to stage an arm that switches an output on unless `--outspec-tool` names the tool. |
| `A2MC_ECOSIM_BASE_NAMELIST` | ecosim | EcoSIM's base runfile namelist, from which each case's `runfile.nml` is built. EcoSIM's run input, the counterpart of the ATS and PFLOTRAN decks. |
| `A2MC_ECOSYS_BASE_DIR` |  | An ecosys case's BASE deck directory: the runscript and every input file it names (site, topography, soil, one weather file per year, options, soil and plant management, the plant-type files). `A2MC_BASE_PARAM_FILE` defaults to it, and the backend makes each case as a copy of it with perturbed plant-type and soil files. Set in the case's site config. |
| `A2MC_ECOSYS_RUNSCRIPT` | ecosys | The file name, inside an ecosys case's base deck, of the runscript: the master control file `ecosys.x` reads on standard input, giving the grid extent, the site and topography files, and the scenario blocks (weather, options, management and output control per year). It is the model's run-length control. Set in the case's site config; read by `models/ecosys/backend.py`. |
| `A2MC_PFLOTRAN_DATABASE` | pflotran | PFLOTRAN's geochemistry database file. Set, never read. |
| `A2MC_PFLOTRAN_DECK` | pflotran | Site-config helper: the original deck inside PFLOTRAN's base input bundle. The PFLOTRAN template sets `A2MC_BASE_PARAM_FILE` to it; `scripts/build_pflotran_rag.py` reads it as a fallback deck for the knowledge-graph build. |
| `A2MC_PFLOTRAN_REFERENCE_MAS` | pflotran | PFLOTRAN's reference mass-balance output (`pflotran-mas.dat`). |

## 6. Retired names

| retired | successor | how |
|---|---|---|
| `A2MC_ATS_EXE` | `A2MC_ATS_BINARY` | refused when set without its successor (the ATS backend) |
| `A2MC_ATS_VERSION` | `A2MC_ATS_COMMIT` | refused (tools/retired_names.py) |
| `A2MC_BASE_PARAM_FILE_2` | `A2MC_SECONDARY_PARAM_FILE` | read as a fallback, only when the successor is unset |
| `A2MC_ECOSIM_VERSION` | `A2MC_ECOSIM_COMMIT` | refused (tools/retired_names.py) |
| `A2MC_N_SOBOL_SAMPLES` | `A2MC_N_SAMPLES` | refused (tools/retired_names.py) |
| `A2MC_PFLOTRAN_ARCHIVE` | `A2MC_PFLOTRAN_BINARY` | refused (tools/retired_names.py) |
| `A2MC_PFLOTRAN_CASE_DIR` | `A2MC_BASE_INPUT_DIR` | refused (tools/retired_names.py) |
| `A2MC_PFLOTRAN_VERSION` | `A2MC_PFLOTRAN_COMMIT` | refused (tools/retired_names.py) |
| `A2MC_SOBOL_N_SAMPLES` | `A2MC_N_SAMPLES` | refused (tools/retired_names.py) |
| `A2MC_SUBMIT_CMD` | `A2MC_EXEC_MODE` | ignored: nothing reads it (v2.661) |
| `A2MC_USER` | `A2MC_MACH_USER` | renamed on this branch, since it read as the person's name (A2MC_USER_NAME); still set by the ELM line's a2mc_config.sh, which this branch does not maintain, and read by nothing here |

## 7. What this graph cannot see

- Code lines naming a variable no pattern in `tools/config_graph.py` classifies: 13 built at run time and 155 named but not classified (a table, a tuple, a call split across lines). `python tools/config_graph.py --limits` lists them.
- Variables set or read in code and in no data file: none.
