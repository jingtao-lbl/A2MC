**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** Every key of `config/config.js` that `ModelData` reads, the member it sets and where that member is used; the per-stage module switches and the code each one turns on or off; the per-stage output switches; what happens to the output directory at the start of a run; the output-volume estimate.
**Last verified:** 2026-11-19

# Configuration file reference

The run configuration is one JSON file with `//` comments, by default `config/config.js` (src/ArgHandler.cpp:108-111). It is parsed by `temutil::parse_control_file()` (src/TEMUtilityFunctions.cpp:234-259) and read into a `ModelData` object by the constructor `ModelData::ModelData(Json::Value controldata)` (src/ModelData.cpp:29-134). That constructor is the complete list of keys the model core reads at start-up: a key that does not appear in it is not read there. One other place parses a control file, `src/CalController.cpp:170`, which belongs to the calibration topic.

The file has five top-level blocks: `general`, `IO`, `calibration-IO`, `stage_settings` and `model_settings` (config/config.js:2, config/config.js:9, config/config.js:50, config/config.js:62, config/config.js:125). A sixth block, `output_switches`, exists only as commented-out text (config/config.js:136-142) and no code reads it.

## 1. How a key becomes a setting

Each key is read with an expression of the form `controldata["block"]["key"].asString()`, `.asInt()` or `.asBool()` and assigned to a public member (for example src/ModelData.cpp:91). The constructor does not test whether a key is present. What a missing key yields is decided by the JSON library, not by this source; the constructor has no default values of its own apart from `force_cmt`, which is initialized to -1 (src/ModelData.cpp:29).

After the constructor, `ModelData::update()` overlays values from the command line (src/ModelData.cpp:140-164). The members it overwrites are noted in the tables below.

Each pixel works on its own copy of the settings: `Runner` takes `ModelData` by value and stores a copy (src/Runner.cpp:19, src/Runner.cpp:25).

## 2. Block `general`

| Key | Type read | Member | Read at | Used at |
|---|---|---|---|---|
| `general.output_global_attributes.run_name` | string | `run_name` | src/ModelData.cpp:34 | Written as global attribute `run_name` of every output file (src/ModelData.cpp:475) |
| `general.output_global_attributes.description` | string | `run_description` | src/ModelData.cpp:35 | Written as global attribute `run_description` of every output file (src/ModelData.cpp:476) |

The shipped values are "Demo dvmdostem run" and "A basic test run. Data is not scientifically sound." (config/config.js:4-5).

## 3. Block `IO`

### 3.1 Input paths

| Key | Member | Read at | Opened by |
|---|---|---|---|
| `IO.parameter_dir` | `parameter_dir` | src/ModelData.cpp:91 | `CohortLookup` constructor call (src/Cohort.cpp:58) |
| `IO.hist_climate_file` | `hist_climate_file` | src/ModelData.cpp:92 | Latitude and longitude lookup (src/Cohort.cpp:40); `Climate` constructor (src/Cohort.cpp:70); time attributes and values of transient output files (src/ModelData.cpp:590, src/ModelData.cpp:721) |
| `IO.proj_climate_file` | `proj_climate_file` | src/ModelData.cpp:93 | Start of the scenario stage (src/TEM.cpp:909); time attributes and values of scenario output files (src/ModelData.cpp:612, src/ModelData.cpp:725) |
| `IO.veg_class_file` | `veg_class_file` | src/ModelData.cpp:94 | Community type of the pixel (src/Cohort.cpp:50); source of the grid-mapping variable copied into output files (src/ModelData.cpp:660) |
| `IO.fri_fire_file` | `fri_fire_file` | src/ModelData.cpp:95 | `WildFire` constructor (src/Cohort.cpp:84) |
| `IO.hist_exp_fire_file` | `hist_exp_fire_file` | src/ModelData.cpp:96 | `WildFire` constructor (src/Cohort.cpp:85) |
| `IO.proj_exp_fire_file` | `proj_exp_fire_file` | src/ModelData.cpp:97 | Start of the scenario stage (src/TEM.cpp:911) |
| `IO.topo_file` | `topo_file` | src/ModelData.cpp:98 | Slope, aspect and elevation (src/Cohort.cpp:53-55) |
| `IO.drainage_file` | `drainage_file` | src/ModelData.cpp:99 | Drainage class (src/Cohort.cpp:52) |
| `IO.soil_texture_file` | `soil_texture_file` | src/ModelData.cpp:100 | `MineralInfo` constructor (src/Cohort.cpp:78) |
| `IO.co2_file` | `co2_file` | src/ModelData.cpp:101 | `Climate` constructor (src/Cohort.cpp:70) |
| `IO.proj_co2_file` | `proj_co2_file` | src/ModelData.cpp:102 | Start of the scenario stage (src/TEM.cpp:910) |
| `IO.runmask_file` | `runmask_file` | src/ModelData.cpp:103 | `main()` (src/TEM.cpp:224) and the output estimator (src/OutputEstimate.cpp:32) |

