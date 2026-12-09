# Building DVM-DOS-TEM for A2MC

DVM-DOS-TEM (the Dynamic Vegetation, Dynamic Organic Soil Terrestrial Ecosystem Model, written `dvmdostem` in code) is a C++11 program built with `make`. Its developers build and run it in a Docker container. This guide records a **native** build that works without a container, which is what an ensemble on a cluster needs: one binary, archived, with a checksum.

## Source and build

| | |
|---|---|
| upstream | `https://github.com/uaf-arctic-eco-modeling/dvm-dos-tem`, branch `develop` (the developers' request, 2026-11) |
| commit this guide was tested at | `a0d37bcb002c0ab74eecf46f1124a26d446bea27` (2026-11-16), `git describe`: `v0.8.4-76-ga0d37b` |
| language, build | C++11, `make` (the top-level `Makefile`; `SConstruct` is an older alternative) |
| libraries | NetCDF (C), Boost (`system`, `filesystem`, `program_options`, `thread`, `log`), jsoncpp, LAPACKE, readline, pthread |
| Python tools | the package `pyddt` in the source tree (`pyddt-swd`, `pyddt-runmask`, `pyddt-outspec`, `pyddt-config`, `pyddt-param`, `pyddt-input`, `pyddt-qcal`) |
| MPI | off by default (`USEMPI = false`); a calibration case is one pixel and runs serially |

Push model source only to your own fork. Disable pushes to upstream in the checkout:

```bash
git -C "$CHECKOUT" remote add fork <your fork URL>
git -C "$CHECKOUT" remote set-url --push origin DISABLED_push_to_fork_not_upstream
```

## A tested build on Perlmutter

Tested 2026-11-18 on a Perlmutter login node. Perlmutter has no Boost or jsoncpp module, so the compiler and every library come from one conda environment on project space. Keep the conda package cache and the pip cache off a home directory that is near its quota.

```bash
ROOT=<a project-space folder for this model>       # holds env/, conda_pkgs/, pip_cache/, build_archive/
CHECKOUT=<the dvm-dos-tem checkout>
module load conda
export CONDA_PKGS_DIRS=$ROOT/conda_pkgs
conda create -y -p $ROOT/env -c conda-forge --override-channels \
    python=3.11 gxx_linux-64 make boost-cpp jsoncpp liblapacke openblas libnetcdf netcdf4 readline pkg-config

E=$ROOT/env; CXX=$E/bin/x86_64-conda-linux-gnu-g++
cd $CHECKOUT && PATH=$E/bin:$PATH make -j8 \
    CC="$CXX -Wno-error=unused-result" \
    SITE_SPECIFIC_INCLUDES="-I$E/include" SITE_SPECIFIC_LIBS="-L$E/lib" \
    SITE_SPECIFIC_LINK_FLAGS="-Wl,-rpath,$E/lib"

$E/bin/python -m pip install --cache-dir $ROOT/pip_cache -e $CHECKOUT/pyddt/
```

Versions that built: gcc 16.2.0, Boost 1.85.0, jsoncpp 1.9.8, LAPACKE 3.11.0 with OpenBLAS 0.3.34, NetCDF-C 4.10.1, HDF5 2.2.0, Python 3.11.

Three things failed before this worked, and each is in the command above:

1. **`lapacke.h: No such file or directory`.** conda-forge's `liblapacke` ships the library without the header. The `openblas` package carries `lapacke.h`.
2. **`error: ignoring return value of ... list::front()` in `src/Vegetation.cpp:73`.** The Makefile compiles with `-Werror`, and gcc 16 warns here where the compiler the developers use does not. `-Wno-error=unused-result` demotes that one warning. A blanket `-Wno-error` placed in `CC` does not work, because the Makefile's own `-Werror` comes later on the line and wins; the specific form wins wherever it is.
3. **`'GIT_SHA' was not declared`.** Passing `CFLAGS=...` on the `make` command line replaces the Makefile's `CFLAGS += -DGIT_SHA=...`. Do not override `CFLAGS`; pass extra switches through `CC`.

The `-Wl,-rpath` flag makes the binary look up the environment's libraries by itself, so a run needs no `LD_LIBRARY_PATH` and no activated environment.

**The test that the build worked is the binary, not the exit code of `make`:** `$CHECKOUT/dvmdostem --sha` prints the git description it was built from, and `ldd` on the binary lists no library as not found.

## When a build succeeds

Archive the binary at once, before building anything else; `make` overwrites it in place.

```bash
tools/model_archive_build.sh --tree $CHECKOUT --binary dvmdostem --archive $ROOT/build_archive
```

The tested build is archived as `develop_a0d37bcb`, SHA256 `cb02a6603020bf66b6ffe8310b00709051c6b6114a86857a07e64fc52a71592f`. Runs are bound to the archived copy, never to the one in the checkout.

## The model's own sample run (orientation)

Run in a workspace outside the source tree. This is the developers' calibration-style recipe (Tobey Carman, 2026-11), on the demo dataset `demo-data/crujra-v2.5_cmip6_EML_4x3`, one pixel, community type 20 (EML shrub tundra):

```bash
export PATH=$E/bin:$PATH; RUN=<a new run directory>; BIN=<the archived dvmdostem>
cd $CHECKOUT && pyddt-swd --input-data-path $CHECKOUT/demo-data/crujra-v2.5_cmip6_EML_4x3 $RUN
cd $RUN
pyddt-config --set IO.output_nc_eq 1 config/config.js             # write equilibrium-stage output
pyddt-runmask --reset --yx 0 0 run-mask.nc                        # one pixel
pyddt-outspec --enable-cal-vars config/output_spec.csv            # the calibration variables
$BIN -p 100 -e 1000 -s 0 -t 0 -n 0 -l monitor --force-cmt 20
```

What it does and what was seen (2026-11-18, login node, serial):

- `pyddt-swd` copies `parameters/` and `config/` into the run directory and writes absolute input paths into `config/config.js`. It warns that the dataset holds several CO2 and fire files and picks one of each; read `config/config.js` to see which (here `historic-co2.nc`, `projected-ssp2_4_5-co2.nc` and the three `*-synthetic.nc` fire files).
- `calibration-IO.caldata_tree_loc` in `config/config.js` needs no setting. Only the model's calibration mode (`--cal-mode`) uses it, a deprecated mode that also writes the output as JSON files for an old plotting utility; without the flag the key has no effect (`src/Runner.cpp:34-35` creates the controller that reads it only in that mode).
- The options `-p -e -s -t -n` are the years of the five run stages in order: pre-run, equilibrium, spin-up, transient, scenario. `--force-cmt 20` runs the pixel as community type 20 whatever its vegetation map says.
- The run took 188 seconds for 1100 model years (100 pre-run, 1000 equilibrium) and exited 0; a 30-year check took 6 seconds.
- Output is **one NetCDF file per variable**, named `<VARIABLE>_<yearly|monthly>_<stage>.nc` under `output/`, plus `restart-<stage>.nc`, `run_status.nc` and `config_record.js`. With the calibration variables enabled: `GPP`, `INGPP`, `NPP`, `INNPP` (by plant type), `VEGC`, `VEGNSTR` (by compartment and plant type), `AVLN`, `ORGN`, `SHLWC`, `DEEPC`, `MINEC`, `LFNVC`, `CMTNUM`.
- The model deletes and rewrites `output/` at the start of each run.

## After the build: running DVM-DOS-TEM

**Proven by a test run:** 2026-11-19, the baseline of the first case `DVM-DOS-TEM_EML` (job 61583053, community type 21 with the shipped parameter values, 100 pre-run and 1000 equilibrium years on one pixel), recorded `completed` (the model's own verdict, `run_status.nc`) in that case's run ledger, with its two corner cases (jobs 61583057 and 61583058); model commit `a0d37bcb` (`v0.8.4-76-ga0d37bcb`), archived binary SHA256 `cb02a6603020bf66b6ffe8310b00709051c6b6114a86857a07e64fc52a71592f`.

This guide ends at a built, archived and verified binary. Running it inside a calibration case is documented in these places:

| what | where |
|---|---|
| how to run and test DVM-DOS-TEM: the base workspace, parameter files read by position, targets that name their output file, the smoke run, scoring, and what the first case learned | the **`dvmdostem-run-workflow`** skill (`.claude/skills/dvmdostem-run-workflow/SKILL.md`). It is the authority on everything else in this table |
| the template case a new DVM-DOS-TEM case starts from | **`use_cases/DVM-DOS-TEM_template/`**: the site config (`config/`), the scored targets (`validation/targets.yaml`), the run files (`case_template/`) and the script templates (`scripts/`). Create a case from it with `python tools/create_use_case.py --model dvmdostem --case <Case>`, never by copying the folder |
| the files a run needs | a BASE workspace per case, made once by `case_template/make_base_dir.sh` in that template with the model's own tools (the recipe of the sample run above). The backend copies its `config/` and `run-mask.nc` into every case and perturbs a copy of its `parameters/` |
| the per-case run script | `models/dvmdostem/runtemplates/hpc_standalone.sh.tmpl`: the backend renders it into each case's `submit.sh` (one serial process, the archived binary, the stage years and community type from the site config) |
| submitting a run | `python tools/submit_run.py`, which submits with `sbatch`, records the run in the case's run ledger in one step and prints the command that settles it; `tools/model_ensemble_status.py --watch ... --on-end` runs that command when the jobs end |

On a compute node the same 1100 model years took 9 to 26 minutes, against 3 minutes on a login node, so set a case's wall-clock limit from a run on the queue it will use.

Under Claude Code, the agent's hooks refuse a bare `sbatch`, and refuse a submission unless three things are true in the session: the run skill was invoked, the case's `case_template/README.md` index was read, and the submitted script is archived first, in `memory/phase_results/<stem>/submit_scripts/`.
