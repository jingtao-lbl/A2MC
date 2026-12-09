**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** Every command-line option defined by `ArgHandler`: long name, short name, type, default, the code that consumes it, and the behaviour of the logging options.
**Last verified:** 2026-11-18

# Command-line options

All options are defined in one place, `ArgHandler::parse()` (src/ArgHandler.cpp:13-153), with the Boost program-options library. Each option is bound to a private member of `ArgHandler` (include/ArgHandler.h:20-48) and read through an inline getter (include/ArgHandler.h:57-82). The handler is a global object, `args`, created in `src/TEM.cpp` (src/TEM.cpp:138).

There are 21 options. No option is required. The header gives the developers' own recipe for adding one: add a member, add the flag and description, add a getter, add the consuming code in `TEM.cpp` (include/ArgHandler.h:9-14).

## 1. How options are parsed

`parse()` registers the options, parses `argc` and `argv` into a variables map and calls `notify`, which stores the values in the bound members (src/ArgHandler.cpp:148-151). Options declared with `bool_switch` take no value: present means true, absent means false. Options declared with `value<T>` take one value and have the default shown below.

A short name exists only where the option string contains a comma, for example `"pr-yrs,p"` (src/ArgHandler.cpp:82). Options without a comma, such as `"force-cmt"` (src/ArgHandler.cpp:24), have a long name only.

`parse()` contains no `try` block (src/ArgHandler.cpp:13-153), and neither does its call in `main()` (src/TEM.cpp:145). What happens on an unknown option or a malformed value is therefore whatever the Boost library does when its exception is not caught; the source has no message of its own for that case.

## 2. The options

### 2.1 Stage lengths

| Long name | Short | Type | Default | What it does | Defined at |
|---|---|---|---|---|---|
| `--pr-yrs` | `-p` | int | 0 | Number of pre-run years. | src/ArgHandler.cpp:82-84 |
| `--eq-yrs` | `-e` | int | 0 | Number of equilibrium years. | src/ArgHandler.cpp:86-88 |
| `--sp-yrs` | `-s` | int | 0 | Number of spin-up years. | src/ArgHandler.cpp:90-92 |
| `--tr-yrs` | `-t` | int | 0 | Number of transient years. | src/ArgHandler.cpp:94-96 |
| `--sc-yrs` | `-n` | int | 0 | Number of scenario years. | src/ArgHandler.cpp:98-100 |

The five values are copied into `ModelData` by `ModelData::update()` (src/ModelData.cpp:144-148). A stage runs only if its value is above zero (src/TEM.cpp:630, src/TEM.cpp:683, src/TEM.cpp:752, src/TEM.cpp:813, src/TEM.cpp:871). The same values, read straight from the handler, decide which empty restart files are created (src/TEM.cpp:322-341). When `IO.restart_from` is set in the configuration, `--pr-yrs` and `--eq-yrs` must be zero (src/TEM.cpp:185-189). The equilibrium length can be changed internally when the disturbance module is on; see [program_flow_and_run_stages.md](program_flow_and_run_stages.md).

The short name of the scenario option is `-n`, not `-s`; `-s` is spin-up.

### 2.2 Run control

| Long name | Short | Type | Default | What it does | Defined at |
|---|---|---|---|---|---|
| `--ctrl-file` | `-f` | string | `config/config.js` | Path of the configuration file. | src/ArgHandler.cpp:108-111 |
| `--loop-order` | `-o` | string | `space-major` | Which loop is outermost: space or time. Only `space-major` does anything. | src/ArgHandler.cpp:102-106 |
| `--force-cmt` | none | int | -1 | Run every pixel with this community type instead of the one in the vegetation map. | src/ArgHandler.cpp:24-32 |
| `--fpe` | `-x` | switch | false | Enable floating-point exception traps. | src/ArgHandler.cpp:128-130 |
| `--sha` | none | switch | false | Print the build's version string and exit. | src/ArgHandler.cpp:132-133 |
| `--help` | `-h` | switch | false | Print the option list and exit. | src/ArgHandler.cpp:135-137 |

**`--ctrl-file`.** The default path is relative, so with the default the program must be started from the directory that contains `config/`. The file is parsed in `main()` (src/TEM.cpp:165) and a second time in `ArgHandler::verify()`, where the result is not used (src/ArgHandler.cpp:162). The paths inside the configuration file are passed to the file-opening calls as written.