The NetCDF variables read from each file are listed in [driving_data_and_inputs.md](driving_data_and_inputs.md).

A slash is appended to `parameter_dir` and to `output_dir` after reading, whether or not one is already there (src/ModelData.cpp:126-127). The shipped values already end in a slash (config/config.js:10, config/config.js:23), so the stored strings end in two.

### 3.2 Output and restart keys

| Key | Type read | Member | Read at | Used at |
|---|---|---|---|---|
| `IO.output_dir` | string | `output_dir` | src/ModelData.cpp:104 | Prefix of every file the run writes (src/TEM.cpp:231-236, src/ModelData.cpp:298) |
| `IO.restart_from` | string | `restart_from` | src/ModelData.cpp:105 | Restart checks (src/TEM.cpp:181-190); keeps the output directory (src/TEM.cpp:261); source of state for spin-up, transient and scenario (src/TEM.cpp:771-780, src/TEM.cpp:830-839, src/TEM.cpp:890-899) |
| `IO.output_spec_file` | string | `output_spec_file` | src/ModelData.cpp:106 | The table of output variables read when output files are created (src/ModelData.cpp:302) |
| `IO.output_monthly` | int, stored in a `bool` | `output_monthly` | src/ModelData.cpp:107, include/ModelData.h:85 | Gates the monthly calibration JSON only (src/Runner.cpp:127-133); a term of the JSON volume estimate (src/OutputEstimate.cpp:63) |
| `IO.output_nc_eq` | bool | `nc_eq` | src/ModelData.cpp:108 | Section 6 |
| `IO.output_nc_sp` | bool | `nc_sp` | src/ModelData.cpp:109 | Section 6 |
| `IO.output_nc_tr` | bool | `nc_tr` | src/ModelData.cpp:110 | Section 6 |
| `IO.output_nc_sc` | bool | `nc_sc` | src/ModelData.cpp:111 | Section 6 |
| `IO.output_interval` | int | `output_interval` | src/ModelData.cpp:112 | How many years are held before being written (src/Runner.cpp:1101-1128) |

The shipped file sets the four `output_nc_` keys with the integers 0 and 1 rather than `false` and `true` (config/config.js:27-30); they are read with `.asBool()`.

`IO.output_monthly` carries the comment "JSON specific" in the shipped file (config/config.js:26), and the code agrees: the comment in `Runner::monthly_output()` says "NetCDF output is not controlled by the monthly output flag in the config file" (src/Runner.cpp:139-140).

## 4. Block `calibration-IO`

| Key the code reads | Type | Member | Read at | Used at |
|---|---|---|---|---|
| `calibration-IO.pid_tag` | string | `pid_tag` | src/ModelData.cpp:115 | Name of the JSON directory (src/CalController.cpp:129-130) |
| `calibration-IO.caldata_tree_loc` | string | `caldata_tree_loc` | src/ModelData.cpp:116 | Root of the JSON directory tree (src/CalController.cpp:128) |

