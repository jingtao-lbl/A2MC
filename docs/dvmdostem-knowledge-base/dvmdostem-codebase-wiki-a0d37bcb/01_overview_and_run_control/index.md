**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** Index of the overview and run control topic: the main program, the run stages, the command line, the configuration file, the driving data and the run-status record.
**Last verified:** 2026-11-18

# 01. Overview and run control

This topic documents how one invocation of the `dvmdostem` executable is controlled from the outside: what the main program does from the first line to the last, which command-line options and configuration keys exist and what code each one reaches, which input files are opened and which NetCDF variables are read from them, and how the fate of each pixel is recorded. It does not document the ecosystem processes themselves, the parameter files or the body of the output-writing code; those belong to other topics of this wiki.

Every statement in these pages is tied to a file and line of the pinned commit. Paths are relative to the source root. Where the source contradicts itself (a comment against the code, a help string against the behaviour, a configuration key against the key the code reads), both sides are reported and the page says which one the code actually does.

## Pages in this topic

| Page | What it answers |
|---|---|
| [program_flow_and_run_stages.md](program_flow_and_run_stages.md) | What `main()` does step by step; the five run stages (pre-run, equilibrium, spin-up, transient, scenario), what each is for, which climate each uses and how one hands state to the next through restart files; the loop over pixels and the run mask; how success, failure, timeout and masking are written to `run_status.nc`. |
| [command_line_options.md](command_line_options.md) | Every option that `ArgHandler` defines: long name, short name, type, default, and the code that consumes it. Includes the logging options and how the log filter works. |
| [config_file_reference.md](config_file_reference.md) | Every key of `config/config.js` that `ModelData` reads and the member it sets; the per-stage module switches and the exact code each one turns on or off; the per-stage output switches; what happens to the output directory when a run starts; the output-volume estimate. |
| [driving_data_and_inputs.md](driving_data_and_inputs.md) | Each input file (climate, CO2, vegetation, drainage, soil texture, topography, fire, run mask), the NetCDF variables read from it and the reading code; how monthly climate is turned into daily driving data for each stage. |

## Source files this topic owns

| File | Lines | Role |
|---|---|---|
| `src/TEM.cpp` | 1,094 | The main program: `main()` (src/TEM.cpp:142), the per-pixel stage driver `advance_model()` (src/TEM.cpp:604), and the two functions that create and write the run-status file (src/TEM.cpp:970, src/TEM.cpp:1046). |
| `src/ArgHandler.cpp` | 186 | Defines every command-line option with the Boost program-options library (src/ArgHandler.cpp:13-153) and a partial check of option combinations (src/ArgHandler.cpp:158-179). |
| `include/ArgHandler.h` | 84 | The option storage members (include/ArgHandler.h:20-48) and their inline getters (include/ArgHandler.h:57-82). |
| `src/ModelData.cpp` | 767 | Reads the configuration file into members (src/ModelData.cpp:29-134), applies command-line overrides (src/ModelData.cpp:140-164), holds the module-switch setters and getters (src/ModelData.cpp:176-270), and creates the empty NetCDF output files (src/ModelData.cpp:295-762). |
| `include/ModelData.h` | 178 | Declares the configuration members and the private module-switch flags (include/ModelData.h:152-170). |
| `src/TEMLogger.cpp` | 218 | The global logger, the severity names and the severity and time-scope filter (src/TEMLogger.cpp:155-207). |
| `src/OutputEstimate.cpp` | 289 | Estimates the output volume before the run and converts the `--max-output-volume` string to bytes (src/OutputEstimate.cpp:19-134, src/OutputEstimate.cpp:249-283). |
| `src/Climate.cpp` | 794 | Loads the climate and CO2 series for one pixel and builds one year of daily driving data (src/Climate.cpp:388-477, src/Climate.cpp:662-749). |
| `include/Climate.h` | 104 | Declares the monthly, averaged and daily climate containers (include/Climate.h:25-71). |
| `include/errorcode.h` | 47 | The four run-status codes and the missing-value constants (include/errorcode.h:17-24). |
| `config/config.js` | 143 | The shipped run configuration, a JSON file with `//` comments. |

Several facts in these pages needed a look into files owned by other topics, because that is where a setting is consumed. Those files are cited where used: `src/Runner.cpp` (the year and month loop, the time limit, the output gating), `src/Cohort.cpp` (the constructor that opens the input files, and the monthly update that tests the module switches), `src/TEMUtilityFunctions.cpp` (the NetCDF readers), `src/WildFire.cpp` (the fire inputs and the stage-dependent ignition rule), `src/MineralInfo.cpp` (soil texture), `src/Soil_Bgc.cpp`, `src/Vegetation_Bgc.cpp` and `src/Vegetation.cpp` (the nitrogen and leaf-area switches), and `src/CalController.cpp` (the calibration JSON location).