**`--loop-order`.** `main()` compares the string with `"space-major"` and runs the pixel loop (src/TEM.cpp:409). With `"time-major"` it logs "DO NOTHING. NOT IMPLEMENTED YET." (src/TEM.cpp:534-535). Any other string matches neither branch, and the program goes straight to the closing log lines (src/TEM.cpp:549). In an MPI build `MPI_Finalize` is called only inside the `space-major` branch (src/TEM.cpp:526).

**`--force-cmt`.** The help text: "Force the model to run with a particular CMT number. Without this flag, the model determines which CMT to use for a grid cell based on the input vegetation map (specified in the config file). ... If multiple grid cells are being run then all cells will be forced to the same vegetation type." (src/ArgHandler.cpp:26-31). The path through the code:

1. `ModelData` is constructed with `force_cmt` = -1 (src/ModelData.cpp:29).
2. `ModelData::update()` copies the command-line value only if it is zero or more (src/ModelData.cpp:161-163).
3. The `Cohort` constructor sets the pixel's community type to `force_cmt` if it is zero or more, and otherwise reads the vegetation map (src/Cohort.cpp:47-51).
4. The community type selects the parameter block: `CohortLookup` is built with the parameter directory and the community type converted to a string (src/Cohort.cpp:58).

`verify()` logs a warning "Forcing cmt number to N!" (src/ArgHandler.cpp:173-175) and contains a comment, not code, asking whether the value should be checked against the parameter files (src/ArgHandler.cpp:176). Two things follow. Community type 0 can be forced, because the test is `>= 0`. And the comment on the `ModelData` member, "used to override the veg map (calibration mode only)" (include/ModelData.h:38), does not match the code: nothing on this path tests calibration mode.

The vegetation file is still opened when `--force-cmt` is used: the output file builder copies the grid-mapping variable from it (src/ModelData.cpp:654-678).

**`--fpe`.** The help text says the program "will crash when NaN or Inf are generated" (src/ArgHandler.cpp:129-130). `main()` calls `enable_floating_point_exceptions()` when the switch is on (src/TEM.cpp:162). The function body is compiled only under the macros `BSD_FPE` or `GNU_FPE`; under `GNU_FPE` it calls `feenableexcept(FE_DIVBYZERO | FE_INVALID | FE_OVERFLOW)`, and under `BSD_FPE` it unmasks the invalid-operation exception only (src/TEM.cpp:126-134). In a build with neither macro the switch only prints a message (src/TEM.cpp:124).

**`--sha` and `--help`.** Both are tested immediately after parsing and return 0 before anything else happens (src/TEM.cpp:146-153). `--help` is tested first.

### 2.3 Output control

| Long name | Short | Type | Default | What it does | Defined at |
|---|---|---|---|---|---|
| `--max-output-volume` | none | string | `0.75 GB` | Cap on the estimated output volume; the program quits if the estimate is larger. `-1` disables the check. | src/ArgHandler.cpp:34-39 |
| `--no-output-cleanup` | none | switch | false | Do not delete the output directory at the start of the run. | src/ArgHandler.cpp:41-45 |

**`--max-output-volume`.** The value is a string made of a number and a unit. `main()` first compares it with the literal string `"-1"`; on a match the check is skipped (src/TEM.cpp:388-389). Otherwise `OutputEstimate::hsize2bytes()` converts it (src/TEM.cpp:392-393):

1. Leading and trailing whitespace is trimmed (src/OutputEstimate.cpp:254).
2. The last two characters are taken as the unit and the rest as the number (src/OutputEstimate.cpp:257-258).
3. The unit must be one of `B`, `kB`, `MB`, `GB`, `TB`, `PB`, `EB`, `ZB`, `YB`; otherwise the program logs "INVALID UNIT SPECIFICATION!" and exits with code -1 (src/OutputEstimate.cpp:251, src/OutputEstimate.cpp:263-267).
4. The number is converted to a double; on failure the program exits with code -1 (src/OutputEstimate.cpp:270-275).
5. The number is multiplied by 1024 once for each unit that precedes the given one in the list (src/OutputEstimate.cpp:277-281).

So the default `0.75 GB` is $0.75 \times 1024^3$ bytes. Because the unit is always the last two characters, a bare `B` is only recognized if the character before it is part of a two-character match; the source does not handle a one-character unit separately (src/OutputEstimate.cpp:257).

