**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** The main program step by step, the five run stages and how state passes between them, the loop over pixels and the run mask, and how each pixel's outcome is recorded in `run_status.nc`.
**Last verified:** 2026-11-18

# Program flow and run stages

The whole run is driven by two functions in `src/TEM.cpp`. `main()` (src/TEM.cpp:142-556) sets everything up and loops over the grid. `advance_model()` (src/TEM.cpp:604-967) takes one pixel through the stages. Two helpers create and write the status file: `create_empty_run_status_file()` (src/TEM.cpp:970-1044) and `write_status_info()` (src/TEM.cpp:1046-1094).

## 1. `main()` step by step

### 1.1 Command line and early exits

The option handler is a global object created before `main()` starts (src/TEM.cpp:138). `main()` first calls `args->parse(argc, argv)` (src/TEM.cpp:145). If `--help` was given it prints the option list and returns 0 (src/TEM.cpp:146-149). If `--sha` was given it prints the compile-time string `GIT_SHA` and returns 0 (src/TEM.cpp:150-153). `GIT_SHA` is defined by the build from `git describe --abbrev=6 --dirty --always --tags` (Makefile:133, Makefile:145). Both exits happen before logging is set up and before the configuration file is read.

### 1.2 Logging

`setup_logging()` is called with the values of `--log-level` and `--log-scope` (src/TEM.cpp:156). It installs one console sink on `std::clog` and a filter on severity and on time scope (src/TEMLogger.cpp:155-207). An unknown level name ends the program with exit code -1 (src/TEMLogger.cpp:194-199). Details are in [command_line_options.md](command_line_options.md).

### 1.3 Argument check and floating-point exceptions

`args->verify()` is called next (src/TEM.cpp:159). The comment beside the call says "stub - doesn't really do anything yet". It does end the program if `--pid-tag` is given without `--cal-mode` (src/ArgHandler.cpp:164-167). If `--fpe` was given, `enable_floating_point_exceptions()` unmasks floating-point traps (src/TEM.cpp:161-162). That function only has an effect when the build defined `BSD_FPE` or `GNU_FPE`; under `GNU_FPE` it enables traps on division by zero, invalid operation and overflow (src/TEM.cpp:123-136).

### 1.4 Configuration

The configuration file named by `--ctrl-file` is parsed into a JSON value (src/TEM.cpp:165), a `ModelData` object is built from it (src/TEM.cpp:168), and `modeldata.update(args)` overlays the command-line values (src/TEM.cpp:171). The parser exits with code -1 on a JSON syntax error (src/TEMUtilityFunctions.cpp:254-257). What `update()` copies is fixed: the five stage year counts, the PID tag, the three calibration-JSON settings, the inter-stage pause if set on the command line, and the forced community type if it is zero or more (src/ModelData.cpp:144-163).

### 1.5 Restart sanity checks

If `IO.restart_from` in the configuration is not empty, three `assert` statements require that the file exists, that the pre-run year count is zero and that the equilibrium year count is zero (src/TEM.cpp:181-190). These are C `assert` calls, so they abort the whole program rather than marking a pixel as failed.

### 1.6 Timing and unbuffered output

The five stage lengths are logged (src/TEM.cpp:201-205). Buffering is turned off on standard output and standard error (src/TEM.cpp:208-209). The program start time is stored in `stime` and copied into `modeldata.cell_stime` (src/TEM.cpp:212-213).

### 1.7 Run mask and file names

`temutil::read_run_mask()` reads the mask (src/TEM.cpp:224). The grid size is taken from it: the number of rows is the outer vector's length and the number of columns is the length of the first row (src/TEM.cpp:227-228). Six file names are then built by appending fixed names to the output directory: `run_status.nc`, `restart-pr.nc`, `restart-eq.nc`, `restart-sp.nc`, `restart-tr.nc`, `restart-sc.nc` (src/TEM.cpp:231-236).

### 1.8 Parallel setup

Two variables, `id = 0` and `ntasks = 1`, are set as the single-process defaults (src/TEM.cpp:239-240). In a build with `WITHMPI`, `MPI_Init` is called and the two variables take the rank and the process count (src/TEM.cpp:242-251).

### 1.9 Output directory

