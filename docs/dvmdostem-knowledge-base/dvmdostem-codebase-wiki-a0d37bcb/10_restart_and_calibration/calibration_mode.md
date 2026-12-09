**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** The model's own calibration mode (`--cal-mode`): the `CalController`, its pause points and commands, the calibration directives file, and the calibration JSON files (yearly, monthly, daily drivers) with the options that control where and how they are written
**Last verified:** 2026-11-19

# The model's calibration mode

## Summary

`--cal-mode` (short form `-c`) switches on an interactive and scripted control layer inside the model, plus a second stream of output in JSON. It does three things:

1. **It creates a `CalController`** for the pixel being run (`src/Runner.cpp:34-36`), which can pause the run, change module switches while it runs, reload the calibrated parameters from disk without restarting, and stop the run at a given year.
2. **It reads a directives file**, `config/calibration_directives.txt`, that schedules those same commands at given simulation years (`src/CalController.cpp:102-103`).
3. **It writes one JSON file per simulated year, one per simulated month, and a text file of daily driving data per year**, into a directory tree outside the output directory (`src/Runner.cpp:80-82`, `:130-132`, `:155-162`).

**Calibration mode does not calibrate anything.** There is no objective function, no comparison with targets, and no parameter search in `src/CalController.cpp` or in the JSON routines of `src/Runner.cpp`. The mode exposes the model's state for a person or an external program to judge, and lets parameters and switches be changed during a run. The comparison with targets is done outside the model, by the developers' Python tools.

## Switching it on

| Item | Detail | Cited at |
|---|---|---|
| Option | `--cal-mode`, short `-c`, a boolean switch | `src/ArgHandler.cpp:16` |
| Where it takes effect | passed from `main` into `advance_model(..., args->get_cal_mode(), ...)` and from there into the `Runner` constructor | `src/TEM.cpp:485`, `:615` |
| What the constructor does | `calcontroller_ptr.reset(new CalController(&this->cohort))`, then clears and recreates the JSON directories | `src/Runner.cpp:34-36` |
| Without the option | `calcontroller_ptr` stays null and every calibration-mode branch is skipped | `src/Runner.cpp:80`, `:130`, `:155`; `src/TEM.cpp:644`, `:676` |
| Output volume estimate | calibration mode adds the JSON volume to the estimate checked against `--max-output-volume` | `src/OutputEstimate.cpp:56-75`; `src/TEM.cpp:385` |

The help text of the option says the program "will be forced to run a single site and with '--loop-order=space-major'" (`src/ArgHandler.cpp:17-18`). **No code enforcing either was found**: the only uses of `get_cal_mode()` in `src` are the two calls above (`src/TEM.cpp:385`, `:485`), and neither restricts the run mask or the loop order. What is true in the code is that a `CalController`, with its own JSON directories, is constructed for every pixel run, and that its constructor empties those directories (`src/CalController.cpp:105-107`). A multi-pixel run in calibration mode therefore keeps only the last pixel's JSON files. Run one pixel.

Two option combinations are checked (`src/ArgHandler.cpp:164-171`):

- `--pid-tag` without `--cal-mode` is fatal: the program logs "If you have specified a PID tag, you must also specify --cal-mode!" and exits with status `-1`.
- `--inter-stage-pause` without `--cal-mode` only logs a warning that it "is not effective".

## The CalController

Declared in `include/CalController.h:39-121`, implemented in `src/CalController.cpp` (741 lines). It holds a pointer to the `Cohort` being run (`include/CalController.h:77`) and acts on the model through it: on the cohort's `ModelData` for module switches, and on the cohort's `CohortLookup` for parameters.

What the constructor does, in order (`src/CalController.cpp:27-114`):

| Step | Detail | Cited at |
|---|---|---|
| Register signals | `SIGINT` and `SIGTERM` are attached to a Boost.Asio signal set | `src/CalController.cpp:29` |
| Build the command table | a map from command string to description and handler | `src/CalController.cpp:31-95` |
| Arm the signal handler | an asynchronous wait that calls `pause_handler` | `src/CalController.cpp:98-100` |
| Load the directives | `load_directives_from_file("config/calibration_directives.txt")` | `src/CalController.cpp:102-103` |
| Set the JSON paths | `set_caljson_storage_paths()` | `src/CalController.cpp:105` |
| Empty the JSON tree | delete and recreate `yearly`, `monthly`, `daily`; delete any archived stage folders | `src/CalController.cpp:106-107` |