After conversion, a negative size logs "Invalid size specification!" and exits with code -1 (src/TEM.cpp:395-398). If the estimate for all active cells exceeds the cap, the estimate table is logged at severity `fatal`, followed by "TOO MUCH OUTPUT SPECIFIED! ADJUST YOUR SETTINGS AND TRY AGAIN. Or run with '--max-output-volume=-1'", and the program exits with code -1 (src/TEM.cpp:400-406). How the estimate is computed is in [config_file_reference.md](config_file_reference.md). This check runs after the output directory has been deleted and recreated and after the empty output files have been created (src/TEM.cpp:260-365).

**`--no-output-cleanup`.** The help text gives the use case: running "under the control of an outside program such as PEcAn that makes assumptions about the presence of an output directory and may perform its own cleanup" (src/ArgHandler.cpp:42-45). In `main()`, if the output directory exists and either this switch is on or `IO.restart_from` is not empty, the directory is kept and a warning is logged: "WARNING!! Not cleaning up output directory! Old and potentially confusing files may be present from previous runs!!" (src/TEM.cpp:261-264). Otherwise the directory is removed with all its contents (src/TEM.cpp:266-267). In both cases `create_directories` is then called (src/TEM.cpp:271).

Keeping the directory does not keep every file in it. The empty restart file of each stage being run, the status file and the output files are created again, and the status and output files are created with `NC_CLOBBER`, which replaces an existing file of the same name (src/TEM.cpp:991, src/ModelData.cpp:469).

### 2.4 Calibration mode

| Long name | Short | Type | Default | What it does | Defined at |
|---|---|---|---|---|---|
| `--cal-mode` | `-c` | switch | false | Turn on calibration mode: JSON output and the interactive controller. | src/ArgHandler.cpp:16-22 |
| `--inter-stage-pause` | none | switch | false | In calibration mode, pause for user input at the end of each stage. | src/ArgHandler.cpp:47-49 |
| `--last-n-json` | none | int | -1 | Write the yearly JSON files only for the last N years of a stage; -1 writes all. | src/ArgHandler.cpp:51-58 |
| `--tar-caljson` | none | switch | false | Bundle the calibration JSON files into `<stage>-data.tar.gz` at the end of each stage, in the output directory. | src/ArgHandler.cpp:60-65 |
| `--archive-all-json` | none | switch | false | Deprecated in favour of `--tar-caljson`. Archive the JSON files of each stage into a directory named for the stage. | src/ArgHandler.cpp:67-72 |
| `--pid-tag` | `-u` | string | empty | Tag appended to the JSON directory name so that parallel runs do not overwrite each other. | src/ArgHandler.cpp:74-80 |

**`--cal-mode`.** The flag is passed from `main()` to `advance_model()` and on to the `Runner` constructor (src/TEM.cpp:485, src/TEM.cpp:615). There, if the flag is on, a `CalController` is created for the pixel and the JSON storage is cleared and created (src/Runner.cpp:34-36). All later calibration behaviour hangs on whether that pointer is set: the stage start and end hooks (for example src/TEM.cpp:644-646), the daily driver dump, the per-year directives and the signal check (src/Runner.cpp:80-92), and the monthly and yearly JSON writes (src/Runner.cpp:130-133, src/Runner.cpp:155-163). The flag is also passed to the output estimator, which adds the JSON volume only in calibration mode (src/TEM.cpp:385, src/OutputEstimate.cpp:56-74).

The help text says: "When this flag is present, the program will be forced to run a single site and with '--loop-order=space-major'" (src/ArgHandler.cpp:17-18). No code that restricts the run to one pixel or changes the loop order was found in `src/TEM.cpp` or `src/ArgHandler.cpp`. The pixel loop is the same with and without the flag (src/TEM.cpp:467-485).

The JSON files are written under the directory given by the configuration key `calibration-IO.caldata_tree_loc`, in a subdirectory `dvmdostem/calibration/`, or `dvmdostem-<tag>/calibration/` when a PID tag is set (src/CalController.cpp:126-134).

**`--inter-stage-pause`.** `ModelData` first takes the value of the configuration key `stage_settings.inter_stage_pause` (src/ModelData.cpp:40). `update()` then overrides it only if the command-line switch is on (src/ModelData.cpp:156-158), so the command line can turn the pause on but cannot turn off one that the configuration file turned on. `verify()` warns that the switch has no effect without `--cal-mode` (src/ArgHandler.cpp:169-171). The pause itself happens in `CalController::handle_stage_end()` (src/CalController.cpp:200-204).