Only the process with `id == 0` handles the output directory (src/TEM.cpp:255). If the directory exists it is deleted with `boost::filesystem::remove_all`, unless `--no-output-cleanup` was given or `IO.restart_from` is not empty, in which case a warning is logged and the directory is kept (src/TEM.cpp:260-269). The directory is then created (src/TEM.cpp:271).

The same block writes `config_record.js` into the output directory. It holds the original parsed configuration under `original_config`, the whole command line as one string under `CLI_command`, and under `other_config` the process count and `GIT_SHA` (src/TEM.cpp:276-301). The record stores the configuration as read from the file; the source notes that the updated `ModelData` settings are not logged (src/TEM.cpp:294-295).

In an MPI build the other processes wait at a barrier until process 0 has finished this block (src/TEM.cpp:303-311).

### 1.10 Empty restart files, status file and output files

One empty restart file is created for each stage whose command-line year count is above zero (src/TEM.cpp:322-341). The comment explains the condition: "This avoids overwriting any restart files that might be in use" (src/TEM.cpp:319-320). An empty `run_status.nc` is created (src/TEM.cpp:345).

Empty NetCDF output files are created per stage, for the four stages `eq`, `sp`, `tr` and `sc`, each only if its year count is above zero and its output switch (`nc_eq`, `nc_sp`, `nc_tr`, `nc_sc`) is on (src/TEM.cpp:351-365). There is no such call for the pre-run stage. If the equilibrium stage is longer than 100 years and any daily output is requested, a message is logged at severity `fatal` but the program is not stopped at that point (src/TEM.cpp:353-355).

The program then scans the output directory for a file whose path contains `CMTNUM` and warns if none is found (src/TEM.cpp:368-381).

### 1.11 Output volume check

An `OutputEstimate` is built and its table logged at severity `info` (src/TEM.cpp:385-386). If `--max-output-volume` is the string `-1` the check is skipped (src/TEM.cpp:388-389). Otherwise the string is converted to bytes; a negative result ends the program with exit code -1 (src/TEM.cpp:392-398), and so does an estimate for all active cells that exceeds the cap (src/TEM.cpp:400-406). The estimate itself is described in [config_file_reference.md](config_file_reference.md).

### 1.12 The loop over pixels

The loop runs only if `--loop-order` is `space-major`, the default (src/TEM.cpp:409). The value `time-major` logs "DO NOTHING. NOT IMPLEMENTED YET." (src/TEM.cpp:534-535). Any other string matches neither branch.

Without MPI the loop is two nested `for` loops over rows and columns, parallelized by OpenMP with `collapse(2) schedule(dynamic)` (src/TEM.cpp:466-468). With MPI it is one loop over a flattened cell index that starts at the process rank and advances by the process count, so that process `id` handles cells `id`, `id + ntasks`, `id + 2*ntasks` and so on; the row is `curr_cell / num_cols` and the column `curr_cell % num_cols` (src/TEM.cpp:449-457).

For each cell the mask value is converted to `bool` (src/TEM.cpp:470), so any non-zero mask value means "run". The body is described in section 4.

### 1.13 End

After the loop the total wall time is logged and also printed to standard output, and `main()` returns 0 (src/TEM.cpp:549-555). In an MPI build `MPI_Finalize` is called inside the `space-major` branch, right after the loop (src/TEM.cpp:526). The return value is 0 even if some or all pixels failed; the per-pixel outcome is only in `run_status.nc` and `fail_log.txt`.

## 2. `advance_model()`: one pixel through the stages

### 2.1 Setup common to all stages

A `Runner` is constructed for the pixel (src/TEM.cpp:615). Its constructor copies the `ModelData`, resets the per-cell start time, constructs the `Cohort` (which opens all the input files for this pixel; see [driving_data_and_inputs.md](driving_data_and_inputs.md)) and, in calibration mode, creates the calibration controller (src/Runner.cpp:25-37).

One year of daily climate is prepared for year index 0 with the stage string `"eq"`; the comment says the program crashes without it (src/TEM.cpp:619-621). Then `initialize_internal_pointers()` and `initialize_state_parameters()` are called; the second "sets data based on values in cohortlookup", that is, from the parameter files (src/TEM.cpp:623-624). This is the initial state of every run that does not load a restart file.

Each stage block has the same shape:

1. It is skipped unless the stage's year count in `ModelData` is above zero.
2. In calibration mode `handle_stage_start()` is called.
3. The eight module switches of the stage are copied from the configuration members into the active switches.
4. For spin-up, transient and scenario, the state is loaded from a restart file.
5. `runner.run_years(0, <years>, "<stage string>")` runs the stage.
6. The state is copied into the restart structure and written to the stage's restart file at this pixel's row and column.
7. In calibration mode `handle_stage_end("<code>")` is called.

### 2.2 The year and month loop

`Runner::run_years(start_year, end_year, stage)` loops the year index `iy` from `start_year` up to but not including `end_year` (src/Runner.cpp:59). Every stage is called with a start of 0, so `iy` is always the index of the year within the stage, not a calendar year. At the top of each year it prepares the daily driving data; the year index passed depends on the stage string (src/Runner.cpp:64-77):

| Stage string contains | Year index passed to `prepare_daily_driving_data` |
|---|---|
| `eq` or `pre` | `iy` (ignored for the climate, which is the baseline mean) |
| `sp` | `iy % 30` |
| `tr` or `sc` | `iy` |

Inside the year it loops over 12 months, calling `cohort.updateMonthly(iy, im, DINM[im], stage)` and then `monthly_output()` (src/Runner.cpp:96-101). `DINM` is the fixed table of days per month with February at 28 (include/timeconst.h:6). After the month loop it calls `yearly_output()` (src/Runner.cpp:116). The time-limit test sits inside the month loop (src/Runner.cpp:105-111); see section 5.

### 2.3 Pre-run (`pr`)

**Purpose.** The comment in the source describes it as an "Env-only 'pre-run' stage" that "should use only the env module", with "fixed climate that is averaged over first X years" and a "static (fixed) co2 value (first element of co2 file)" (src/TEM.cpp:632-639). Which modules are actually on is decided by the `stage_settings.pr` block of the configuration file, not by this comment; the shipped file turns on `env` only (config/config.js:65-74).

**Conditions.** Runs if `pr_yrs > 0` (src/TEM.cpp:630). An `assert` requires `restart_from` to be empty (src/TEM.cpp:641-642).

**Run.** `runner.run_years(0, modeldata.pr_yrs, "pre-run")` (src/TEM.cpp:661).

**Hand-off.** The state is written to `restart-pr.nc` (src/TEM.cpp:667-674). No code in `advance_model()` reads `restart-pr.nc` back: the equilibrium block has no call to `update_from_ncfile` (src/TEM.cpp:683-749). The equilibrium stage continues from the in-memory state of the same `Runner` object.

### 2.4 Equilibrium (`eq`)

**Purpose.** Run the model under a constant climate until the pools stop changing. This is the stage the developers' calibration compares with targets (see the universal context of this wiki).

**Conditions.** Runs if `eq_yrs > 0` (src/TEM.cpp:683). An `assert` requires `restart_from` to be empty (src/TEM.cpp:688-689).

**Length adjustment when fire is on.** If the disturbance switch of the stage is on, the number of years actually run is changed so that the stage ends two years before a fire (src/TEM.cpp:706-725). With $F$ the fire return interval of the pixel and $N$ the requested years:

- if $N < F$, a warning is logged and $N$ years are run (src/TEM.cpp:712-713);
- if $N \bmod F \neq 0$, the stage runs $F \cdot (\lfloor N/F \rfloor + 1) - 2$ years (src/TEM.cpp:717-719);
- otherwise it runs $N - 2$ years (src/TEM.cpp:721-723).

The adjusted count is a local variable so that threads do not change the shared value (src/TEM.cpp:704-706). The NetCDF output files for the stage were created earlier with a time dimension sized from the unadjusted `eq_yrs` (src/TEM.cpp:352, src/ModelData.cpp:480-492). In the second case above the adjusted length can be larger than `eq_yrs`. The shipped configuration has `dsb` off in every stage (config/config.js:71, config/config.js:81, config/config.js:91, config/config.js:101, config/config.js:111), so by default no adjustment happens.

**Run.** `runner.run_years(0, fri_adj_eq_yrs, "eq-run")` (src/TEM.cpp:729).

**Hand-off.** The state is written to `restart-eq.nc` (src/TEM.cpp:732-739).

### 2.5 Spin-up (`sp`)

**Purpose.** The closing comment of `advance_model()` describes it: "create the climate from the first X years of the driving climate dataset" (src/TEM.cpp:949-952). In the code the X is 30 (src/Runner.cpp:71). It moves the model from the constant equilibrium climate to a climate with year-to-year variation before the historic period starts.

