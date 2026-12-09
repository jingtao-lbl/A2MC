**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** Index of the topic "Restart files and the model's own calibration mode": what the topic covers, its pages, the source files behind it, the main findings, and the terms it uses
**Last verified:** 2026-11-19

# Restart files and the model's own calibration mode

## What this topic covers

This topic documents two mechanisms of DVM-DOS-TEM that sit between run stages and around a run, and the developers' written account of how they use them to calibrate:

1. **Restart files.** The NetCDF files `restart-<stage>.nc` that hold the model state at the end of each run stage, and how a later stage starts from them.
2. **Calibration mode.** The command-line option `--cal-mode`, which adds a controller that can pause the run, switch modules, reload parameters and stop at a given year, and which writes the model state as JSON files each simulated year and month.
3. **The developers' calibration procedure.** What the DVM-DOS-TEM team's own documents say about the order in which parameters are fitted to targets.
4. **The calibration targets file.** The Python file in which the developers keep the target values for each community type.

The first two are described from the C++ source. The third is a report of documentation, marked as such. The fourth is described from the Python file itself.

## Pages

| Page | What it answers | Lines of evidence it rests on |
|---|---|---|
| [`restart_files.md`](restart_files.md) | What does `restart-<stage>.nc` hold, variable by variable? When is it created, written and read? Which stage starts from which file? What does the `restart_from` key do? What is not in a restart? | `src/RestartData.cpp`, `include/RestartData.h`, the stage blocks of `src/TEM.cpp`, `Cohort::set_restartdata_from_state` and the nine `set_state_from_restartdata` routines |
| [`calibration_mode.md`](calibration_mode.md) | What does `--cal-mode` switch on? Where can the run pause? Which commands exist? What are the keys of the directives file and when are they evaluated? What is in the yearly and monthly JSON, where is it written, and what do `caldata_tree_loc`, `--pid-tag`, `--last-n-json`, `--tar-caljson` and `--archive-all-json` do? | `src/CalController.cpp`, `include/CalController.h`, `config/calibration_directives.txt`, `Runner::output_caljson_yearly` and `Runner::output_caljson_monthly` in `src/Runner.cpp`, `src/ArgHandler.cpp` |
| [`developers_calibration_procedure.md`](developers_calibration_procedure.md) | In what order do the developers fit which parameters against which targets, with which modules on? What run lengths do they use? How do they judge equilibrium? Where do their documents disagree with the source? | `docs_src/sphinx/source/calibration.rst`, the two tutorials under `docs_src/sphinx/source/examples_and_tutorials/`, `mads_calibration/README.md`, the two demo configs and `mads_calibration/equilibrium_check.py` |
| [`calibration_targets_file.md`](calibration_targets_file.md) | What keys does a targets entry have, and which are per plant functional type or per compartment? What units does the file state? Which community types have an entry? What is the full entry for community type 21? Which community types have parameters but no targets? | `pyddt/src/pyddt/calibration/calibration_targets.py`, compared with `parameters/cmt_calparbgc.txt` |

## The source files of this topic

| File | Lines | Role |
|---|---|---|
| `src/RestartData.cpp` | 1,833 | the restart data class: reset, NetCDF file definition, read and write per variable group, range check, log dump, MPI datatype |
| `include/RestartData.h` | 149 | the members of the class, which are the restart variables |
| `src/CalController.cpp` | 741 | the calibration controller: command table, directives, pause loop, JSON directory handling, archiving |
| `include/CalController.h` | 125 | its declaration |
| `config/calibration_directives.txt` | 14 | the directives file, shipped with examples only, all commented out |
| `src/Runner.cpp` (two routines) | lines 400-645 and 648-903 | `output_caljson_monthly` and `output_caljson_yearly` |
| `docs_src/sphinx/source/calibration.rst` | 279 | the developers' conceptual guide to calibration |
| `docs_src/sphinx/source/examples_and_tutorials/manual_calibration.rst` | 31 | a stub: an outline only |
| `docs_src/sphinx/source/examples_and_tutorials/mads_assisted_calibration.rst` | 141 | the automated workflow |
| `pyddt/src/pyddt/calibration/calibration_targets.py` | 1,151 | the targets |
| `mads_calibration/README.md`, `ca-config-demo.yaml`, `sa-demo-config.yaml` | 107, 98, 78 | the automated workflow's description and its two demo configurations |

Code outside those files is cited where one of the mechanisms cannot be explained without it, chiefly the stage sequence in `src/TEM.cpp` (`advance_model`, `src/TEM.cpp:604-930`), the option definitions in `src/ArgHandler.cpp`, and the restore routines of the components.