**Key name mismatch.** The shipped file contains `"unique_pid_tag": ""` (config/config.js:51). The code reads `pid_tag`. The shipped key is therefore not the one read. This has no practical effect, because `update()` then assigns the command-line value of `--pid-tag` to the same member unconditionally (src/ModelData.cpp:149); the PID tag can only be set from the command line.

The shipped `caldata_tree_loc` is `/tmp` (config/config.js:52). The comment in the file explains that the location is configurable so that separate running instances do not overwrite each other's JSON files (config/config.js:54-60).

## 5. Block `stage_settings`

### 5.1 Keys outside the per-stage blocks

| Key | Type | Member | Read at | Note |
|---|---|---|---|---|
| `stage_settings.inter_stage_pause` | bool | `inter_stage_pause` | src/ModelData.cpp:40 | Can be turned on, not off, by `--inter-stage-pause` (src/ModelData.cpp:156-158). Used at the end of each stage in calibration mode (src/CalController.cpp:200). |
| `stage_settings.tr_yrs` | int | `tr_yrs` | src/ModelData.cpp:41 | Commented out in the shipped file (config/config.js:117). Always overwritten by `--tr-yrs` (src/ModelData.cpp:147). |
| `stage_settings.sc_yrs` | int | `sc_yrs` | src/ModelData.cpp:42 | Commented out in the shipped file (config/config.js:118). Always overwritten by `--sc-yrs` (src/ModelData.cpp:148). |

The stage lengths are in effect command-line only. The file's own comment says as much: "maybe less confusing if these settings are only available from cmd line?" (config/config.js:116).

### 5.2 The per-stage module switches

Each of the five stage blocks (`pr`, `eq`, `sp`, `tr`, `sc`) has the same eight boolean keys. The constructor reads all forty into members named `<stage>_<switch>`:

| Key in each stage block | Member suffix | Read at (pr, eq, sp, tr, sc) |
|---|---|---|
| `env` | `_env` | src/ModelData.cpp:45, 54, 63, 72, 81 |
| `bgc` | `_bgc` | src/ModelData.cpp:46, 55, 64, 73, 82 |
| `nfeed` | `_nfeed` | src/ModelData.cpp:47, 56, 65, 74, 83 |
| `avlnflg` | `_avln` | src/ModelData.cpp:48, 57, 66, 75, 84 |
| `baseline` | `_baseline` | src/ModelData.cpp:49, 58, 67, 76, 85 |
| `dsb` | `_dsb` | src/ModelData.cpp:50, 59, 68, 77, 86 |
| `dsl` | `_dsl` | src/ModelData.cpp:51, 60, 69, 78, 87 |
| `dyn_lai` | `_dyn_lai` | src/ModelData.cpp:52, 61, 70, 79, 88 |

Note the one irregular name: the key is `avlnflg` but the member is `pr_avln`, `eq_avln` and so on (include/ModelData.h:53).

These forty members are storage only. The model's processes test eight private "active" flags (include/ModelData.h:155-170) through getters. At the start of each stage, `advance_model()` copies that stage's eight stored values into the active flags through the setters (pre-run src/TEM.cpp:649-656; equilibrium src/TEM.cpp:695-702; spin-up src/TEM.cpp:760-767; transient src/TEM.cpp:821-828; scenario src/TEM.cpp:879-886). Each setter logs the new value at severity `info` (for example src/ModelData.cpp:183-186).

### 5.3 Shipped values

| Switch | pr | eq | sp | tr | sc |
|---|---|---|---|---|---|
| `env` | true | true | true | true | true |
| `bgc` | false | true | true | true | true |
| `nfeed` | false | true | true | true | true |
| `avlnflg` | false | true | true | true | true |
| `baseline` | false | true | true | true | true |
| `dsb` | false | false | false | false | false |
| `dsl` | false | true | true | true | true |
| `dyn_lai` | false | true | true | true | true |

Source: config/config.js:65-114. In the shipped file the disturbance module is off in every stage, and the pre-run stage runs the environmental module alone.

### 5.4 What each switch turns on or off

The switches are tested once a month in `Cohort::updateMonthly()` (src/Cohort.cpp:363-420) and in the routines it calls.