The directives file path is the literal string `"config/calibration_directives.txt"`, **relative to the directory the model is started from**; it is not a configuration key and not a command-line option.

## The pause points

The run can stop and wait at the terminal in four ways. In all of them the model enters `control_loop()`, which prints the short menu and reads commands with `readline` at the prompt `Enter command> ` until the command `c` is given (`src/CalController.cpp:299-327`).

| Pause point | When | How it is triggered | Cited at |
|---|---|---|---|
| Signal | at the start of the next simulated year after the signal arrives | `SIGINT` (Ctrl-C) or `SIGTERM`. The signal is queued; `check_for_signals()` polls the queue once per year, before the month loop | `src/CalController.cpp:29`, `:402-409`, `:581-596`; `src/Runner.cpp:87-90` |
| `pauseat` year | at the start of the year whose index equals the `pauseat` value | a `"pauseat"` entry in the directives, or the interactive command `pauseat <year>` | `src/CalController.cpp:263-270`, `:231-243` |
| End of stage | after each stage's restart file has been written | `--inter-stage-pause`, or `"inter_stage_pause": true` under `stage_settings` in the config | `src/CalController.cpp:200-204`; `src/ArgHandler.cpp:47`; `config/config.js:63`; `src/ModelData.cpp:40`, `:156-158` |
| (not used) `async_pause()` | | declared and defined, but its own comment says "Not sure how useful this actually is" | `src/CalController.cpp:411-425` |

Consequences of the signal design:

- **Ctrl-C does not stop the model in calibration mode. It pauses it**, at the next year boundary. To end the run, type `q` at the prompt.
- **`SIGTERM` is caught the same way.** A scheduler that ends a job with `SIGTERM` will cause the model to wait at a prompt at the next year boundary instead of exiting. A non-interactive run in calibration mode should end by reaching its last year or through a `quitat` directive.
- The pause is checked once per year (`src/Runner.cpp:80-92` is outside the month loop that starts at `src/Runner.cpp:96`), so a signal arriving in January takes effect the following January.

The end-of-stage pause is the last of three end-of-stage actions (`src/CalController.cpp:190-206`): archive JSON if `--archive-all-json`, tar JSON if `--tar-caljson`, then pause if inter-stage pause is on. It is called after the stage's restart file is written (for the equilibrium stage, write at `src/TEM.cpp:739` and `handle_stage_end("eq")` at `src/TEM.cpp:745-746`).

## The commands

The same command set serves the interactive prompt and the directives file: both go through `operate_on_directive_str()` (`src/CalController.cpp:323`, `:282`). The full table is built in the constructor (`src/CalController.cpp:31-95`).

| Command | Argument | Description string in the source | What the handler does | Cited at |
|---|---|---|---|---|
| `q` | | "quit the calibrator" | `exit(-1)` | `src/CalController.cpp:32-33`, `:627-631` |
| `c` | | "continue simulation" | leaves the control loop; the handler itself is empty | `:34-37`, `:317-321`, `:599-603` |
| `r` | | "reload calparbgc file" | rereads `cmt_calparbgc.txt` and pushes the values into the running model | `:38-41`, `:612-625` |
| `reload all` | | "reload all cmt files" | calls `chtlu.init()` | `:42-45`, `:605-610` |
| `h` | | "show short menu" | prints `q`, `c`, `r`, `h`, `help` | `:46-48`, `:648-667` |
| `help` | | "show full menu" | prints every command with its description | `:49-51`, `:669-684` |
| `print calparbgc` | | "prints out the calparbgc parameters" | prints `chtlu.calparbgc2str()` | `:53-55`, `:634-639` |
| `print module settings` | | "print module settings (on/off)" | prints `md->describe_module_settings()` | `:56-58`, `:641-646` |
| `print directives` | | "show data from the run_configuration data structure" | prints the loaded directives as JSON | `:60-62`, `:209-213` |
| `quitat` | year | "quits and exits at simulation year specified" | stores the year under `"quitat"` | `:64-66`, `:216-228` |
| `pauseat` | year | "pauses at simulation year specified" | stores the year under `"pauseat"` | `:67-69`, `:231-243` |
| `env` | `on` or `off` | "changes env module state" | `ModelData::set_envmodule` | `:71-73`, `:711-713` |
| `bgc` | `on` or `off` | "changes bgc module state" | `ModelData::set_bgcmodule` | `:74-76`, `:715-717` |
| `avln` | `on` or `off` | "changes available Nitrogen setting" | `ModelData::set_avlnflg` | `:77-79`, `:719-721` |
| `dsb` | `on` or `off` | "changes dsb module state" | `ModelData::set_dsbmodule` | `:80-82`, `:723-725` |
| `dsl` | `on` or `off` | "changes dsl module state" | `ModelData::set_dslmodule` | `:83-85`, `:727-729` |
| `dynlai` | `on` or `off` | "changes dynamic lai module state" | `ModelData::set_dynamic_lai_module` | `:86-88`, `:731-733` |
| `nfeed` | `on` or `off` | "changes nitrogen feedback setting" | `ModelData::set_nfeed` | `:89-91`, `:735-737` |
| `baseline` | `on` or `off` | "changes baseline setting" | `ModelData::set_baseline` | `:92-94`, `:739-741` |

