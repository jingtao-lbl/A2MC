# Getting and building EcoSIM

The one place A2MC records how to get EcoSIM's source and build a working binary. `a2mc-init` Step 2
sends a user here when there is no built EcoSIM on the machine; `onboard-case` Step 2 then binds a
case to the archived binary. Update this file in place when the recipe changes, and keep the
**Last verified** line honest.

**Last verified:** Perlmutter, 2026-07-11 (this recipe, GCC 13.2.1, at upstream `2dea74d9`) and
2026-08-22 (the fork's `main` line, archived as `V0change_mergedmain_3ffe0f57`). Not yet verified on
macOS.

## Which source to build

| source | what it is | what `model_preflight` says |
|---|---|---|
| `https://github.com/jingtao-lbl/EcoSIM`, branch `main` | a public fork, the line A2MC's own EcoSIM cases build from | **DRIFT** (exit 3): proceed |
| `https://github.com/jinyun1tang/EcoSIM` at `2dea74d9` | upstream, the commit A2MC's EcoSIM knowledge profile (`ecosim-2dea74d9`) was built from | match (exit 0) |

Drift is expected and is not a reason to stop: the model is onboarded, and A2MC reasons with the
registered profile, which describes `2dea74d9` rather than your commit. Record which commit you
built in the case's research plan.

## What you need

- `git`, `cmake`, and a C, C++ and Fortran compiler from **GCC 13 or older**
- about 30 minutes; the build compiles its own HDF5, netCDF-C, netCDF-Fortran and zlib. **An agent
  runs it in the background** (or hands the user the command for their own terminal): one tool call is
  usually capped well below 30 minutes, and a killed build leaves a half-written `build/`

**GCC 14 does not work.** It fails inside the bundled netCDF-C with
`implicit declaration of function 'strcasecmp'`, because GCC 14 made that warning an error and the
bundled netCDF predates the fix. Nothing in the message points at the compiler. Check
`gcc --version` first.

## Build

```bash
git clone --recursive https://github.com/jingtao-lbl/EcoSIM.git
cd EcoSIM
git submodule update --init --recursive

# Pass all three compilers explicitly. On Perlmutter the default gcc-native/14 is on PATH, and
# the system GCC 13 lives in /usr/bin:
PATH=/usr/bin:$PATH bash build_EcoSIM.sh CC=/usr/bin/gcc CXX=/usr/bin/g++ FC=/usr/bin/gfortran
# On macOS, Homebrew's gcc@13 instead (not yet verified):
#   bash build_EcoSIM.sh CC=$(brew --prefix gcc@13)/bin/gcc-13 CXX=.../g++-13 FC=.../gfortran-13
```

**`build_EcoSIM.sh` exits 0 even when the build fails.** The only reliable test is the binary:

```bash
ls -la build/*/bin/ecosim.f90.x        # about 25 MB; on Perlmutter build/Linux-x86_64-double-Release/
```

If you switch compilers after a failed attempt, delete `build/` first: its CMake cache remembers
the compiler that failed. In an agent harness, load modules in the **same** command as the build,
because each shell call starts fresh.

The binary is serial (built with `mpi=0`), so an EcoSIM ensemble runs one process per case, on a
scheduler (`A2MC_EXEC_MODE=hpc`) or on a workstation with no scheduler, such as a Mac (`A2MC_EXEC_MODE=local`). The machine config holds the value, from the user's answer at setup. Local mode is refused on a machine that has a scheduler, where it would run on a login node.

## Archive it, then bind to the archive

EcoSIM builds into one shared tree, so the next build overwrites this binary in place, and a queued
job resolves its executable when it starts. Archive right after the build, while the tree still
matches it:

```bash
tools/model_archive_build.sh --tree /path/to/EcoSIM \
    --binary build/Linux-x86_64-double-Release/bin/ecosim.f90.x --archive "$A2MC_BINARY_ARCHIVE_ROOT/EcoSIM/build_archive"
```

With a case's site config sourced, `--archive` can be left out: it defaults to that folder, `$A2MC_BINARY_ARCHIVE_ROOT/EcoSIM/build_archive`.

Then point the case's `A2MC_ECOSIM_BINARY` at the archived copy, never at `build/`, and set the shared `A2MC_MODEL_BINARY` from it on the next line (`export A2MC_MODEL_BINARY="${A2MC_ECOSIM_BINARY}"`), which is the name A2MC reads; the same for `A2MC_ECOSIM_BINARY_SHA256` and `A2MC_MODEL_BINARY_SHA256`.

## Verify

```bash
python tools/model_preflight.py --model ecosim --checkout /path/to/EcoSIM
```

Exit 0 (match) or 3 (drift) means the checkout is usable; the verdict says which.

## After the build: running EcoSIM

**Proven by a test run:** 2026-09, the V0 gate of `EcoSIM_TeRaCON`'s first round, recorded `completed` (the model's own verdict) in that case's run ledger; model commit `0366560a` (the fork's `main`), archived binary SHA256 `c9a0b3a0d6a5ffb30f62416be658563be5044284b23922f7d21ac50fffe13b2c`.

This guide ends at a built, archived and verified binary. Running it inside a calibration case is documented in these places:

| what | where |
|---|---|
| how to run and test EcoSIM: designing a probe or ensemble, staging cases across the parameter surfaces, the namelist's 4096-byte limit, the real calendar, submitting, monitoring and scoring | the **`ecosim-run-workflow`** skill (`.claude/skills/ecosim-run-workflow/SKILL.md`). It is the authority on everything else in this table |
| the template case a new EcoSIM case starts from | **`use_cases/EcoSIM_template/`**: the site config (`config/`), the parameter list (`parameters/`), the scored targets (`validation/targets.yaml`), the run files (`case_template/`) and the canonical script templates (`scripts/`). Create a case from it with `python tools/create_use_case.py --model ecosim --case <Case>`, never by copying the folder, which keeps the template's config name. Its `README.md` maps each folder to the skill that governs it |
| the files staged into every run | `case_template/` in that template case: `run.nml` (the base namelist), `OPTIONS.md` (its options), and two ensemble submitters, `submit_ensemble_array.sh` (a SLURM job array) and `submit_ensemble_packed.sh` (many cases per allocation). Its `README.md` carries a generated index of them |
| the per-case run script | `models/ecosim/runtemplates/`: the backend renders `hpc_standalone.sh.tmpl` into each case's `submit.sh`, or `local_serial.sh.tmpl` when `A2MC_EXEC_MODE=local`; `A2MC_ECOSIM_RUNTEMPLATE` overrides the choice |
| submitting a run | on a scheduler, `python tools/submit_run.py`, which submits with `sbatch` and records the run in the case's run ledger in one step. On a workstation (`A2MC_EXEC_MODE=local`) there is no `sbatch`: the cases run as local processes, watched with the `arm-local-monitoring` skill |

Under Claude Code, the agent's hooks refuse a bare `sbatch`, and refuse a submission unless three things are true in the session: the run skill was invoked, the case's `case_template/README.md` index was read, and the submitted script and its run files are archived first, in `memory/phase_results/<stem>/submit_scripts/` (Phase 0: the Phase-0 stem's `run_tracking/submit_scripts/`).