## The run in one screen

1. `main()` parses the command line, sets up logging, reads the configuration file into a `ModelData` object and overlays the command-line values on it (src/TEM.cpp:145-171).
2. It reads the run mask, a two-dimensional integer array, and takes the grid size from it (src/TEM.cpp:224-228).
3. It deletes and recreates the output directory, unless told not to, and writes a record of the configuration there (src/TEM.cpp:260-301).
4. It creates one empty restart file for each stage that has a non-zero year count, an empty `run_status.nc`, and one empty NetCDF file per requested output variable per stage whose output switch is on (src/TEM.cpp:322-365).
5. It estimates the output volume and exits if the estimate exceeds the cap (src/TEM.cpp:385-407).
6. It loops over every cell of the grid. A cell whose mask value is zero is recorded as masked; any other cell is run through `advance_model()` inside a `try` block (src/TEM.cpp:467-522).
7. `advance_model()` builds a `Runner` for the pixel and runs the stages in the fixed order pre-run, equilibrium, spin-up, transient, scenario, each only if its year count is above zero (src/TEM.cpp:630, src/TEM.cpp:683, src/TEM.cpp:752, src/TEM.cpp:813, src/TEM.cpp:871).
8. The outcome of each pixel (success with its run time, timeout, failure, or masked) is written into `run_status.nc` (src/TEM.cpp:491-492, src/TEM.cpp:498, src/TEM.cpp:514, src/TEM.cpp:521).

## Quick reference: stages

| Stage | Option | Stage string passed to the year loop | Climate | CO2 | Fire rule |
|---|---|---|---|---|---|
| Pre-run | `-p`, `--pr-yrs` | `"pre-run"` (src/TEM.cpp:661) | Monthly means over the baseline years, the same every year (src/Climate.cpp:664-674) | First value of the CO2 series (src/Climate.cpp:669) | Fire return interval (src/WildFire.cpp:147) |
| Equilibrium | `-e`, `--eq-yrs` | `"eq-run"` (src/TEM.cpp:729) | Same as pre-run | Same as pre-run | Fire return interval |
| Spin-up | `-s`, `--sp-yrs` | `"sp-run"` (src/TEM.cpp:795) | The first 30 years of the historic series, repeated (src/Runner.cpp:69-72) | The first 30 values of the series, repeated (src/Climate.cpp:683) | Fire return interval |
| Transient | `-t`, `--tr-yrs` | `"tr-run"` (src/TEM.cpp:853) | The historic series, year by year (src/Runner.cpp:74-77) | The historic CO2 series, year by year | Explicit fire record (src/WildFire.cpp:159) |
| Scenario | `-n`, `--sc-yrs` | `"sc-run"` (src/TEM.cpp:916) | The projected series, loaded at the start of the stage (src/TEM.cpp:909) | The projected CO2 series (src/TEM.cpp:910) | Projected explicit fire record (src/TEM.cpp:911) |

All five year counts default to zero (src/ArgHandler.cpp:82-100). With no stage option on the command line, no stage runs.

## Quick reference: run-status codes

| Code | Constant | Written when |
|---|---|---|
| 100 | `STATUS_SUCCESS` (include/errorcode.h:17) | `advance_model()` returned without throwing (src/TEM.cpp:491) |
| 0 | `STATUS_MASKED` (include/errorcode.h:18) | The run-mask value of the cell is zero (src/TEM.cpp:521) |
| -5 | `STATUS_TIMEOUT` (include/errorcode.h:19) | A `temutil::CellTimeExceeded` exception was caught (src/TEM.cpp:495-498) |
| -100 | `STATUS_FAIL` (include/errorcode.h:20) | Any other `std::exception` was caught (src/TEM.cpp:502-514) |
| -9999 | `MISSING_I` (include/errorcode.h:22) | The fill value of the variable: the cell was never written (src/TEM.cpp:1017) |

## Quick reference: files a run creates in the output directory

| File | Created at | Content |
|---|---|---|
| `config_record.js` | src/TEM.cpp:276-301 | The original configuration, the full command line, the process count and the build's version string |
| `restart-pr.nc`, `restart-eq.nc`, `restart-sp.nc`, `restart-tr.nc`, `restart-sc.nc` | src/TEM.cpp:322-341 | One per stage with a non-zero year count; the end-of-stage state of every pixel |
| `run_status.nc` | src/TEM.cpp:345 | Variables `run_status` and `total_runtime` on the grid |
| `<NAME>_<yearly|monthly|daily>_<stage>.nc` | src/ModelData.cpp:453 | One per requested output variable, for stages `eq`, `sp`, `tr`, `sc` whose switch is on |
| `fail_log.txt` | src/TEM.cpp:509 | Appended only when a pixel throws; one line per failed pixel |