**Conditions.** Runs if `sp_yrs > 0` (src/TEM.cpp:752).

**State in.** If `restart_from` is empty the state is loaded from `restart-eq.nc` in the output directory, with a warning that the default is being used; otherwise it is loaded from the file named by `restart_from` (src/TEM.cpp:771-780). The logical values of the restart data are verified and the state is copied into the cohort with `set_state_from_restartdata()` (src/TEM.cpp:786-792). A comment warns that a restart file containing -9999 can give impossibly low soil temperatures and that values should be checked before use (src/TEM.cpp:781-782).

**Run.** `runner.run_years(0, modeldata.sp_yrs, "sp-run")` (src/TEM.cpp:795).

**Hand-off.** The state is written to `restart-sp.nc` (src/TEM.cpp:798-804).

### 2.6 Transient (`tr`)

**Purpose.** Run through the historic driving data year by year.

**Conditions.** Runs if `tr_yrs > 0` (src/TEM.cpp:813).

**State in.** From `restart-sp.nc`, or from `restart_from` if set (src/TEM.cpp:830-839). The log line in the `restart_from` branch says "for SP stage" although this is the transient block (src/TEM.cpp:836).

**Run.** `runner.run_years(0, modeldata.tr_yrs, "tr-run")` (src/TEM.cpp:853). The year index starts at 0, so transient year 0 uses the first year of the historic climate file and the first value of the CO2 file. The number of transient years is not checked against the length of the climate file in this function.

**Hand-off.** The state is written to `restart-tr.nc` (src/TEM.cpp:856-862).

### 2.7 Scenario (`sc`)

**Purpose.** Continue from the end of the historic period under projected driving data.

**Conditions.** Runs if `sc_yrs > 0` (src/TEM.cpp:871).

**State in.** From `restart-tr.nc`, or from `restart_from` if set (src/TEM.cpp:890-899). Unlike the spin-up and transient blocks, this block does not call `verify_logical_values()` before using the restart data (compare src/TEM.cpp:902-906 with src/TEM.cpp:842-848).

**Driving data switch.** Three calls replace the historic data in the cohort with projected data: `load_proj_climate`, `load_proj_co2` and `load_proj_explicit_fire`, with the three `proj_` file names from the configuration (src/TEM.cpp:909-911).

**Run.** `runner.run_years(0, modeldata.sc_yrs, "sc-run")` (src/TEM.cpp:916). Year index 0 is the first year of the projected files.

**Hand-off.** The state is written to `restart-sc.nc` (src/TEM.cpp:919-925).

### 2.8 Summary of the hand-offs

| Stage | Reads state from | Writes state to |
|---|---|---|
| `pr` | Parameter-derived initial state (src/TEM.cpp:624) | `restart-pr.nc` (src/TEM.cpp:674) |
| `eq` | In-memory state (after `pr`, or the initial state) | `restart-eq.nc` (src/TEM.cpp:739) |
| `sp` | `restart-eq.nc` or `restart_from` (src/TEM.cpp:775, src/TEM.cpp:779) | `restart-sp.nc` (src/TEM.cpp:804) |
| `tr` | `restart-sp.nc` or `restart_from` (src/TEM.cpp:834, src/TEM.cpp:838) | `restart-tr.nc` (src/TEM.cpp:862) |
| `sc` | `restart-tr.nc` or `restart_from` (src/TEM.cpp:894, src/TEM.cpp:898) | `restart-sc.nc` (src/TEM.cpp:925) |

Three consequences follow directly from this code.

- When `restart_from` is set, every one of the spin-up, transient and scenario stages that runs loads from that same file. A run that sets `restart_from` and asks for both transient and scenario years starts the scenario stage from `restart_from`, not from the transient stage that just ran.
- When `restart_from` is empty, a later stage looks for the earlier stage's file in the output directory of the current run. The empty restart file of a stage is created only when that stage has a non-zero year count (src/TEM.cpp:322-341), and the output directory is deleted at the start unless `--no-output-cleanup` is given (src/TEM.cpp:261-268).
- Because `restart_from` being set also keeps the output directory (src/TEM.cpp:261), a restarted run writes into whatever the directory already contains.