Notes on the command names, since they differ from the configuration keys:

- **The command for the available-nitrogen flag is `avln`; the config key is `avlnflg`** (`config/config.js:79`). **The command for dynamic LAI is `dynlai`; the config key is `dyn_lai`** (`config/config.js:83`). The other six names are the same in both places.
- The argument of a module command must be exactly `on` or `off`. Anything else makes `temutil::onoffstr2bool` throw (`src/TEMUtilityFunctions.cpp:203-211`); the wrapper catches the exception and logs a warning, and the setting is left unchanged (`src/CalController.cpp:695-709`).
- A year that is not an integer is rejected with a warning (`src/CalController.cpp:224-227`, `:239-242`).

### How a command line is parsed

`operate_on_directive_str()` first tries the whole line as a command with no argument, which is how the multi-word commands `reload all`, `print calparbgc`, `print module settings` and `print directives` are matched (`src/CalController.cpp:339-342`). Otherwise it splits the line into tokens, and for a token that is a known command it collects the remaining tokens as parameters and calls the handler with **the first parameter only**; the log line says "Only using 1st parameter. Others are ignored for the time being" (`src/CalController.cpp:348-387`).

### What a module command changes, and for how long

The eight module commands call setters on the `ModelData` the cohort points to (`src/CalController.cpp:700`). The cohort consults those flags every month: `md->get_envmodule()` (`src/Cohort.cpp:377`), `md->get_dslmodule()` (`:393`), `md->get_bgcmodule()` (`:395`), `md->get_dsbmodule()` (`:403`), `md->get_nfeed()` for each plant functional type (`:719`) and for the soil with `md->get_avlnflg()` and `md->get_baseline()` (`:742-743`). A command therefore takes effect from the next month computed.

**A module command lasts only to the end of the current stage.** At the start of every stage `advance_model` sets all eight flags again from the per-stage settings of the configuration (for the equilibrium stage, `src/TEM.cpp:695-702`; for spin-up, `src/TEM.cpp:760-767`).

### What `r` reloads

`reload_calparbgc_file()` (`src/CalController.cpp:612-625`):

1. takes the parameter directory already in use, `chtlu.dir`;
2. calls `chtlu.assignBgcCalpar(config_dir)`, which rereads the community type's block of `cmt_calparbgc.txt` (`src/CohortLookup.cpp:157`);
3. calls `vegbgc[i].initializeParameter()` for each of the ten plant functional types and `soilbgc.initializeParameter()`, which copy the reread values into the working `calpar` structures (for example `calpar.cmax = chtlu->cmax[ipft]`, `src/Vegetation_Bgc.cpp:97`; `calpar.micbnup = chtlu->micbnup`, `src/Soil_Bgc.cpp:385`).

**This is the mechanism of manual calibration**: pause the run, edit `cmt_calparbgc.txt` in a text editor, type `r`, type `c`, and watch the JSON output respond, without restarting from year zero. The state (pools) is not reset; only the parameters change. `r` reloads **only** the file `cmt_calparbgc.txt`. `reload all` calls `chtlu.init()` (`src/CohortLookup.cpp:42`) and, unlike `r`, is not followed by calls that copy the reread values into the vegetation and soil working structures (`src/CalController.cpp:605-610`).

## The calibration directives file