**`env`: the environmental module.** Getter `get_envmodule()` (src/ModelData.cpp:176). When on, `updateMonthly_Env()` is called (src/Cohort.cpp:377-383); the log line there describes it as updating "water/thermal processes to get (bio)physical conditions" (src/Cohort.cpp:382). When off, that call is skipped for the month.

**`bgc`: the biogeochemistry module.** Getter `get_bgcmodule()` (src/ModelData.cpp:188). When on, `updateMonthly_Bgc()` is called "to get the C/N fluxes" (src/Cohort.cpp:395-398). When off, the vegetation and soil carbon and nitrogen integration is skipped. The three nitrogen switches below act inside this call, so they have no effect when `bgc` is off.

**`dyn_lai`: the dynamic leaf area module.** Getter `get_dynamic_lai_module()` (src/ModelData.cpp:200). The value is passed to `updateMonthly_DIMveg()` every month, whether or not it is on (src/Cohort.cpp:392). Inside, it is combined with a second setting, `model_settings.dynamic_lai` (section 7):

- switch on: `veg.update_LAI_from_vegc` takes the value of `md->dynamic_LAI` (src/Cohort.cpp:844-849);
- switch off: `veg.update_LAI_from_vegc` is false (src/Cohort.cpp:850-852).

`Vegetation::updateLai()` then uses that flag: when false, leaf area index is the static monthly parameter `chtlu->static_lai[currmind][ip]` (src/Vegetation.cpp:240-241); when true, it is specific leaf area times leaf carbon, `vegdimpar.sla[ip] * bd[ip]->m_vegs.c[I_leaf]` (src/Vegetation.cpp:243-244). Leaf area is computed from vegetation carbon only when both the stage switch and the model setting are on. The source comments on this double control: "it would be possible to have the module enabled, but the user has set the config file to use static LAI. Seems funky." (src/Cohort.cpp:845-848). The rest of `updateMonthly_DIMveg()` (phenology, cover, root fractions) runs regardless of the switch (src/Cohort.cpp:868-874).

**`dsl`: the dynamic soil layer module.** Getter `get_dslmodule()` (src/ModelData.cpp:212). The value is passed to `updateMonthly_DIMgrd()` every month (src/Cohort.cpp:393). The switch is tested together with the month: only when it is on and the month index is 0 does the routine recompute organic layer thickness from carbon content, `ground.updateOslThickness5Carbon(...)`, and then re-divide or combine layers (src/Cohort.cpp:887-895). The header describes the two states: with the module on "the thickness, number and type of layers change"; with it off "the C and N content will change, but the thickness and number of layers should not change" (include/ModelData.h:172-174).

**`dsb`: the disturbance module.** Getter `get_dsbmodule()` (src/ModelData.cpp:224). When on, `updateMonthly_Dsb()` is called (src/Cohort.cpp:403-405), which calls the fire routine `updateMonthly_Fir()` (src/Cohort.cpp:759); a flood routine is present only as a commented-out line (src/Cohort.cpp:761). The fire routine asks `fire.should_ignite(year, midx, stage)` and burns if it returns true (src/Cohort.cpp:778-785). The switch has a second effect outside the monthly update: when it is on for the equilibrium stage, the number of equilibrium years is adjusted to end two years before a fire (src/TEM.cpp:707-725; see [program_flow_and_run_stages.md](program_flow_and_run_stages.md)).

**`nfeed`: nitrogen feedback.** Getter `get_nfeed()` (src/ModelData.cpp:236). The header describes it: "when true, allows N uptake to be limited by soil conditions which then controls plant growth. Basically its a switch for soil-plant N process module." (include/ModelData.h:157-159). Each month it is handed to the vegetation model of every present plant functional type, `vegbgc[ip].prepareIntegration(md->get_nfeed())` (src/Cohort.cpp:719), and to the soil model (src/Cohort.cpp:742-743). It is then tested at many places in `src/Vegetation_Bgc.cpp` (for example src/Vegetation_Bgc.cpp:136, src/Vegetation_Bgc.cpp:299, src/Vegetation_Bgc.cpp:492) and `src/Soil_Bgc.cpp` (for example src/Soil_Bgc.cpp:167, where root nitrogen extraction is taken up, and src/Soil_Bgc.cpp:677, the soil nitrogen budget, commented "soil-plant N cycle switched on"). The whole soil nitrogen budget in `Soil_Bgc::deltan()` sits inside `if (this->nfeed == 1)` (src/Soil_Bgc.cpp:677-765), so `avlnflg` and `baseline` act only when `nfeed` is on.

