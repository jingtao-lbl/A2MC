# The DVM-DOS-TEM adapter

A2MC's adapter for DVM-DOS-TEM, the Dynamic Vegetation, Dynamic Organic Soil Terrestrial Ecosystem Model (`dvmdostem` in code; upstream `uaf-arctic-eco-modeling/dvm-dos-tem`). Adapter key `dvmdostem`; a case folder is `use_cases/DVM-DOS-TEM_<Case>/`. How to build and run the model is `BUILD.md` beside this file.

**Status (2026-11-18): onboarding in progress.** The package was scaffolded by `scripts/init_adapter.py`; the parsers, backend, seed and run templates are still the scaffold's and are being written. `python3 tools/check_stage_ready.py --model dvmdostem` is the live answer.

## What kind of model this is: the seven questions

Answered from the source at commit `a0d37bcb` and from a real run of the model's own sample case (`BUILD.md`), not from names.

| # | Question | DVM-DOS-TEM |
|---|---|---|
| 1 | Language and build | C++11, `make`. Sources `src/*.cpp`, headers `include/*.h`. Links NetCDF, Boost, jsoncpp, LAPACKE. |
| 2 | How a parameter is addressed | By **file, community type, name and plant-type column**. Each of eight text files holds one block per community type (CMT), 37 blocks in this commit. In a block, a line is either ten values, one per plant type (PFT0 to PFT9), or a single value for the whole community. The name is the comment at the end of the line (`// cmax:`), and some names carry a compartment index (`cfall(0)`, `krb(2)`: 0 leaf, 1 stem, 2 root). **The model reads a block by POSITION**, a fixed number of lines in a fixed order (`src/CohortLookup.cpp`, `assignBgcCalpar` reads 18 lines of `cmt_calparbgc.txt`), so the comment is a label for people and tools, and a writer must keep every line in place. |
| 3 | Parameter file format | Fixed-order text, `parameters/cmt_*.txt`: `cmt_calparbgc.txt` (the calibration parameters), `cmt_bgcvegetation.txt`, `cmt_bgcsoil.txt`, `cmt_dimvegetation.txt`, `cmt_dimground.txt`, `cmt_envcanopy.txt`, `cmt_envground.txt`, `cmt_firepar.txt`. A run reads the copy in its own workspace (`IO.parameter_dir` in `config/config.js`). |
| 4 | Is there a history tape | No single tape. Output is **one NetCDF file per variable**, `<VARIABLE>_<yearly\|monthly>_<stage>.nc` under the run's `output/`, where the stage is `pr`, `eq`, `sp`, `tr` or `sc`. Which variables are written, at which time step and resolution (by plant type, by compartment, by soil layer), is set in `config/output_spec.csv` (131 variables); which stages write at all is `IO.output_nc_<stage>` in `config/config.js`. A variable not switched on is absent. |
| 5 | Grouping axes | The **community type** selects the block (one per run pixel; `--force-cmt N` overrides the vegetation map). Within it, the **plant type** (ten slots, named per community: for CMT 20, EML shrub tundra, `Betnan`, `Carex`, `Ericoid`, `Feather`, `Lichen`, `OthMoss`, `Rubcha` and three unused) and the **compartment** (leaf, stem, root). Soil outputs can also be by layer. |
| 6 | Run invocation | A standalone binary in a prepared workspace: `dvmdostem -p <pre-run years> -e <equilibrium> -s <spin-up> -t <transient> -n <scenario> -l <log level> --force-cmt <N>`, reading `config/config.js` there. The workspace is made by `pyddt-swd`; the run mask (`run-mask.nc`) chooses the pixels. Non-CIME: the machine config is `a2mc_noncime_config.sh`. |
| 7 | Bounds the source enforces | `src/CohortLookup.cpp` stops the run when, for a plant type, the three `cpart` values do not sum to 1 (or 0), or when `initvegc` is not `cpart` times its sum to within 0.1 percent (both in `cmt_bgcvegetation.txt`). No range check on the calibration parameters was found in the reader; this is not yet a complete search of the source. |

## What follows from those answers

- **A parameter's id needs more than its name.** The canonical id is the name with its plant-type column; the community type is a property of the case (one case calibrates one community type), and the file follows from the name. Names with a compartment index keep it in the name as written (`cfall(0)`).
- **The writer edits a value in place** in the workspace's copy of the file, leaving every other line and the line order untouched.
- **Targets come from the per-variable output files**, so each target names its variable, its stage, its time step and, where the variable has them, its plant type and compartment.
- **A case is one pixel and one community type**, run serially; the sample run of 1100 model years took about three minutes.

## Not yet known

- Calibration targets for community type 20: the model's own targets file (`pyddt/src/pyddt/calibration/calibration_targets.py`) has no entry for it. Community type 21 (EML tussock tundra) has one.
- Which parameters beyond `cmt_calparbgc.txt` the developers calibrate, and in what order (their own calibration is staged).