`config/calibration_directives.txt` is a JSON file with comments, parsed by the same routine as the main configuration (`temutil::parse_control_file`, `src/CalController.cpp:170`). Only the object under the key `"calibration_autorun_settings"` is used (`src/CalController.cpp:175`). If the file does not exist, a warning is logged and the directives are empty (`src/CalController.cpp:162-165`).

**As shipped, the file contains no active directive.** Its whole content is 14 lines: a header comment saying "By default all the directives are commented out and are simply provided as examples" (`config/calibration_directives.txt:1-4`), and an object whose two example lines are commented out (`config/calibration_directives.txt:6-13`):

```
"calibration_autorun_settings": {
  // Examples:
  //"quitat": 1500,
  //"530": ["dsl on", "nfeed on", "dsb on"],
}
```

### Keys

| Key | Value | Effect | Cited at |
|---|---|---|---|
| `"quitat"` | integer year | when the year index equals it: log "QUITTING because ..." and `exit(0)` | `src/CalController.cpp:255-262` |
| `"pauseat"` | integer year | when the year index equals it: enter the control loop | `src/CalController.cpp:263-270` |
| `"<year>"`, a year written as a string, for example `"530"` | array of command strings | when the year index equals it: run each string through `operate_on_directive_str()` | `src/CalController.cpp:275-285` |

`"pauseat"` is not among the examples in the shipped file; it is handled by the code and can also be set interactively. Any of the commands of the table above can appear in the array; the examples use the module commands (`"dsl on"`, `"nfeed on"`, `"dsb on"`), which is the documented use: switching modules on at a given year of a long run. The comment in the source gives a fuller example with two year keys, `"488"` and `"1000"` (`src/CalController.cpp:148-155`).

### When directives are evaluated

`run_config(iy, stage)` is called **once per simulated year, at the start of the year, before the month loop** (`src/Runner.cpp:84-85`). It walks every key of the directives and compares it with `iy` (`src/CalController.cpp:248-289`).

Four properties follow from the code, and each can surprise:

1. **The year is the year index within the current stage, not a calendar year and not a cumulative count.** `iy` is the loop variable of `run_years(start_year, end_year, stage)` (`src/Runner.cpp:59`), and every stage is run from zero (`src/TEM.cpp:661`, `:729`, `:795`, `:853`, `:916`). A directive at `"530"` fires in year 530 of the equilibrium stage, and again in year 530 of any later stage that is at least that long.
2. **Year-keyed command lists are ignored in the pre-run stage**: the code tests `stage.compare("pre-run") == 0` and skips them (`src/CalController.cpp:271-273`). `"quitat"` and `"pauseat"` are tested before that check and are **not** skipped in the pre-run (`src/CalController.cpp:255-270`). So `"quitat": 100` with 100 or more pre-run years ends the run during the pre-run.
3. **`quitat` exits the process at the start of that year, with status 0, without finishing the stage.** The stage's restart file is not written, `handle_stage_end` is not called (so no `--tar-caljson` archive is made for that stage), and the JSON files written so far stay in the calibration tree. The last complete year written is the one before the `quitat` year.
4. **A module switched by a directive is reset at the next stage start**, as described above.

## The calibration JSON files

### Where they are written

The tree is built by `set_caljson_storage_paths()` (`src/CalController.cpp:126-144`):

```
<caldata_tree_loc>/dvmdostem/calibration/            without --pid-tag
<caldata_tree_loc>/dvmdostem-<tag>/calibration/      with    --pid-tag <tag>
    yearly/     00000.json, 00001.json, ...
    monthly/    0000000.json, 0000001.json, ...
    daily/      year_00000_daily_drivers.text, ...
```

| Control | Kind | Default | Effect | Cited at |
|---|---|---|---|---|
| `caldata_tree_loc` | config key, in the block `"calibration-IO"` | `"/tmp"` | the root under which the tree is created | `config/config.js:52`; `src/ModelData.cpp:116`; `src/CalController.cpp:128` |
| `--pid-tag <tag>`, short `-u` | command-line option | empty string | names the top folder `dvmdostem-<tag>` instead of `dvmdostem`, so that several model instances can run at once without overwriting each other's files | `src/ArgHandler.cpp:74-80`; `src/ModelData.cpp:149`; `src/CalController.cpp:129-133` |
| `output_monthly` | config key, in the block `"IO"` | `1` | monthly JSON files are written only when this is nonzero | `config/config.js:26`; `src/Runner.cpp:127-137` |
| `--last-n-json <N>` | command-line option | `-1` | write the **yearly** JSON only for the last `N` years of each stage; `-1` means every year | `src/ArgHandler.cpp:51-58`; `src/Runner.cpp:155-162` |
| `--tar-caljson` | command-line switch | off | at the end of each stage, tar the calibration tree into the output directory | `src/ArgHandler.cpp:60-65`; `src/CalController.cpp:196-198`, `:491-505` |
| `--archive-all-json` | command-line switch, deprecated | off | at the end of each stage, copy the three folders into a folder named for the stage inside the tree | `src/ArgHandler.cpp:67-72`; `src/CalController.cpp:192-194`, `:514-577` |