**`avlnflg`: open inorganic nitrogen cycle.** Getter `get_avlnflg()` (src/ModelData.cpp:248). The header: "inorganic N in/out module - partial open N cycle" (include/ModelData.h:155). Passed to the soil model each month (src/Cohort.cpp:742). In `Soil_Bgc::deltan()`:

- on: the loss of available nitrogen is computed from drainage and surface runoff, each scaled by the parameter `bgcpar.fnloss`, and limited to what is available (src/Soil_Bgc.cpp:712-739);
- off: the loss is set by budget closure, `del_soi2l.avlnlost = bd->m_a2soi.avlninput - totnextract + totnetnmin` (src/Soil_Bgc.cpp:740-744).

**`baseline`: organic nitrogen adjustment.** Getter `get_baseline()` (src/ModelData.cpp:260). The header: "When true allowing ninput and nlost to be used for adjusting c/n of soil - partial open N cycle" (include/ModelData.h:161-162). Passed to the soil model each month (src/Cohort.cpp:743). In `Soil_Bgc::deltan()`:

- off: organic nitrogen loss is zero (src/Soil_Bgc.cpp:746-748);
- on: the organic nitrogen that the soil would hold at the parameter carbon to nitrogen ratio is computed, `orgneven = tsomcsum/bgcpar.nmincnsoil`, and the difference from the current organic nitrogen is added as input or removed as loss (src/Soil_Bgc.cpp:749-763). The comment states the effect: "This forces the C:N ratio in all the soil layers to be equal to the C:N ratio in the parameter file." (src/Soil_Bgc.cpp:758-759).

This switch named `baseline` is unrelated to the keys `baseline_start` and `baseline_end` of `model_settings`, which define the climate averaging window (section 7).

### 5.5 Summary of the switches

| Config key | Active flag | Getter | First test | Effect when off |
|---|---|---|---|---|
| `env` | `envmodule` | src/ModelData.cpp:176 | src/Cohort.cpp:377 | No water and thermal update that month |
| `bgc` | `bgcmodule` | src/ModelData.cpp:188 | src/Cohort.cpp:395 | No carbon and nitrogen update that month |
| `dyn_lai` | `dynamic_lai_module` | src/ModelData.cpp:200 | src/Cohort.cpp:844 | Leaf area from the static parameter |
| `dsl` | `dslmodule` | src/ModelData.cpp:212 | src/Cohort.cpp:887 | Organic layer thickness not recomputed |
| `dsb` | `dsbmodule` | src/ModelData.cpp:224 | src/Cohort.cpp:403, src/TEM.cpp:707 | No fire; no adjustment of equilibrium length |
| `nfeed` | `nfeed` | src/ModelData.cpp:236 | src/Cohort.cpp:719, src/Cohort.cpp:742 | No nitrogen limitation of plants; soil nitrogen budget skipped |
| `avlnflg` | `avlnflg` | src/ModelData.cpp:248 | src/Soil_Bgc.cpp:712 | Inorganic nitrogen loss set by budget closure |
| `baseline` | `baseline` | src/ModelData.cpp:260 | src/Soil_Bgc.cpp:746 | No organic nitrogen input or loss adjustment |