## Main findings, one line each

Each is developed, with citations, on the page named.

### Restart files (`restart_files.md`)

- A run writes one restart file per stage that has years, named `restart-pr.nc`, `restart-eq.nc`, `restart-sp.nc`, `restart-tr.nc`, `restart-sc.nc`, in the output directory (`src/TEM.cpp:232-236`, `:323-341`).
- A file holds 63 variables per pixel and no time dimension: a single snapshot at the end of the stage (`src/RestartData.cpp:43`, `:973-993`).
- **Spin-up, transient and scenario read a restart file; equilibrium does not.** Equilibrium continues from the pre-run in memory, and `restart-pr.nc` is written but never read by `src/TEM.cpp` (`src/TEM.cpp:674`, `:771-775`).
- **`restart_from` is one path shared by every stage of an invocation** (`src/TEM.cpp:779`, `:838`, `:898`), and it forbids pre-run and equilibrium years (`src/TEM.cpp:184-188`).
- **Five variables are written and read but not restored**: `LIQsnow`, `snwextramass`, `numsnwl`, `numsl`, `watertab`. Snow liquid water is set to zero on restart (`src/Snow_Env.cpp:275`).
- **The 12-month litterfall C:N history comes back with at most one value**, because the restore loop clears the queue on every pass (`src/Soil_Bgc.cpp:368-375`).
- A restart carries no parameters, no driving data, no module switches, no calendar position and no community type number. The one parameter-like quantity it does carry is the C:N ratio `vegC2N`, restored into `bgcpar.c2neven` (`src/Vegetation_Bgc.cpp:151`).
- The files have no units attributes; the only attributes are `_FillValue` and the global `Git_SHA` (`src/RestartData.cpp:1284`).

### Calibration mode (`calibration_mode.md`)

- **Calibration mode does not calibrate.** It pauses, switches, reloads and reports; it contains no objective function and no search.
- The run can pause on `SIGINT` or `SIGTERM` at the next year boundary, at a `pauseat` year, or at the end of each stage with `--inter-stage-pause` (`src/CalController.cpp:29`, `:263-270`, `:200-204`). **Ctrl-C pauses the model; it does not stop it.**
- There are 19 commands; `r` rereads `cmt_calparbgc.txt` into the running model without resetting its state (`src/CalController.cpp:612-625`).
- The directives file has three kinds of key: `"quitat"`, `"pauseat"`, and a year written as a string holding a list of commands (`src/CalController.cpp:255-285`). **Years are counted from zero within each stage**, and year-keyed command lists are skipped in the pre-run while `quitat` and `pauseat` are not (`src/CalController.cpp:271-273`).
- A module switched by a command or a directive is reset from the configuration at the start of the next stage (`src/TEM.cpp:695-702`).
- JSON files go to `<caldata_tree_loc>/dvmdostem[-<tag>]/calibration/{yearly,monthly,daily}`, by default under `/tmp`, **not** into the output directory (`src/CalController.cpp:126-144`; `config/config.js:52`).
- The three folders are emptied at the start of every stage (`src/CalController.cpp:182-185`); `--tar-caljson` saves them as `<output_dir>/<stage>-data.tar.gz` (`src/CalController.cpp:496-498`).
- `--last-n-json N` limits the yearly files only, per stage (`src/Runner.cpp:155-162`).
- **The config key `unique_pid_tag` is not read by the code**, which looks for `pid_tag` and then overwrites it with the command-line value (`config/config.js:51`; `src/ModelData.cpp:115`, `:149`).
- The option's help says calibration mode forces a single site; no code enforcing that was found.

### The developers' procedure (`developers_calibration_procedure.md`)

- Three stages, in order: fit `cmax` to GPP without nitrogen limitation with nitrogen feedback off; then with it on fit `nmax` and `micbnup` to GPP and available nitrogen, `krb` to NPP, `cfall` to vegetation carbon, `nfall` to vegetation nitrogen; then fit the four `kdc*` rates to soil carbon stocks (`docs_src/sphinx/source/calibration.rst:230-269`).
- Run lengths: 200 to 500 equilibrium years for vegetation parameters, several thousand for soil (`calibration.rst:225-228`); the demo configuration uses 100 pre-run and 200 equilibrium years (`mads_calibration/ca-config-demo.yaml:52`).
- Equilibrium, in the developers' script: over the last 30 years, a coefficient of variation of at most 15 percent, and a trend slope of at most 0.001 of the target when the trend is significant at 0.1 (`mads_calibration/equilibrium_check.py:40`, `:93-108`).
- The manual calibration tutorial is an outline with no procedure in it.
- Seven places where the documents are out of date or disagree with the source are listed at the end of that page.

