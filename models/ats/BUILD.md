# Getting and building ATS

The one place A2MC records how to get ATS's source and build a working binary. `a2mc-init` Step 2
sends a user here when there is no built ATS on the machine.

> **Status, 2026-11-10: built, archived and proven by a test run on Perlmutter.** The adapter has its knowledge-profile milestone, `ats-88356cde`, its model memory store and its run template. A binary of ATS `88356cde` in Amanzi `0fabde95e` is built and archived (below), and the first case's test run on it completed (the section on running ATS, at the end). `python3 tools/check_stage_ready.py --model ats` is the live answer.

## Source and build

ATS is not built on its own: it is built as part of **Amanzi**, and ATS's own `INSTALL.md`
redirects to Amanzi's instructions, `https://github.com/amanzi/amanzi/blob/master/INSTALL_ATS.md`.
Do not run `cmake` inside the ATS tree; it needs Amanzi's build system and third-party libraries.

- ATS commit the adapter's knowledge base describes: `88356cde` (ATS 1.6.0, the version of the Hubbard Brook study the first case reproduces), profile `ats-88356cde`, inside Amanzi `0fabde95e`.
- The binary a case runs is set in its site config as `A2MC_ATS_BINARY`, with the shared `A2MC_MODEL_BINARY` set from it on the next line (`export A2MC_MODEL_BINARY="${A2MC_ATS_BINARY}"`): A2MC reads the shared name.

## A tested build on Perlmutter

| | |
|---|---|
| source | Amanzi `https://github.com/amanzi/amanzi` at `0fabde95e`, with its `src/physics/ats` submodule at ATS `88356cde`, checked out by `git submodule update --init` (never `--remote`) |
| toolchain | `models/ats/build_scripts/perlmutter_env.sh`: `module load cpu`, `cpe/25.09`, `gcc-native/13.2`, `cmake/3.30.2` |
| build wrapper | `models/ats/build_scripts/bootstrap_perlmutter.sh <amanzi tree> <build root> <expected ATS commit> [jobs]`, which runs Amanzi's own `bootstrap.sh` with `--ats_dev`, geochemistry off, AMReX off and shared libraries, refuses a submodule at the wrong commit, and links `tpl-install/lib64` to `lib` |
| launcher | a Slurm job on a CPU node that sets the download cache and calls the wrapper with the two paths, the full ATS commit and 64 parallel jobs; the four launchers that ran are archived in `use_cases/ATS_HBEF/memory/phase_results/20261105b_First_Test_Run_Against_The_Papers_Discharge_Scores/run_tracking/submit_scripts/` |
| machine | NERSC Perlmutter CPU nodes, account `m5199`; the build root was `/global/cfs/cdirs/m5199/jingtao/ats_build_88356cde_shared` |
| the test that the binary exists | `amanzi-install/bin/ats --version` prints `ATS version 1.6.0_88356cde`. On a login node it aborts unless MPI's GPU support is off: run it with `MPICH_GPU_SUPPORT_ENABLED=0`, or after sourcing `perlmutter_env.sh`, whose `module load cpu` sets that |
| archive | `tools/model_archive_build.sh --tree <amanzi tree>/src/physics/ats --binary <build root>/amanzi-install/bin/ats --archive /global/cfs/cdirs/m5199/jingtao/ATS/build_archive --label ats-1.6.0-amanzi-0fabde95e --commit 88356cde`, giving `ats-1.6.0-amanzi-0fabde95e_88356cde/ats` with its `PROVENANCE.txt` (the label and commit are given together because the submodule is a detached checkout) |

**A shared-library build: the archived executable still loads its libraries from the build root.** `ldd` lists them under `amanzi-install/lib` and `tpl-install/lib`, the executable's own `libats_executable.so` among them, so the archive copy alone does not protect a run from a rebuild. After the build the two install trees were made read-only (`chmod -R a-w`), so a rebuild into the same root fails at once instead of changing what a queued run loads; `chmod -R u+w` reverses it. A second build belongs in a new build root.

**What the first builds met, in order** (each recorded with its fix in the first case's run-tracking table, `run_tracking/SUBMISSIONS.md` in the folder above): a static link of the executables cannot configure HDF5 against Cray MPICH, hence shared libraries; and netcdf installs into `tpl-install/lib64` on SUSE while the superbuild hands SEACAS `tpl-install/lib`, hence the link. With the third-party libraries already downloaded and partly built, the resumed build took 1 h 12 min.

**Not yet done here:** the orientation run of ATS's own hydrology regression tests with a person new to the model (`onboard-model` Step 0d, items 2 and 3).

## When a build succeeds

Record the Amanzi and ATS commits, the toolchain and the machine here, archive the binary with
`tools/model_archive_build.sh` (ATS builds into a shared tree like EcoSIM and PFLOTRAN), and bind
`A2MC_ATS_BINARY` to the archived copy, with `A2MC_MODEL_BINARY` set from it on the next line.

## After the build: running ATS

**Proven by a test run:** 2026-11-06, the first test run of `ATS_HBEF` (job 60946905, the hydrology-only Hubbard Brook Watershed 1 deck with its paper's parameters), recorded `completed` (the model's own verdict) in that case's run ledger; model commit `88356cde` (ATS 1.6.0, inside Amanzi `0fabde95e`), archived binary SHA256 `8aca87eb12703ab900a85c5ea920da0e04a92d12df780c8b1244a3bda2d50702`.

This guide ends at a built, archived and verified binary. Running it inside a calibration case is documented in these places:

| what | where |
|---|---|
| how to run and test ATS: the XML ParameterList deck addressed by path, targets in the deck's `observations` block, and how far the run wiring is proven | the **`ats-run-workflow`** skill (`.claude/skills/ats-run-workflow/SKILL.md`). It is the authority on everything else in this table |
| the template case a new ATS case starts from | **`use_cases/ATS_template/`**: the site config (`config/`), the parameter list (`parameters/`), the scored targets (`validation/targets.yaml`), the run files (`case_template/`) and the canonical script templates (`scripts/`). Create a case from it with `python tools/create_use_case.py --model ats --case <Case>`, never by copying the folder, which keeps the template's config name. Its `README.md` maps each folder to the skill that governs it |
| the files staged into every run | `case_template/` in that template case. It ships no run files: for ATS the deck is the case study, so a case brings its own, placed there or named in `A2MC_ATS_DECK`, with absolute input paths (`scripts/derive_ats_deck.py`) |
| the per-case run script | `models/ats/runtemplates/hpc_standalone.sh.tmpl`: the backend renders it into each case's `submit.sh` when the site config names it in `A2MC_ATS_RUNTEMPLATE` (the Slurm header, the build's environment, `srun ats`, and a check that every observation file the deck names was written); without one it writes a plain local script |
| submitting a run | `python tools/submit_run.py`, which submits with `sbatch`, records the run in the case's run ledger in one step and prints the command that settles it; the watcher (`tools/watch_slurm_array.sh -X`) runs that command when the job ends |

Under Claude Code, the agent's hooks refuse a bare `sbatch`, and refuse a submission unless three things are true in the session: the run skill was invoked, the case's `case_template/README.md` index was read, and the submitted script and its run files are archived first, in `memory/phase_results/<stem>/submit_scripts/` (Phase 0: the Phase-0 stem's `run_tracking/submit_scripts/`).