## Terms used in this topic

- **Pixel, cell, cohort.** One grid position `(row, col)`, also written `(y, x)`. The source uses all three words for the same thing (src/TEM.cpp:411-415).
- **Stage.** One of the five consecutive periods of a run. The two-letter codes are `pr`, `eq`, `sp`, `tr`, `sc`.
- **Run mask.** The NetCDF variable `run` on dimensions `Y` and `X`; a non-zero value means the pixel is run (src/TEMUtilityFunctions.cpp:273-284, src/TEM.cpp:470-474).
- **Module switch.** One of eight booleans in `ModelData` that turn a group of processes on or off for the current stage (include/ModelData.h:152-170).
- **Restart file.** A NetCDF file holding the model state of every pixel at the end of a stage.
- **Calibration mode.** The mode enabled by `--cal-mode`, in which the model also writes JSON files for an interactive viewer (src/Runner.cpp:34-36).
- **CMT.** Community type, the integer that selects one block of each parameter file.
- **FRI.** Fire return interval, in years, read from the `fri` variable of the fire file (src/WildFire.cpp:46).

## Discrepancies found in the source

These are listed here once and explained on the page named.

| What | Where | Page |
|---|---|---|
| The configuration file ships the key `calibration-IO.unique_pid_tag` (config/config.js:51) but the code reads `calibration-IO.pid_tag` (src/ModelData.cpp:115). The value read is then overwritten from the command line in any case (src/ModelData.cpp:149). | config/config.js, src/ModelData.cpp | config_file_reference.md |
| `stage_settings.tr_yrs` and `stage_settings.sc_yrs` are read (src/ModelData.cpp:41-42) but are commented out in the shipped file (config/config.js:117-118) and always overwritten from the command line (src/ModelData.cpp:147-148). | src/ModelData.cpp | config_file_reference.md |
| The help text of `--cal-mode` says the program "will be forced to run a single site" (src/ArgHandler.cpp:17-18). No code enforcing this was found in `src/TEM.cpp` or `src/ArgHandler.cpp`. | src/ArgHandler.cpp | command_line_options.md |
| The member comment says `force_cmt` is "calibration mode only" (include/ModelData.h:38); the code applies it whenever the value is zero or more, with no test of calibration mode (src/ModelData.cpp:161-163, src/Cohort.cpp:47-48). | include/ModelData.h | command_line_options.md |
| The help text of `--log-level` lists five levels (src/ArgHandler.cpp:116-117); the parser accepts a sixth, `disabled` (src/TEMLogger.cpp:25). | src/ArgHandler.cpp | command_line_options.md |
| The comment in the NetCDF file builder calls `time` an "unlimited dimension" (src/ModelData.cpp:316); the code defines it with a fixed length (src/ModelData.cpp:492). | src/ModelData.cpp | config_file_reference.md |
| The comment above the saturation vapour pressure function quotes coefficients 17.62 and 22.46 (src/Climate.cpp:38-41); the code uses 17.63 and 17.27 (src/Climate.cpp:49-51). | src/Climate.cpp | driving_data_and_inputs.md |
| The comment says the value appended after December is "next Jan" (src/Climate.cpp:645); the code reads index `curr_jan+13`, which is one month after the next January (src/Climate.cpp:650). | src/Climate.cpp | driving_data_and_inputs.md |
| The spin-up stage repeats 30 years by a hard-coded modulus, flagged in the source as "FIX - 30 should not be hardcoded" (src/Runner.cpp:70-71). The baseline keys of the configuration file do not affect it (include/Climate.h:16). | src/Runner.cpp | driving_data_and_inputs.md |
| The averaging window excludes its end year: the loop runs over `start_idx <= iy < end_idx` (src/Climate.cpp:543) and divides by `end_yr - start_yr` (src/Climate.cpp:527, src/Climate.cpp:551). | src/Climate.cpp | driving_data_and_inputs.md |
| `Cohort::md` is set to the address of the `Runner` constructor's by-value parameter (src/Runner.cpp:19, src/Runner.cpp:31, src/Cohort.cpp:34-35), and `Cohort::setModelData` (src/Cohort.cpp:211) is not called anywhere in `src` or `include`. The module switches are set through this pointer (src/TEM.cpp:649). | src/Runner.cpp | config_file_reference.md |

## What is not in the source