## 3. What `-p -e -s -t -n` set

| Option | Member of `ArgHandler` | Default | Copied to | Used at |
|---|---|---|---|---|
| `-p`, `--pr-yrs` | `pr_yrs` (src/ArgHandler.cpp:82-84) | 0 | `ModelData::pr_yrs` (src/ModelData.cpp:144) | src/TEM.cpp:630, src/TEM.cpp:661 |
| `-e`, `--eq-yrs` | `eq_yrs` (src/ArgHandler.cpp:86-88) | 0 | `ModelData::eq_yrs` (src/ModelData.cpp:145) | src/TEM.cpp:683, src/TEM.cpp:706 |
| `-s`, `--sp-yrs` | `sp_yrs` (src/ArgHandler.cpp:90-92) | 0 | `ModelData::sp_yrs` (src/ModelData.cpp:146) | src/TEM.cpp:752, src/TEM.cpp:795 |
| `-t`, `--tr-yrs` | `tr_yrs` (src/ArgHandler.cpp:94-96) | 0 | `ModelData::tr_yrs` (src/ModelData.cpp:147) | src/TEM.cpp:813, src/TEM.cpp:853 |
| `-n`, `--sc-yrs` | `sc_yrs` (src/ArgHandler.cpp:98-100) | 0 | `ModelData::sc_yrs` (src/ModelData.cpp:148) | src/TEM.cpp:871, src/TEM.cpp:916 |

All five are integers with a default of 0. With no stage option, every stage block is skipped; `advance_model()` still constructs the `Runner` and returns, and the pixel is recorded as a success.

## 4. The loop body and the run mask

For a cell whose mask value is zero, the program logs "Skipping cell" at severity `monitor` and writes `STATUS_MASKED` to `run_status` (src/TEM.cpp:519-522).

For a cell whose mask value is non-zero the body is a `try` block (src/TEM.cpp:481-493):

1. Record the cell start time.
2. Call `advance_model()` with the row, the column, the `ModelData`, the calibration flag and the five restart file names (src/TEM.cpp:485).
3. Record the cell end time.
4. Print `cell <row>, <col> complete.` to standard output (src/TEM.cpp:490).
5. Write `STATUS_SUCCESS` to `run_status` and the elapsed seconds to `total_runtime` (src/TEM.cpp:491-492).

Two `catch` clauses follow. The first catches `temutil::CellTimeExceeded`, logs a warning and writes `STATUS_TIMEOUT` (src/TEM.cpp:495-500). The second catches any other `std::exception`, logs a warning, appends one line to `fail_log.txt` in the output directory and writes `STATUS_FAIL` (src/TEM.cpp:502-516). The appended line has the form `EXCEPTION!! At pixel at (row, col): (<row>, <col>) <what>` (src/TEM.cpp:510). Both handlers carry the question "what if this throws??" beside the status write (src/TEM.cpp:498, src/TEM.cpp:514), and the failure handler asks whether the file append is thread safe (src/TEM.cpp:506-507).

The run mask is read by `temutil::read_run_mask()`: it opens the file, takes the lengths of dimensions `Y` and `X`, and reads variable `run` one row at a time as integers (src/TEMUtilityFunctions.cpp:263-319). The same function is called a second time by the output estimator to count active cells (src/OutputEstimate.cpp:32-47).

## 5. The run-status file

### 5.1 Structure

`create_empty_run_status_file()` creates `run_status.nc` with `NC_CLOBBER` (src/TEM.cpp:991), or as a parallel NetCDF-4 file in an MPI build (src/TEM.cpp:984). It defines:

| Item | Definition | Line |
|---|---|---|
| Dimension `Y` | Number of rows of the run mask | src/TEM.cpp:1000 |
| Dimension `X` | Number of columns of the run mask | src/TEM.cpp:1001 |
| Variable `run_status(Y, X)` | `NC_INT`, `_FillValue` -9999 | src/TEM.cpp:1016-1017 |
| Attributes of `run_status` | `success` = 100, `masked` = 0, `timeout` = -5, `fail` = -100 | src/TEM.cpp:1018-1021 |
| Variable `total_runtime(Y, X)` | `NC_INT`, `_FillValue` -9999, `units` = `seconds` | src/TEM.cpp:1024-1027 |
| Global attribute `Git_SHA` | The build's version string | src/TEM.cpp:1030 |