**The JSON files are not in the run's output directory.** By default they are under `/tmp`; the comment in the shipped config explains that the operating system then cleans them up, "as the output can be voluminous" (`config/config.js:54-60`). On a system where writing to the system temporary directory is not allowed, `caldata_tree_loc` must be set to another path before a calibration-mode run.

**The configuration key for the tag is not connected to the code.** The shipped config has `"unique_pid_tag": ""` (`config/config.js:51`), while the code reads the key `"pid_tag"` from the same block (`src/ModelData.cpp:115`), a key the shipped file does not contain. Whatever is read is then overwritten by the command-line value, whose default is the empty string (`src/ModelData.cpp:149`; `src/ArgHandler.cpp:74-75`). **The tag can only be set with `--pid-tag`.**

### Lifetime of the files

- **At construction** the three folders are deleted and recreated, and any archived stage folders (`pr`, `eq`, `sp`, `tr`, `sc`) are deleted (`src/CalController.cpp:106-107`, `:440-489`). The `Runner` constructor then clears the three folders once more (`src/Runner.cpp:36`).
- **At the start of every stage** the three folders are deleted and recreated again (`handle_stage_start`, `src/CalController.cpp:182-185`; called at `src/TEM.cpp:644-645`, `:691-692`, `:756-757`, `:817-818`, `:875-876`).

So **at any moment the `yearly`, `monthly` and `daily` folders hold the current stage only**. To keep a stage's files, use `--tar-caljson` (or the deprecated copy), or read them before the next stage begins.

### `--tar-caljson`

At the end of a stage the model runs, through `system()`, the command `tar -czf <output_dir>/<stage>-data.tar.gz <base_dir>` (`src/CalController.cpp:496-501`), where `<stage>` is `pr`, `eq`, `sp`, `tr` or `sc` and `<base_dir>` is the whole calibration tree. The return value is logged and not checked (`src/CalController.cpp:503`). The archive is the one calibration-mode product that lands in the output directory.

### `--archive-all-json`

Marked "DEPRECATED! Prefer --tar-caljson" in the option's help (`src/ArgHandler.cpp:68`) and in the source (`src/CalController.cpp:508`). It copies `yearly`, `monthly` and `daily` into `<base_dir>/<stage>/` (`src/CalController.cpp:516-575`). Because `--tar-caljson` archives all of `<base_dir>`, using both makes each later stage's archive contain the copies of the earlier stages.

### `--last-n-json`

The logic is two independent tests (`src/Runner.cpp:155-162`):

```
if ( -1 == md.last_n_json_files ) { output_caljson_yearly(...); }
if ( year >= (endyr - md.last_n_json_files) ) { output_caljson_yearly(...); }
```

With the default `-1` the first test is true every year and the second, `year >= endyr + 1`, never is. With `N > 0` the files are written for years `endyr - N` to `endyr - 1`, that is the last `N` years of the stage, since `endyr` is the exclusive end of the year loop (`src/Runner.cpp:59`, `:116`). Three limits:

- **It applies to the yearly files only.** `monthly_output` has no such test (`src/Runner.cpp:125-137`), and the daily drivers file is written every year (`src/Runner.cpp:82`). To suppress monthly files set `output_monthly` to `0`.
- **It applies per stage.** Each stage with years writes its own last `N`.
- For an equilibrium stage with the disturbance module on, `endyr` is the year count adjusted to the fire return interval, not the `--eq-yrs` value (`src/TEM.cpp:706-729`).

The option's help text gives its purpose: an external optimizer that "only looks at the last year", with `N` configurable "in case we need to do some averaging over the last few years" (`src/ArgHandler.cpp:53-58`).

### File names