- There is no option or configuration key that selects a stage by name. A stage runs if and only if its year count is above zero.
- There is no `output_nc_pr` key. The pre-run stage never produces NetCDF output: no file is created for it (src/TEM.cpp:351-365) and the write gates test only `eq`, `sp`, `tr` and `sc` (src/Runner.cpp:141-144, src/Runner.cpp:166-169).
- The `time-major` loop order is not implemented; selecting it logs "DO NOTHING. NOT IMPLEMENTED YET." and the program ends normally (src/TEM.cpp:534-535).
- `ArgHandler::verify()` is described in the source as a stub (src/TEM.cpp:159) and logs "Argument validation/verification NOT fully implemented yet!" (src/ArgHandler.cpp:160).
- The `ERRORKEY` enumeration at the top of `include/errorcode.h` (include/errorcode.h:3-14) is not the run-status mechanism. A search of `src` and `include` for its member names found no use outside that header.
- `ModelData` declares `loop_order`, `changeclimate`, `changeco2`, `useseverity` and `outSiteDay` (include/ModelData.h:36, include/ModelData.h:109-112, include/ModelData.h:117). The lines that would have read three of them from the configuration file are commented out with the note "Unused (11/23/2015)" (src/ModelData.cpp:129-132).

## How a setting reaches the code

There are three layers, and knowing which layer a value lives in tells where to look for it.

1. **The command line.** Parsed into private members of the global `ArgHandler` object (src/ArgHandler.cpp:148-151). Some code reads these members directly through getters, for example the restart-file creation (src/TEM.cpp:322) and the output cleanup switch (src/TEM.cpp:261).
2. **The configuration file.** Parsed into a JSON value and read key by key into public members of one `ModelData` object in `main()` (src/TEM.cpp:165-168). `ModelData::update()` then copies a fixed set of command-line values over it (src/ModelData.cpp:140-164).
3. **The per-pixel copy.** Each pixel's `Runner` receives the `ModelData` by value and keeps a copy (src/Runner.cpp:19-25). The stage blocks change the eight active module switches on the per-pixel settings as the pixel moves from stage to stage (for example src/TEM.cpp:695-702), so the switches a process sees are those of the stage the pixel is in.

The eight active module switches are private members with getters and setters (include/ModelData.h:119-149, include/ModelData.h:152-170); everything else in `ModelData` is a public member read directly.

## Numbers fixed in the code

These values are constants of the pinned source, not settings.

| Value | Meaning | Line |
|---|---|---|
| 30 | Years of historic climate that the spin-up stage repeats | src/Runner.cpp:71 |
| 2 | Years before the next fire at which the equilibrium stage ends when the disturbance module is on | src/TEM.cpp:719, src/TEM.cpp:722 |
| 100 | Equilibrium length above which a `fatal` message is logged if daily output is requested | src/TEM.cpp:353 |
| 365 | Days in every year (`DINY`) | include/timeconst.h:4 |
| 8 | Bytes per value assumed by the output-volume estimate | src/OutputEstimate.cpp:84 |
| 1024 | Multiplier between size units in `--max-output-volume` | src/OutputEstimate.cpp:279 |
| -9999 | Missing value and NetCDF fill value (`MISSING_I`, `MISSING_F`, `MISSING_D`) | include/errorcode.h:22-24 |
| 0 | Value given to "uninitialized" data (`UIN_I`, `UIN_F`, `UIN_D`); the source notes that flag values such as -999999.0 broke the model dynamics | include/errorcode.h:34-41 |

## Defaults that surprise

- Every stage length defaults to 0 (src/ArgHandler.cpp:82-100).
- The default log level is `warn` (src/ArgHandler.cpp:115), and `monitor` ranks above it (include/TEMLogger.h:32-34).
- The default output cap is `0.75 GB` (src/ArgHandler.cpp:35).
- The shipped configuration writes NetCDF output for the transient and scenario stages only (config/config.js:27-30).
- The shipped configuration has the disturbance module off in all five stages (config/config.js:71).
- The output directory is deleted at the start of a run unless `--no-output-cleanup` is given or a restart file is named (src/TEM.cpp:261-268).

## Reading order

A reader new to the model should start with [program_flow_and_run_stages.md](program_flow_and_run_stages.md), then read [driving_data_and_inputs.md](driving_data_and_inputs.md) for what each stage is fed, and use the two reference pages as lookups. A reader setting up a calibration run of one pixel needs, at minimum: the stage options `-p -e -s -t -n`, `--force-cmt`, `--cal-mode`, `--log-level`, `--max-output-volume`, the `IO` block of the configuration file and the `stage_settings` block.