The four attribute values come from the constants in `include/errorcode.h` (include/errorcode.h:17-20), so the file documents its own codes.

### 5.2 Writing one value

`write_status_info(fname, varname, row, col, statusCode)` opens the file for writing, looks up the variable by name, writes one integer at `(row, col)` with `nc_put_var1_int`, and closes the file (src/TEM.cpp:1083-1091). It is used for both variables: the run time is passed through the same integer parameter, so the `difftime` result is truncated to whole seconds (src/TEM.cpp:492, src/TEM.cpp:1046). The file is opened and closed once per value written. In an MPI build the file is opened with `nc_open_par` on `MPI_COMM_SELF` and the variable set to independent access (src/TEM.cpp:1068-1071).

### 5.3 The codes and what triggers each

| Code | Meaning | Trigger | `total_runtime` written? |
|---|---|---|---|
| 100 | Success | `advance_model()` returned normally (src/TEM.cpp:491) | Yes (src/TEM.cpp:492) |
| 0 | Masked | Mask value is zero (src/TEM.cpp:521) | No |
| -5 | Timeout | `CellTimeExceeded` thrown from the month loop (src/Runner.cpp:109) | No |
| -100 | Fail | Any other exception derived from `std::exception` (src/TEM.cpp:502) | No |
| -9999 | Never written | The fill value remains | No |

"Success" means only that no exception reached `main()`. It says nothing about whether the result is scientifically sound, and a pixel run with all stage lengths at zero is also a success.

### 5.4 The timeout

The limit is `model_settings.cell_timelimit` in the configuration file, in seconds, where 0 means no limit (config/config.js:126, src/ModelData.cpp:118). After every month of every stage, if the limit is above zero, `run_years()` compares the wall-clock seconds since the cell's start time with the limit and throws `temutil::CellTimeExceeded` if the limit is exceeded (src/Runner.cpp:105-111). The cell's start time is reset in the `Runner` constructor; the comment there explains that the value copied from `main()` is the program start time and would otherwise make every cell's elapsed time count from program start (src/Runner.cpp:26-30). The limit therefore applies to the whole pixel across all its stages, and it is only tested at month boundaries: a single month that never finishes is not interrupted.

`CellTimeExceeded` is an empty class derived from `TEMException`, itself derived from `std::exception` (include/TEMUtilityFunctions.h:36, include/TEMUtilityFunctions.h:45). Its `catch` clause comes first, which is why a timeout is not recorded as a failure.

### 5.5 What is not recorded per pixel

Some error paths do not throw and therefore never reach the handlers. They end the whole program, leaving the fill value in every cell not yet finished:

- the `assert` statements on `restart_from` (src/TEM.cpp:182-189, src/TEM.cpp:641, src/TEM.cpp:688);
- a baseline year outside the range of the climate file, or a baseline end before its start, which call `exit(EXIT_FAILURE)` while the pixel's climate is being built (src/Climate.cpp:489-505);
- the `assert` statements in the climate averaging and interpolation code (src/Climate.cpp:532-533, src/Climate.cpp:575-576);
- a floating-point trap when `--fpe` is on.

## 6. Calibration mode hooks in the stage flow

When `--cal-mode` is given, the `Runner` constructor creates a `CalController` (src/Runner.cpp:34-36), and every stage block calls `handle_stage_start()` before and `handle_stage_end("<code>")` after the stage (for example src/TEM.cpp:691-693 and src/TEM.cpp:745-747). At the end of a stage the controller archives or tars the JSON files if those options are on, and pauses for user input if `inter_stage_pause` is on (src/CalController.cpp:190-206). Inside the year loop, in calibration mode only, the daily drivers are written out, pre-configured directives for that year and stage are run, and pending signals are checked (src/Runner.cpp:80-92).

## 7. Things to keep in mind when driving the model from outside

- The exit code of the program does not tell whether pixels succeeded. Read `run_status.nc`.
- A pixel that fails leaves whatever it had already written in the output files; the handlers do not clean up.
- A stage's NetCDF output exists only if both its year count is above zero and its `output_nc_<stage>` switch is on (src/TEM.cpp:351-365). The shipped configuration has the equilibrium and spin-up switches off (config/config.js:27-28).
- The stage order is fixed in the code. There is no way to run, for example, the transient stage before the spin-up stage in one invocation.