| File | Name pattern | Cited at |
|---|---|---|
| yearly | the year index, five digits, zero padded: `00000.json` | `src/Runner.cpp:892-897` |
| monthly | `12 * year + month`, seven digits, zero padded: `0000000.json` | `src/Runner.cpp:633-638` |
| daily drivers | `year_<five digits>_daily_drivers.text` | `src/Runner.cpp:912-914` |

The year in a name is the year index within the stage, so numbering starts again at zero in every stage. The stage is recorded inside each file, under the key `Runstage`.

## What the yearly JSON holds

Written by `Runner::output_caljson_yearly(year, stage, path)` (`src/Runner.cpp:648-903`), called at the end of each year after the month loop (`src/Runner.cpp:116`, `:152-163`). Before writing, it runs two consistency checks over compartments and plant types and logs any failure as "YEARLY CHECKSUM ERRORS" (`src/Runner.cpp:650-664`); the file is written regardless.

Values come from the yearly accumulators of the model (members prefixed `y_`). Units are not written in the file and are not stated in this routine.

| Group | Keys | Model source | Cited at |
|---|---|---|---|
| Identification | `Runstage`, `Year`, `CMT`, `Lat`, `Lon` | the stage string, the year index, `chtlu.cmtcode`, cohort coordinates | `src/Runner.cpp:672-676` |
| Module switches | `Nfeed`, `AvlNFlag`, `Baseline`, `EnvModule`, `BgcModule`, `DynLaiModule`, `DslModule`, `DsbModule` | the cohort's `ModelData` getters | `:678-685` |
| Climate and water | `TAir`, `Snowfall`, `Rainfall`, `WaterTable`, `ActiveLayerDepth`, `CO2`, `VPD`, `EET`, `PET`, `PAR`, `PARAbsorb` | `edall->y_atms`, `y_a2l`, `y_sois`, `y_soid`, `y_atmd`, `y_l2a`, `y_a2v` | `:687-697` |
| Soil moisture and temperature by horizon | `VWCShlw`, `VWCDeep`, `VWCMineA`, `VWCMineB`, `VWCMineC`, `TShlw`, `TDeep`, `TMineA`, `TMineB`, `TMineC` | `edall->y_soid` | `:699-708` |
| Nitrogen, ecosystem totals | `NMobilAll`, `NResorbAll`, `StNitrogenUptakeAll`, `InNitrogenUptakeAll`, `AvailableNitrogenSum`, `OrganicNitrogenSum` | `bdall->y_v2v`, `y_soi2v`, `y_soid` | `:710-716` |
| Soil carbon by horizon | `CarbonShallow`, `CarbonDeep`, `CarbonMineralSum` (the sum of three mineral horizons) | `bdall->y_soid.shlwc`, `.deepc`, `.mineac + .minebc + .minecc` | `:717-721` |
| Dead pools | `StandingDeadC`, `StandingDeadN`, `WoodyDebrisC`, `WoodyDebrisN` | `bdall->y_vegs`, `y_sois` | `:723-726` |
| Litter fluxes | `MossDeathC`, `MossdeathNitrogen`, `D2WoodyDebrisC`, `D2WoodyDebrisN` | `bdall->y_v2soi` | `:728-731` |
| Soil nitrogen fluxes | `NExtract`, `NetNMin`, `NetNImmob`, `OrgNInput`, `AvlNInput`, `AvlNLost` | `bdall->y_soi2soi`, `y_a2soi`, `y_soi2l`; `NExtract` see below | `:733-742` |
| Heterotrophic respiration | `RHraw`, `RHsoma`, `RHsompr`, `RHsomcr`, `RH` | `bdall->y_soi2a` | `:743-747` |
| Ecosystem fluxes computed here | `RE` = `RH` + growth and maintenance respiration of all compartments of all plant types; `NEE` = sum of `gppall` over plant types minus `RE` | `bd[pft].y_v2a.rg`, `.rm`, `bd[pft].y_a2v.gppall` | `:749-768` |
| Fire, per month | `Fire.<00..11>.` `Burnthick`, `Veg2AirC`, `Veg2AirN`, `Veg2SoiAbvVegC`, `Veg2SoiBlwVegC`, `Veg2SoiAbvVegN`, `Veg2SoiBlwVegN`, `Veg2DeadC`, `Veg2DeadN`, `Soi2AirC`, `Soi2AirN`, `Air2SoiN` | `cohort.year_fd[im]` | `:773-788` |
| Fire, year totals | `Burnthick`, `BurnVeg2AirC`, `BurnVeg2AirN`, `BurnVeg2SoiAbvVegC`, `BurnVeg2SoiAbvVegN`, `BurnVeg2SoiBlwVegN`, `BurnVeg2SoiBlwVegC`, `BurnSoi2AirC`, `BurnSoi2AirN`, `BurnAir2SoilN`, `BurnAbvVeg2DeadC`, `BurnAbvVeg2DeadN` | sums of the monthly values | `:790-816` |
| Per plant functional type, under `PFT0` to `PFT9` | see the next table | `bd[pft]`, `ed[pft]` | `:822-884` |
| Litterfall totals | `LitterfallCsum`, `LitterfallNsum` | sums over plant types | `:881-887` |