**`--last-n-json`.** Copied into `ModelData::last_n_json_files` (src/ModelData.cpp:150). In `Runner::yearly_output()`, in calibration mode, the yearly JSON file is written if the value is -1, and also if the year index is at least the stage's end year minus the value (src/Runner.cpp:155-163). The help text explains the purpose: a parameter-estimation tool that "only looks at the last year" (src/ArgHandler.cpp:53-58).

**`--tar-caljson` and `--archive-all-json`.** Copied into `ModelData` (src/ModelData.cpp:151-152) and tested at the end of each stage (src/CalController.cpp:192-198). The estimator adds an archive term only when `--tar-caljson` is on (src/OutputEstimate.cpp:69-73).

**`--pid-tag`.** `verify()` ends the program with exit code -1 if a tag is given without `--cal-mode`: "Invalid argument combination!: If you have specified a PID tag, you must also specify --cal-mode!" (src/ArgHandler.cpp:164-167). `update()` copies the command-line value into `ModelData::pid_tag` unconditionally, including the empty default, so it replaces whatever the constructor read from the configuration file (src/ModelData.cpp:149, src/ModelData.cpp:115).

### 2.5 Logging

| Long name | Short | Type | Default | What it does | Defined at |
|---|---|---|---|---|---|
| `--log-level` | `-l` | string | `warn` | Lowest severity of message shown on the console. | src/ArgHandler.cpp:113-117 |
| `--log-scope` | none | string | `all` | Finest time scope whose messages are shown: `Y`, `M`, `D` or `all`. | src/ArgHandler.cpp:119-126 |

Both values are passed to `setup_logging()` at the start of `main()` (src/TEM.cpp:156).

## 3. The logging options in detail

### 3.1 Severity levels

The levels are an enumeration, in this order: `debug`, `info`, `warn`, `monitor`, `fatal`, `disabled` (include/TEMLogger.h:32-34). The filter passes a message when its severity is greater than or equal to the level given (src/TEMLogger.cpp:185). Consequences of the order:

| `--log-level` | Messages shown |
|---|---|
| `debug` | All |
| `info` | `info`, `warn`, `monitor`, `fatal` |
| `warn` (default) | `warn`, `monitor`, `fatal` |
| `monitor` | `monitor`, `fatal` |
| `fatal` | `fatal` only |
| `disabled` | None |

`monitor` ranks above `warn`. The source describes `monitor` as "A high-level progress message" and `fatal` as "The program cannot continue and will exit non zero" (src/TEMLogger.cpp:216-217). A message at severity `fatal` does not by itself stop the program; the code that logs it must also call `exit`, and not every such site does (for example src/TEM.cpp:354 and src/Climate.cpp:391 log at `fatal` and continue).

The help text lists five names, "debug, info, warn, monitor, fatal" (src/ArgHandler.cpp:116-117). The string-to-level map has six entries, including `disabled` (src/TEMLogger.cpp:20-25). When the level string contains `disabled`, the logging core is switched off altogether and "Logging disabled" is printed (src/TEMLogger.cpp:202-205).

A name that is not in the map makes the parser throw; `setup_logging()` catches it, prints that the value "is an invalid --log-level! Must be one of [debug, info, warn, monitor, fatal, disabled]" and exits with code -1 (src/TEMLogger.cpp:194-199, include/TEMLogger.h:46-51). The names are lower case and matched exactly.

### 3.2 Where the log goes and what a line looks like

There is one sink, the console stream `std::clog`, with the format `[<severity>] [<scope>] <message>` (src/TEMLogger.cpp:166-176). A timestamp and a process identifier exist in the format expression only as commented-out lines (src/TEMLogger.cpp:170-171). No log file is opened by the program; a caller that wants one must redirect the stream.

At the default level, `run_years()` logs one `warn` line per pixel per simulated year, `y: <row> x: <col> Year: <iy>` (src/Runner.cpp:61). This is the progress indicator a user sees at default verbosity.

### 3.3 Scopes and `--log-scope`

The code marks regions with named scopes. The stage blocks use `PRE-RUN`, `EQ`, `SP`, `TR` and `SC` (src/TEM.cpp:631, src/TEM.cpp:684, src/TEM.cpp:753, src/TEM.cpp:814, src/TEM.cpp:872). The time loops use `Y` for the year loop (src/Runner.cpp:58), `M` for the month loop (src/Runner.cpp:95) and `D` for the daily loop (src/Cohort.cpp:479). The scope stack of a message is printed in the second bracket of the log line.