### The targets file (`calibration_targets_file.md`)

- One dictionary entry per community, keyed by a free-text name, with the number in a `'cmtnumber'` field; 37 entries.
- Four flux targets per plant functional type, two pool targets per plant functional type and compartment, six whole-community soil and moss targets. No uncertainty is stored.
- **Community types 12, 20 and 31 have parameters in `parameters/cmt_calparbgc.txt` and no targets entry under their number.** Targets entries numbered 8, 9 and 61 have no parameter block under theirs. The entry numbered 9, "Shrub tundra EML", has the same plant type names as parameter block 20, "EML Shrub Tundra".
- `cmtnumbers()` raises `KeyError` at this commit because the `"meta"` block has no `'cmtnumber'`.
- Three entries have per-plant-type lists shorter than ten.

## Quick answers, and where each is shown

| Question | Short answer | Page and section |
|---|---|---|
| Where is the restart file of the equilibrium stage? | `<output_dir>restart-eq.nc` (`src/TEM.cpp:233`) | `restart_files.md`, "Summary" |
| Can an equilibrium run be continued from a restart? | No. No code loads a restart before equilibrium, and `restart_from` is asserted empty when equilibrium years are requested (`src/TEM.cpp:687-689`) | `restart_files.md`, "Practical consequences for calibration runs" |
| Does a transient-only run find the spin-up state by itself? | Only if `restart-sp.nc` is already in the output directory and the directory is not cleaned at startup, or if `restart_from` points at the file (`src/TEM.cpp:261-268`, `:830-838`) | `restart_files.md`, "The `restart_from` key" |
| Do changed parameters take effect after a restart? | Yes, parameters are not stored in the restart; the exception is the C:N ratio saved as `vegC2N` | `restart_files.md`, "What a restart does not carry" |
| Are vegetation and soil carbon pools in the restart? | Yes: `vegc`, `strn`, `labn`, `deadc`, `deadn`, and per soil layer `rawc`, `soma`, `sompr`, `somcr`, `orgn`, `avln` | `restart_files.md`, "The variables, by group" |
| Are fluxes such as GPP in the restart? | No | `restart_files.md`, "What a restart does not carry" |
| What does an absent plant functional type look like in a restart file? | Every vegetation variable is `-9999`, including its cover (`src/Cohort.cpp:1389`, `:1399`) | `restart_files.md`, "When a file is written" |
| How do I stop a calibration-mode run at year 500 without a prompt? | A `"quitat": 500` directive; the process exits with status 0 at the start of year 500 of whichever stage reaches it first (`src/CalController.cpp:255-262`) | `calibration_mode.md`, "The calibration directives file" |
| How do I switch nitrogen feedback on partway through equilibrium? | A year-keyed directive such as `"200": ["nfeed on", "avln on"]`, or the same commands at a pause prompt | `calibration_mode.md`, "The commands" |
| Where is the yearly JSON of the last equilibrium year? | `<caldata_tree_loc>/dvmdostem[-<tag>]/calibration/yearly/<year, five digits>.json`, until the next stage starts and empties the folder | `calibration_mode.md`, "The calibration JSON files" |
| Which JSON keys correspond to the developers' targets? | The same names as the keys of the targets file, per plant type under `PFT0` to `PFT9` | `calibration_mode.md`, "What the yearly JSON holds"; `calibration_targets_file.md`, "How these keys line up" |
| Does `--last-n-json` reduce the monthly files? | No, yearly only; set `output_monthly` to `0` for that (`src/Runner.cpp:125-137`, `:155-162`) | `calibration_mode.md`, "`--last-n-json`" |
| Is there a units attribute in the JSON or the restart file? | No, in neither | both pages |
| Which parameter do the developers fit first, and against what? | `cmax`, against GPP without nitrogen limitation, with nitrogen feedback off (`docs_src/sphinx/source/calibration.rst:230-235`) | `developers_calibration_procedure.md`, "The staged order" |
| How long is an equilibrium run in their demo? | 100 pre-run years and 200 equilibrium years (`mads_calibration/ca-config-demo.yaml:52`) | `developers_calibration_procedure.md`, "Run lengths" |
| Are there targets for community type 20? | Not under that number. An entry numbered 9 has the same plant type names | `calibration_targets_file.md`, "Community types with parameters but no targets entry" |
| Do the targets have error bars? | No | `calibration_targets_file.md`, "What the file is" |