The current values of the eight flags are written into the calibration JSON under the names `Nfeed`, `AvlNFlag`, `Baseline`, `EnvModule`, `BgcModule`, `DynLaiModule`, `DslModule` and `DsbModule` (src/Runner.cpp:433-440). In calibration mode the flags can also be changed while the model runs: the calibration controller has a command handler for each (src/CalController.cpp:711-739), and the setters have a second form that takes the strings `on` and `off` (src/ModelData.cpp:179-182, src/TEMUtilityFunctions.cpp:203-211).

### 5.6 A note on the pointer the switches are set through

`advance_model()` sets the flags through `runner.cohort.md` (src/TEM.cpp:649), and the monthly update reads them through the same pointer (src/Cohort.cpp:377). That pointer is given to the `Cohort` constructor as `&mdldata` (src/Runner.cpp:31), where `mdldata` is the by-value parameter of the `Runner` constructor (src/Runner.cpp:19), and is stored as given (src/Cohort.cpp:34-35). A function to re-point it, `Cohort::setModelData`, exists (src/Cohort.cpp:211-213) but a search of `src` and `include` finds no call to it. Separately, `Runner` keeps its own copy in the member `md` (src/Runner.cpp:25, include/Runner.h:86), and it is this copy that the time limit, the output switches and the output interval are read from (src/Runner.cpp:105, src/Runner.cpp:141, src/Runner.cpp:1101). This is reported as read from the source; the model was not run to observe its behaviour.

## 6. The output switches per stage

There are four switches, one each for equilibrium, spin-up, transient and scenario. There is none for the pre-run stage.

| Key | Member | Shipped value | Gates file creation | Gates writing |
|---|---|---|---|---|
| `IO.output_nc_eq` | `nc_eq` | 0 (config/config.js:27) | src/TEM.cpp:351 | src/Runner.cpp:141, src/Runner.cpp:166 |
| `IO.output_nc_sp` | `nc_sp` | 0 (config/config.js:28) | src/TEM.cpp:357 | src/Runner.cpp:142, src/Runner.cpp:167 |
| `IO.output_nc_tr` | `nc_tr` | 1 (config/config.js:29) | src/TEM.cpp:360 | src/Runner.cpp:143, src/Runner.cpp:168 |
| `IO.output_nc_sc` | `nc_sc` | 1 (config/config.js:30) | src/TEM.cpp:363 | src/Runner.cpp:144, src/Runner.cpp:169 |

File creation requires both the switch and a year count above zero. Writing is gated by matching the stage string: the monthly and yearly output functions run if the string contains `eq`, `sp`, `tr` or `sc` and the matching switch is on (src/Runner.cpp:141-148, src/Runner.cpp:166-172). The pre-run string `pre-run` contains none of the four.

With the shipped file, an equilibrium-only run (the usual calibration run) produces no NetCDF output at all. `output_nc_eq` must be set to 1 to get equilibrium output files.

### 6.1 Which variables, at what time step

The switches say whether a stage produces output; which variables are produced is decided by the file named in `IO.output_spec_file`. `ModelData::create_netCDF_output_files()` reads it line by line, discarding the first line as a header (src/ModelData.cpp:302-305), and splits each line on commas into ten columns (src/ModelData.cpp:362-440):

| Column | Meaning | Line |
|---|---|---|
| 0 | Variable name | src/ModelData.cpp:376-378 |
| 1 | Short description, written as attribute `long_name` | src/ModelData.cpp:379-381, src/ModelData.cpp:642 |
| 2 | Units, written as attribute `units` | src/ModelData.cpp:382-384, src/ModelData.cpp:641 |
| 3 | Yearly | src/ModelData.cpp:385-390 |
| 4 | Monthly | src/ModelData.cpp:391-397 |
| 5 | Daily | src/ModelData.cpp:398-405 |
| 6 | By plant functional type | src/ModelData.cpp:406-411 |
| 7 | By compartment | src/ModelData.cpp:412-417 |
| 8 | By soil layer | src/ModelData.cpp:418-426 |
| 9 | Data type: contains `int`, contains `float`, or otherwise double | src/ModelData.cpp:427-438 |

