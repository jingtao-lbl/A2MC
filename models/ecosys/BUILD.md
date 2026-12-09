# Building ecosys for A2MC

The one place A2MC records how to get ecosys's source and build a working binary. `a2mc-init` Step 2 sends a user here when there is no built ecosys on the machine; `onboard-case` Step 2 then binds a case to the archived binary. Update this file in place when the recipe changes, and keep the **Last verified** line honest.

ecosys is an ecosystem model developed by Robert Grant (University of Alberta) and maintained on GitHub by Jinyun Tang: Fortran 77 with two small C helpers, built with CMake through a top-level `Makefile`. EcoSIM is its Fortran 90 descendant and a different model in A2MC (`models/ecosim/`); nothing in this guide applies to EcoSIM.

**Last verified:** Perlmutter login node, 2026-11-27, commit `8e15619`, the system GNU compilers.

## Source

| | |
|---|---|
| upstream | `https://github.com/jinyun1tang/ECOSYS`, branch `master` |
| the commit A2MC's knowledge profile describes | `8e15619314a09668ccac0b515783b023cdb6dab6`, profile `ecosys-8e15619`; `model_preflight` reports another commit as drift |
| language, build | Fortran 77 fixed form under `f77src/ecosys_core/` and the driver `f77src/ecosys_driver/`; CMake, driven by `make config` and `make install` |
| libraries | none beyond the Fortran and C runtimes |
| MPI | none: one run is one serial process, whatever the number of grid cells |

Push model source only to your own fork. Disable pushes to upstream in the checkout, then check both directions:

```bash
git -C "$CHECKOUT" remote add fork <your fork URL>
git -C "$CHECKOUT" remote set-url --push origin DISABLED_push_to_fork_not_upstream
git -C "$CHECKOUT" push origin HEAD --dry-run                # must fail
git -C "$CHECKOUT" push fork   HEAD --dry-run                # must succeed
```

Upstream is on GitHub, so a fork made with GitHub's fork button can open pull requests upstream.

## What you need

`git`, `cmake`, and a C and Fortran compiler. GNU gfortran 14 and CMake 3.28 are what the verified build used; on Perlmutter both are on the default path (`gcc-native`, `/usr/bin/cmake`) and no module needs loading.

## Build

```bash
cd "$CHECKOUT"
make config  CC=gcc CXX=g++ FC=gfortran
make install CC=gcc CXX=g++ FC=gfortran      # -> local/bin/ecosys.x
```

- The build writes `build/` and `local/` inside the checkout; both are untracked.
- The compiler prints warnings and no errors.
- **The test that a build worked is the binary, `local/bin/ecosys.x`**, never the exit status of `make` alone.

## Archive it, then bind to the archive

`make install` overwrites the binary in place, and a queued job resolves its executable when it starts. Archive right after the build, while the tree still matches it:

```bash
tools/model_archive_build.sh --tree "$CHECKOUT" --binary local/bin/ecosys.x --archive "$A2MC_BINARY_ARCHIVE_ROOT/Ecosys/build_archive"
```

Then point the case's `A2MC_ECOSYS_BINARY` at the archived copy, never at `local/bin/`, and set the shared `A2MC_MODEL_BINARY` from it on the next line (`export A2MC_MODEL_BINARY="${A2MC_ECOSYS_BINARY}"`), which is the name A2MC reads; the same for `A2MC_ECOSYS_BINARY_SHA256` and `A2MC_MODEL_BINARY_SHA256`. The verified build is archived as `master_8e15619`, SHA256 `eac8c4f58df89062abe8ca14b706b442f36c9d3c4b5bcf6ee536681fd84c2c13`, with its `PROVENANCE.txt`.

## Verify

```bash
python tools/model_preflight.py --model ecosys --checkout "$CHECKOUT"
```

Exit 0 (match) at the profile's commit, or 3 (drift) at another, means the checkout is usable; the verdict says which, and also reports the checkout's push guard.

## The model's own sample run (orientation)

The checkout ships one complete case, `examples/sample_run/`: one grid cell, three plant types, 3-hourly weather, and a runscript, `runscript_test`, covering 211 years. Run it in a copy, never inside the source tree, because the model writes its output beside its inputs:

```bash
RUN=<a new run directory>; BIN=<the archived ecosys.x>
mkdir -p "$RUN" && cd "$RUN"
git -C "$CHECKOUT" archive HEAD examples/sample_run | tar -x --strip-components=2
cp -p "$BIN" .
ulimit -s unlimited          # REQUIRED
mkdir -p outputs
./ecosys.x < runscript_test > run.stdout 2> run.stderr
```

What a run does, and what to check:

- **Without `ulimit -s unlimited` the binary dies at once with exit 139 and an empty log.** The default stack cannot hold its static arrays, and nothing is printed to search for.
- **The runscript is read on standard input.** Its grammar (the grid extent, the site and topography files, then scene blocks closing with `0 0`) is in the codebase wiki's `02_inputs_and_initialization/runscript_and_file_roles.md`. A short check run is the first scene blocks, with the block count changed and a closing `0 0`.
- **Progress is one line a day**, `NOW EXECUTING DAY <d> OF YEAR <y>`; the last line names the last day reached.
- **Exit 0 is not the verdict.** A run whose state went NaN runs to its end and exits normally; check the output files.
- **Output is whitespace-delimited text in `outputs/`**, one header row and one row per day: one file per grid cell, plant slot (0 for the soil), tape and year, named `0<column>0<row><slot><year><tape>.txt` (`models/ecosys/output_parser.py`), plus, per scene and tape, one whole-grid file without the `.txt` suffix (`11_outputs_and_checkpoints/file_naming_and_layout.md`).
- **A year divisible by 4 has 366 daily rows**, with no century rule (`f77src/ecosys_core/reads.f:179-184`), so the sample's scene labelled 1800 has 366.

## After the build: running ecosys

**Proven by a test run:** 2026-11-28, the first full run of `Ecosys_Kougarok` (job 62124332, a five-cell coupled transect deck, 1950 to 2016), recorded `completed` (the model's own verdict) in that case's run ledger; model commit `8e15619`, archived binary SHA256 `eac8c4f58df89062abe8ca14b706b442f36c9d3c4b5bcf6ee536681fd84c2c13`.

This guide ends at a built, archived and verified binary. Running it inside a calibration case is documented in these places:

| what | where |
|---|---|
| how to run and test ecosys: the deck as the case, deck building and probing, ensembles, submission, the verdict and per-cell scoring | the **`ecosys-run-workflow`** skill (`.claude/skills/ecosys-run-workflow/SKILL.md`). It is the authority on everything else in this table |
| the template case a new ecosys case starts from, with the model notes every case needs | **`use_cases/Ecosys_template/`**: the site config (`config/`), the parameter list (`parameters/`), the scored targets (`validation/targets.yaml`), the run files (`case_template/`) and the script templates (`scripts/`). Create a case from it with `python tools/create_use_case.py --model ecosys --case <Case>`, never by copying the folder, which keeps the template's config name. Its `README.md` maps each folder to the skill that governs it |
| the files staged into every run | the case's BASE deck (`A2MC_ECOSYS_BASE_DIR`), which the backend copies into each case. `case_template/` in the template holds the output-control files a base deck starts from |
| the per-case run script | `models/ecosys/runtemplates/`: the backend renders the one the site config names in `A2MC_ECOSYS_RUNTEMPLATE` into each case's `submit.sh`, `hpc_standalone.sh.tmpl` for a Slurm job or `local_standalone.sh.tmpl` |
| submitting a run | `python tools/submit_run.py`, which submits with `sbatch` and records the run in the case's run ledger in one step; the watcher (`tools/watch_slurm_array.sh -X`) settles it when the job ends |

Under Claude Code, the agent's hooks refuse a bare `sbatch`, and refuse a submission unless three things are true in the session: the run skill was invoked, the case's `case_template/README.md` index was read, and the submitted script and its run files are archived first, in `memory/phase_results/<stem>/submit_scripts/` (Phase 0: the Phase-0 stem's `run_tracking/submit_scripts/`).