Per plant functional type, each under the key `PFT<n>` for `n` from 0 to 9, all ten written whether or not the plant type exists in the community (`src/Runner.cpp:822`):

| Key | Shape | Model source | Cited at |
|---|---|---|---|
| `VegCarbon` | `Leaf`, `Stem`, `Root` | `y_vegs.c[I_leaf/I_stem/I_root]` | `src/Runner.cpp:827-829` |
| `VegStructuralNitrogen` | `Leaf`, `Stem`, `Root` | `y_vegs.strn[...]` | `:830-832` |
| `VegLabileNitrogen` | scalar | `y_vegs.labn` | `:833` |
| `NAll` | scalar | `y_vegs.nall`, "Sum of labn and strn" | `:835` |
| `StandingDeadC`, `StandingDeadN` | scalars | `y_vegs.deadc`, `.deadn` | `:836-837` |
| `NMobil`, `NResorb` | scalars | `y_v2v.nmobilall`, `.nresorball` | `:839-840` |
| `GPPAll` | scalar | `y_a2v.gppall` | `:842` |
| `GPP` | `Leaf`, `Stem`, `Root` | `y_a2v.gpp[...]` | `:843-845` |
| `NPPAll` | scalar | `y_a2v.nppall` | `:847` |
| `NPP` | `Leaf`, `Stem`, `Root` | `y_a2v.npp[...]` | `:848-850` |
| `GPPAllIgnoringNitrogen` | scalar | `y_a2v.ingppall` | `:852` |
| `NPPAllIgnoringNitrogen` | scalar | `y_a2v.innppall` | `:853` |
| `LitterfallCarbonAll` | scalar | `y_v2soi.ltrfalcall` | `:855` |
| `LitterfallCarbon` | `Leaf`, `Stem`, `Root` | `y_v2soi.ltrfalc[...]` | `:856-858` |
| `RespGrowth` | `Leaf`, `Stem`, `Root` | `y_v2a.rg[...]` | `:860-862` |
| `RespMaint` | `Leaf`, `Stem`, `Root` | `y_v2a.rm[...]` | `:864-866` |
| `LitterfallNitrogenPFT` | scalar | `y_v2soi.ltrfalnall` | `:868` |
| `LitterfallNitrogen` | `Leaf`, `Stem`, `Root` | `y_v2soi.ltrfaln[...]` | `:869-871` |
| `StNitrogenUptake`, `InNitrogenUptake`, `LabNitrogenUptake` | scalars | `y_soi2v.snuptakeall`, `.innuptake`, `.lnuptake` | `:873-875` |
| `TotNitrogenUptake` | scalar | `snuptakeall + lnuptake` | `:876` |
| `PARDown`, `PARAbsorb` | scalars | `ed[pft].y_a2v.pardown`, `.parabsorb` | `:878-879` |

**The yearly JSON contains every quantity named in the developers' targets file**, under the same key names: `GPPAllIgnoringNitrogen`, `NPPAllIgnoringNitrogen`, `NPPAll`, `VegCarbon`, `VegStructuralNitrogen`, `MossDeathC`, `CarbonShallow`, `CarbonDeep`, `CarbonMineralSum`, `OrganicNitrogenSum`, `AvailableNitrogenSum`. The exception is the target `Nuptake`, for which the JSON has four differently named uptake keys. The targets file is described on the page `calibration_targets_file.md`.

Three details of the yearly file that are easy to misread:

- **`NExtract` in the yearly file is summed from the monthly accumulator**, `m_soi2v.nextract[il]`, not a yearly one (`src/Runner.cpp:733-737`). The surrounding lines all use `y_` members, so this key is read from a different accumulator than its neighbours; treat it as a monthly quantity read at the end of the year, not as a verified annual total.
- **`RHwdeb` is in the monthly file and not in the yearly one** (`src/Runner.cpp:503` against `:743-747`).
- **The sign of `NEE`** as computed here is GPP minus ecosystem respiration (`src/Runner.cpp:768`), so a positive value is uptake by the ecosystem.

## What the monthly JSON holds

Written by `Runner::output_caljson_monthly(year, month, stage, path)` (`src/Runner.cpp:400-645`), called after each month's update (`src/Runner.cpp:99-101`, `:125-133`), only if `output_monthly` is nonzero.

It mirrors the yearly file, with the monthly accumulators (members prefixed `m_`) in place of the yearly ones. The differences:

| Difference | Monthly file | Cited at |
|---|---|---|
| Extra identification key | `Month`, 0 to 11 | `src/Runner.cpp:428` |
| `PAR` | from `edall->m_a2v.pardown`; the yearly file uses `y_a2l.par` | `:451` against `:696` |
| Extra respiration key | `RHwdeb` | `:503` |
| Extra scalar | `YearsSinceDisturb` | `:527` |
| Fire | the twelve burn keys hold that month's values from `year_fd[month]`, at the top level; there is no nested `Fire` object | `:528-539` |
| Extra soil pool sums | `RawCSum`, `SomaSum`, `SomcrSum`, `SomprSum` | `:540-543` |
| Extra per plant type key | `PFT<n>.MossDeathC` | `:609` |
| Extra totals | `PARAbsorbSum`, `PARDownSum`, `GPPSum`, `NPPSum` | `:625-628` |

All other keys are the same names as in the yearly tables above, read from the monthly members (`src/Runner.cpp:426-525`, `:554-623`). Pools in a monthly file are the pool at that month; fluxes are that month's flux.

## The daily drivers file

`Runner::output_debug_daily_drivers(iy, path)` writes, at the start of each year in calibration mode (`src/Runner.cpp:82`), a text file with eleven lines of the form `name = [comma separated daily values]`: `tair_d`, `nirr_d`, `vapo_d`, `prec_d`, `rain_d`, `snow_d`, `svp_d`, `vpd_d`, `girr_d`, `cld_d`, `par_d` (`src/Runner.cpp:905-938`). It is not JSON; the source notes that these files "are not exactly the same format/layout as the normal calibration json files" (`src/Runner.cpp:916-917`). No option switches it off in calibration mode.

## A working non-interactive invocation, read from the code

For an external program that wants the model's equilibrium state as JSON, the code supports this combination; each element is cited above:

- `--cal-mode`, with one pixel in the run mask;
- `caldata_tree_loc` set to a writable directory, and `--pid-tag <unique tag>` if several instances run at once;
- `--last-n-json N` to keep only the last `N` yearly files of each stage;
- `output_monthly` set to `0` in the config if monthly files are not needed;
- `--tar-caljson` to carry the files into the output directory, or reading `<caldata_tree_loc>/dvmdostem-<tag>/calibration/yearly/` directly after the run;
- no `--inter-stage-pause`, an empty directives object, and no `SIGINT` or `SIGTERM` sent to the process, so that nothing waits at a prompt.

The developers' own automated workflow does not use this path: its drivers switch on NetCDF output for the equilibrium stage and read that (`pyddt/src/pyddt/drivers/madstem.py:192`), as described on the page `developers_calibration_procedure.md`.

## Absent or unfinished features

- **`auto_run()`** only prints a line; it is declared and defined but performs no control (`src/CalController.cpp:291-293`).
- **`continue_simulation()`** has an empty body with the comment "not quite sure how to do this one?" (`src/CalController.cpp:599-603`); continuing works because the loop breaks on `c` before the handler is reached (`src/CalController.cpp:317-321`).
- **Argument validation** is declared incomplete by the program itself: "Argument validation/verification NOT fully implemented yet!" (`src/ArgHandler.cpp:160`).
- **The manual calibration tutorial is a stub**: it lists "cal mode", "calibration viewer", "targets" and "modifying parameters while model is running" as topics to be written (`docs_src/sphinx/source/examples_and_tutorials/manual_calibration.rst:22-27`). The viewer it refers to is `pyddt/src/pyddt/calibration/calibration-viewer.py`, which is outside this topic.