A column counts as set when it holds any text other than the word `invalid` or pure whitespace (src/ModelData.cpp:367-374). The finest time step set wins: monthly clears yearly, daily clears both (src/ModelData.cpp:394-395, src/ModelData.cpp:401-403). A file is created only if a time step is set (src/ModelData.cpp:444). A variable is therefore written at one time step only.

### 6.2 What each file contains

The file name is `<name>_<timestep>_<stage>.nc` (src/ModelData.cpp:453). It is created with `NC_CLOBBER|NC_NETCDF4` (src/ModelData.cpp:469). Global attributes are `Git_SHA`, `run_name` and `run_description` (src/ModelData.cpp:473-476).

The dimensions are `time`, `y` and `x` for every file (src/ModelData.cpp:492-494), plus `pft` of length `NUM_PFT` (src/ModelData.cpp:511), `pftpart` of length `NUM_PFT_PART` (src/ModelData.cpp:527) and `layer` of length `MAX_SOI_LAY` (src/ModelData.cpp:561) as the columns require. The `time` dimension has a fixed length: the stage's years for yearly files, 12 times that for monthly and 365 times that for daily (src/ModelData.cpp:480-492). The declaration comment calls it an "unlimited dimension" (src/ModelData.cpp:316); the code defines a fixed length.

A `time` coordinate variable is defined only for transient and scenario files at yearly or monthly time step, with the `units` and `calendar` attributes copied from the `time` variable of the historic or projected climate file (src/ModelData.cpp:581-622). Yearly values are filled as $365 \cdot i$ for year index $i$, with the comment "assumes attribute calendar:'365_day'" (src/ModelData.cpp:699-702). Monthly values are copied from the climate file's own `time` variable, the first `runyrs * 12` of them (src/ModelData.cpp:719-737). Equilibrium and spin-up files have a `time` dimension but no `time` variable.

The fill value is -9999 in the variable's type (src/ModelData.cpp:644-652, include/errorcode.h:22-24). Where the units string from the specification file contains the word `time`, everything from that word to the end of the string is replaced by `year`, `month` or `day` (src/ModelData.cpp:628-639). The grid-mapping variable is copied from the vegetation file; if none is found the code warns that the output "will not be spatially referenced" (src/ModelData.cpp:654-674).

### 6.3 `output_interval`

`IO.output_interval` is the number of years of values held in memory between writes. The write happens at the end of a year when the count of completed years is a multiple of the interval, or at the last year of the stage for the remainder (src/Runner.cpp:1101-1128). The header comment is "How many years to store for output" (include/ModelData.h:90). The shipped value is 1 (config/config.js:31).

## 7. Block `model_settings`

| Key | Type read | Member | Read at | Used at |
|---|---|---|---|---|
| `model_settings.cell_timelimit` | int | `cell_timelimit` | src/ModelData.cpp:118 | Per-pixel wall-clock limit in seconds, tested after each month (src/Runner.cpp:105-110). 0 means no limit (config/config.js:126). |
| `model_settings.dynamic_lai` | int, stored in a `bool` | `dynamic_LAI` | src/ModelData.cpp:119, include/ModelData.h:111 | Combined with the stage switch `dyn_lai` (src/Cohort.cpp:849). The file comment: "from model (1) or from input (0)" (config/config.js:127). |
| `model_settings.baseline_start` | int | `baseline_start` | src/ModelData.cpp:120 | First calendar year of the climate averaging window (src/Cohort.cpp:72, src/Climate.cpp:507-510) |
| `model_settings.baseline_end` | int | `baseline_end` | src/ModelData.cpp:121 | End of the climate averaging window, itself excluded (src/Cohort.cpp:73, src/Climate.cpp:543) |

The shipped values are 0, 1, 1901 and 1931 (config/config.js:126-129). The header notes that the two baseline values are "temporarily stored in ModelData, to be transferred to Climate" (include/ModelData.h:91-94). A baseline year outside the years covered by the historic climate file ends the program (src/Climate.cpp:489-498). The averaging is described in [driving_data_and_inputs.md](driving_data_and_inputs.md).