The filter `filter_time_scope()` (src/TEMLogger.cpp:94-127) works on the time scopes only:

| `--log-scope` | Effect |
|---|---|
| `all` (default) | No scope filtering (src/TEMLogger.cpp:99). |
| `Y` | A message is dropped if any scope on its stack is `M` (src/TEMLogger.cpp:106-111). Since the daily loop is inside the month loop, this leaves yearly and unscoped messages. |
| `M` | A message is dropped if any scope on its stack is `D` (src/TEMLogger.cpp:112-117). |
| `D` | Nothing is dropped; the comment says this is the finest resolution (src/TEMLogger.cpp:118-121). |
| anything else | Nothing is dropped (src/TEMLogger.cpp:121-123). |

The severity filter and the scope filter are combined with a logical and (src/TEMLogger.cpp:185-191). Two other scope filter functions are defined in the file, `log_scope_filter_A` (src/TEMLogger.cpp:48) and `log_scope_filter_exclude_not_matching` (src/TEMLogger.cpp:132); `setup_logging()` does not install either of them.

### 3.4 Cost

Logging is not free. The `debug` and `info` statements inside the month loop build long strings, for example the layer report at the start of every month (src/Runner.cpp:97). The closing lines of `main()` print the total run time to standard output as well as to the log, with the comment "cout as well as log, since Atlas runs have logging disabled" (src/TEM.cpp:553-554), which shows that the developers run large jobs with `--log-level disabled`.

## 4. What `verify()` actually checks

`ArgHandler::verify()` (src/ArgHandler.cpp:158-179) does four things:

1. Logs a warning that validation is "NOT fully implemented yet" (src/ArgHandler.cpp:160). At the default log level this warning appears on every run.
2. Parses the configuration file and discards the result (src/ArgHandler.cpp:162).
3. Exits with code -1 if `--pid-tag` is set without `--cal-mode` (src/ArgHandler.cpp:164-167).
4. Warns if `--inter-stage-pause` is set without `--cal-mode` (src/ArgHandler.cpp:169-171), and warns when `--force-cmt` is zero or more (src/ArgHandler.cpp:173-175).

It does not check that stage lengths are non-negative, that `--loop-order` is one of the two documented values, or that `--force-cmt` names a community type present in the parameter files. A negative stage length makes the stage's `> 0` test false, so the stage is skipped.

## 5. Options and configuration keys that overlap

| Setting | Command line | Configuration key | Which wins |
|---|---|---|---|
| Transient and scenario years | `--tr-yrs`, `--sc-yrs` | `stage_settings.tr_yrs`, `stage_settings.sc_yrs` (src/ModelData.cpp:41-42) | Command line, always, including its default of 0 (src/ModelData.cpp:147-148) |
| Inter-stage pause | `--inter-stage-pause` | `stage_settings.inter_stage_pause` (src/ModelData.cpp:40) | True if either is true (src/ModelData.cpp:156-158) |
| PID tag | `--pid-tag` | `calibration-IO.pid_tag` (src/ModelData.cpp:115) | Command line, always, including its empty default (src/ModelData.cpp:149) |
| Output directory cleanup | `--no-output-cleanup` | `IO.restart_from` | The directory is kept if either the switch is on or `restart_from` is not empty (src/TEM.cpp:261) |

The comment in `main()` notes that the handling of the two sources could be unified some day but is not (src/TEM.cpp:194-198).

## 6. Example invocations and what the code does with them

These are worked from the code, not from running the program.

- `dvmdostem -p 100 -e 1000 -s 250 -t 115 -n 85`: all five stages run in order for every pixel with a non-zero mask value, using `config/config.js` in the current directory; console output shows `warn` and above.
- `dvmdostem -l monitor -p 100 -e 2000 --force-cmt 4 --max-output-volume -1`: pre-run and equilibrium only; every active pixel uses community type 4 regardless of the vegetation map (src/Cohort.cpp:47-48); the volume check is skipped (src/TEM.cpp:388); the per-year `warn` progress line is hidden because `monitor` ranks above `warn`.
- `dvmdostem --sha`: prints the version string and returns 0 without reading the configuration file (src/TEM.cpp:150-153).
- `dvmdostem -u 1234 -e 100`: exits with code -1 in `verify()` because a PID tag needs `--cal-mode` (src/ArgHandler.cpp:164-167).