## What this topic does not cover

- **The developers' Python tools** beyond the lines cited: the calibration viewer (`pyddt/src/pyddt/calibration/calibration-viewer.py`), the sensitivity and optimization drivers (`pyddt/src/pyddt/drivers/sensitivity.py`, `madstem.py`), the quality metrics (`pyddt/src/pyddt/util/qcal.py`) and the scripts under `mads_calibration/`. They are cited where the developers' procedure depends on them and are not documented as software here.
- **The NetCDF output files** `<NAME>_<yearly|monthly|daily>_<stage>.nc` and `config/output_spec.csv`. Calibration JSON is a separate output stream from them; the developers' automated workflow reads the NetCDF files, not the JSON.
- **The meaning of each module switch inside the process code.** This topic shows where the switches are set, changed and recorded; what each one does to the equations belongs to the process topics.
- **The run status file** `run_status.nc`, which is created beside the restart files (`src/TEM.cpp:231`, `:343-345`).

## Terms used in this topic

| Term | Meaning here |
|---|---|
| Run stage | one of pre-run (`pr`), equilibrium (`eq`), spin-up (`sp`), transient (`tr`), scenario (`sc`), run in that order by `advance_model` |
| Community type (CMT) | the vegetation community of a pixel, identified by a number, with one block in each `parameters/cmt_*.txt` file |
| Plant functional type (PFT) | one of up to ten plant types of a community, index 0 to 9 |
| Compartment | leaf, stem or root of a plant functional type |
| Module switches | the eight per-stage flags `env`, `bgc`, `nfeed`, `avlnflg`, `baseline`, `dsb`, `dsl`, `dyn_lai` of `config/config.js` |
| Nitrogen feedback (`nfeed`) | the switch that makes plant production depend on nitrogen; with it off, GPP and NPP equal their not-nitrogen-limited values (`src/Vegetation_Bgc.cpp:734-738`) |
| INGPP, INNPP | GPP and NPP "ignoring nitrogen", that is not limited by nitrogen; `GPPAllIgnoringNitrogen` and `NPPAllIgnoringNitrogen` in the JSON and the targets file |
| Calibration JSON | the yearly and monthly `.json` files written in calibration mode |
| Calibration tree | the directory `<caldata_tree_loc>/dvmdostem[-<tag>]/calibration/` |
| Directives | the contents of `"calibration_autorun_settings"` in `config/calibration_directives.txt` |
| Targets | the values in `calibration_targets.py` that the developers fit the model to |
| MADS | the external optimization library used by the developers' automated workflow |

## Related topics of this wiki

- The parameters named on these pages (`cmax`, `nmax`, `cfall`, `nfall`, `kra`, `krb`, `frg`, `micbnup`, `kdcrawc`, `kdcsoma`, `kdcsompr`, `kdcsomcr`) and the way `cmt_calparbgc.txt` is read by position are documented in the topic folder `02_parameters`.
- The equations in which those parameters act (GPP, maintenance respiration, litterfall, nitrogen uptake) are documented in the topic folder `03_vegetation_bgc`.
- The stage sequence, the command-line options for stage lengths and the configuration file are documented in the topic folder `01_overview_and_run_control`.

This topic cites the equations only to anchor what the developers' documents say; it does not restate them.

## How the pages were verified

- Every line number was taken from the checkout at commit `a0d37bcb` and each page's citations were checked against the file after writing.
- The list of restart variables that are restored was obtained by listing every member of the restart object referenced in the nine restore routines, and comparing it with the list of variables defined in the file.
- The list of community types in the targets file, the key sets of its entries and the lengths of its lists were obtained by loading the dictionary from the file with Python and comparing them programmatically; the list of community types in `parameters/cmt_calparbgc.txt` was taken from its `// CMTnn //` header lines.
- **The model was not run and no test was executed.** Statements about run-time behaviour ("fires again in a later stage", "the deque holds at most one value") are readings of the code, and are worded as such on the pages.
- Statements of absence ("no code enforcing that was found", "not read by the code") are based on `git grep` over `src`, `include` and `config` at the pinned commit for the names concerned.

The companion file `UNIVERSAL_CONTEXT.md`, one level up, states the conventions every topic of this wiki follows: the pinned commit, the citation form, and the rule that the source decides where a document and the code disagree.