Four more keys appear in this block of the shipped file only as comments: `dynamic_climate`, `varied_co2`, `fire_severity_as_input` and `output_starting_year` (config/config.js:130-133). The reads of the first three are commented out in the constructor under "Unused (11/23/2015)" (src/ModelData.cpp:129-132).

## 8. What happens to the output directory at the start of a run

In order, for the process that does the setup (src/TEM.cpp:255-301):

1. If the directory named by `IO.output_dir` exists and neither `--no-output-cleanup` is given nor `IO.restart_from` is set, it is deleted with everything in it (src/TEM.cpp:260-268). There is no prompt and no backup.
2. The directory is created (src/TEM.cpp:271).
3. `config_record.js` is written: the configuration as parsed from the file, the command line, the process count and the version string (src/TEM.cpp:276-301).
4. Empty restart files for the stages being run, `run_status.nc`, and the empty output files are created (src/TEM.cpp:322-365).

Only after all of this is the output-volume estimate compared with the cap (src/TEM.cpp:385-407). A run that is refused for too much output has already replaced the previous contents of the directory.

Because the default `output_dir` is the relative path `output/` (config/config.js:23), two runs started from the same working directory with the same configuration file share one output directory, and the second deletes the first's results.

## 9. The output-volume estimate

`OutputEstimate` is constructed from the settings and the calibration flag (src/TEM.cpp:385). For one pixel:

- **NetCDF.** For every variable in the yearly, monthly and daily output maps, the estimate is 8 bytes times `NUM_PFT` if by plant functional type, times `NUM_PFT_PART` if by compartment, times `MAX_SOI_LAY` if by layer, times the number of time steps (1, 12 or 365 per year) times the stage's years (src/OutputEstimate.cpp:82-126). With $n_v$ the product of the extra dimensions of variable $v$, $s_v$ its time steps per year and $Y$ the stage's years, the stage total is $\sum_v 8 \, n_v \, s_v \, Y$.
- **JSON.** Only in calibration mode: stage years times a fixed coefficient in bytes per year for the yearly and daily files, for the monthly files if `IO.output_monthly` is on, and for the archive if `--tar-caljson` is on (src/OutputEstimate.cpp:56-74). The coefficients are a hard-coded table per stage (src/OutputEstimate.cpp:21-29).

The total for the run is the per-pixel total times the number of non-zero cells of the run mask (src/OutputEstimate.cpp:42-47, src/OutputEstimate.cpp:221-223).

Two properties of this code matter when reading the estimate. First, the NetCDF term is computed for all five stages from their year counts, including the pre-run stage, and `src/OutputEstimate.cpp` never consults the `nc_eq`, `nc_sp`, `nc_tr` or `nc_sc` switches; a long equilibrium stage is counted even when its output is off. Second, the output maps are filled only by `create_netCDF_output_files()` (src/ModelData.cpp:747-758), which is called only for stages whose switch is on (src/TEM.cpp:351-365); if no stage has its switch on, the maps are empty and the NetCDF estimate is zero. The estimate uses 8 bytes per value whatever the variable's declared type (src/OutputEstimate.cpp:84).

## 10. Checklist: the keys an outside driver must set

For a one-pixel equilibrium run of the kind used in calibration, the code paths above imply this minimum:

- every path in `IO` that the `Cohort` constructor opens: historic climate, CO2, vegetation, drainage, topography, soil texture, both fire files, and the run mask (src/Cohort.cpp:40-85, src/TEM.cpp:224);
- `IO.parameter_dir` and `IO.output_dir`;
- `IO.output_spec_file` and `IO.output_nc_eq` set to 1, if NetCDF output of the equilibrium stage is wanted;
- the `stage_settings.eq` block (and `pr` if a pre-run is used);
- `model_settings.baseline_start` and `baseline_end` inside the range of the historic climate file;
- `IO.restart_from` left empty, since the equilibrium stage refuses to start otherwise (src/TEM.cpp:688-689).

The projected files are opened only by the scenario stage (src/TEM.cpp:909-911) and, for the projected climate file, when scenario output files are created (src/ModelData.cpp:603-612).
