# Base case manifest — the files a PFLOTRAN base case directory must hold

**Fill this in for your case,** the way the worked example below is filled in. `models/pflotran/backend.py::create_case` copies every file in **`dirname($A2MC_BASE_PARAM_FILE)`** (the base case directory, which the site config names) into each case directory, beside that case's own perturbed deck. That directory holds large binaries and lives on scratch or project storage, not in this repository, so what is committed here is the LIST: a missing file is then detectable without the directory in hand.

## Start from the example deck

`pflotran.in` beside this file is the example input deck of the miniLEO case, contributed by Jianwen Du (janewendu@arizona.edu): a 2 m bench lysimeter of basaltic soil under rainfall, with mineral weathering. It is the same file as the knowledge base's `docs/pflotran-knowledge-base/example_deck_157a26f7/pflotran.in` (its `README.md` gives the source and checksum). Copy it into your base case directory as a starting point and change it for your system; a new case's deck is its own.

**The deck names the files it needs.** List them from your own deck rather than from this table:

```bash
grep -noE "[A-Za-z0-9_./-]+\.(h5|txt|ss|dat|ugi)\b" <your base case directory>/pflotran.in
```

## Worked example: the six files the example deck names

| file | named at | role |
|---|---|---|
| `pflotran-presteadystate_restart_1-11.h5` | `pflotran.in:29` (`RESTART ... FILENAME`) | the restart checkpoint. **See the caveat below** |
| `mesh_rotated10_0.025_ugi.h5` | `pflotran.in:65` (`GRID ... TYPE UNSTRUCTURED`) | the HDF5 mesh |
| `savannah_river.dat` | `pflotran.in:313` (`DATABASE`) | the thermodynamic database: **fixed input, not calibrated** (`write_parameter_file(surface="database")` raises `NotImplementedError`) |
| `mesh_ugi_top.ss` | `pflotran.in:460` (`REGION surface ... FILE`) | the top sideset: region `surface`, where the rainfall (`BOUNDARY_CONDITION top_recharge`) is applied |
| `mesh_ugi_east.ss` | `pflotran.in:464` (`REGION seepage ... FILE`) | the east sideset: region `seepage`, the outflow face. `BOUNDARY_CONDITION east` on it writes the `east ...` mass-balance columns the example's targets score |
| `rainfall_PERTH_spinup3224h.txt` | `pflotran.in:486` (`LIQUID_FLUX FILE`) | the rainfall forcing, spin-up plus experiment |

The miniLEO base case directory also carried six files this deck never opens (`mesh.ugi`, `mesh_ref_ugi.h5` and the bottom, north, south and west sidesets). `create_case` copies them anyway, since it copies the whole directory; they are harmless, but they are not inputs.

**Check every named file before a round.** `scripts/validate_pflotran_ensemble.py` does it for a materialized ensemble: it reads the file names from the base deck, prints them, and fails a case that lacks one. A run script that checks only some inputs passes a missing sideset, and the run then fails inside PFLOTRAN, which the scheduler may still report as COMPLETED; only the `*-mas.dat` census after the run catches it (`pflotran-run-workflow` Step 5).

## The restart caveat, which is the largest correctness risk

If the deck restarts from a checkpoint, every case stages the **same** checkpoint, produced under the **base** parameter set. A member perturbing porosity, permeability, the retention curve or the mineral assemblage then restarts from a state that is not consistent with its own parameters, and PFLOTRAN does not complain. Whether that is acceptable for a sensitivity screen is a design decision for each new case, answered by a restart-consistency probe before the first round, not assumed. (In the miniLEO case such a probe showed the initial liquid saturation card has no effect at all, because the restart overwrites it; that is why the example parameter list excludes it.)

## Verify the base case

```bash
source use_cases/<Model>_<Case>/config/<case>_config.sh && ls -la "$(dirname "$A2MC_BASE_PARAM_FILE")"
```

Expect the deck and every file it names. A staged case directory then holds the same files, with its own perturbed `pflotran.in` in place of the base one, plus the `submit.sh` that `create_case` renders from `models/pflotran/runtemplates/hpc_standalone.sh.tmpl`.
