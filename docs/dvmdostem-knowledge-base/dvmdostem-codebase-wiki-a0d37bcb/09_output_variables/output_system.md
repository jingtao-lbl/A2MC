**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** How `config/output_spec.csv` is read, how the NetCDF output files are named, created, dimensioned and filled, when values are written, how yearly values relate to monthly ones, the units conventions, the output-volume estimate and the cleanup of the output directory.
**Last verified:** 2026-11-19

# The output system

## 1. The pieces, and which file holds each

| Piece | Where | What it does |
|---|---|---|
| The table of output variables | `config/output_spec.csv` (132 lines: one header and 131 variable rows) | One row per variable; the cells switch the variable on and choose its resolution |
| The path to that table | `config/config.js:25` (`"output_spec_file": "config/output_spec.csv"`), read into `ModelData::output_spec_file` (src/ModelData.cpp:106) | Lets a run point at a different table |
| The record of one switched-on variable | `struct OutputSpec` (include/util_structs.h:8-22) | File path, file name prefix, variable name, NetCDF data type, dimension count, and six booleans: `pft`, `compartment`, `layer`, `yearly`, `monthly`, `daily` |
| The reader of the table and the creator of the empty files | `ModelData::create_netCDF_output_files` (src/ModelData.cpp:295-762) | Parses each row, creates one NetCDF file, and files the `OutputSpec` in one of three maps |
| The three maps | `daily_netcdf_outputs`, `monthly_netcdf_outputs`, `yearly_netcdf_outputs` (include/ModelData.h:99-101) | Keyed by variable name; the writer looks variables up here |
| The caller of the creator | `src/TEM.cpp:351-365` | One call per stage that is both run and switched on |
| The writer | `Runner::output_netCDF` (src/Runner.cpp:1088-6845) and the three helpers `output_nc_3dim`, `output_nc_4dim`, `output_nc_5dim` (src/Runner.cpp:957-1080) | One block of code per variable name; each block writes this pixel's values into the variable's file |
| The buffer between model and file | `class OutputHolder` (include/OutputHolder.h), member `Runner::outhold` (include/Runner.h:99) | Holds values for several years so the files are opened less often |
| The volume estimate | `OutputEstimate` (src/OutputEstimate.cpp), used at src/TEM.cpp:385-407 | Refuses to start a run whose estimated output exceeds `--max-output-volume` |

There is no single history file. Each switched-on variable gets its own file per stage (src/ModelData.cpp:289-290, 453).

## 2. How a row of `config/output_spec.csv` is read

The header of the table is `Name,Description,Units,Yearly,Monthly,Daily,PFT,Compartments,Layers,Data Type,Placeholder` (config/output_spec.csv:1). The reader discards the header line (src/ModelData.cpp:305) and then, for each row, splits on commas and looks at the first ten tokens only, `ii` from 0 to 9 (src/ModelData.cpp:362-363). The eleventh column, `Placeholder`, is never read.

Because the split is a plain `std::getline(ss, token, ',')` (src/ModelData.cpp:363), a description may not contain a comma. None of the 131 shipped descriptions does.

### 2.1 What a cell value means

Two tests are applied to every token before it is interpreted:

- If the token is exactly `invalid`, it is skipped (src/ModelData.cpp:310, 367-369).
- If the token is entirely whitespace, it is skipped (src/ModelData.cpp:372-374). An empty cell counts as entirely whitespace: `temutil::all_whitespace` returns true when the count of whitespace characters equals the string length, which holds for a length of zero (src/TEMUtilityFunctions.cpp:87-105).

A token that survives both tests is interpreted by its column. For the six switch columns the only test is `token.length()>0` (src/ModelData.cpp:386, 392, 399, 407, 413, 422), so the content of the text does not matter.

| Cell value | Effect in the six switch columns (Yearly, Monthly, Daily, PFT, Compartments, Layers) |
|---|---|
| empty | Off. The variable can be switched on here by typing any text. |
| `invalid` | Off, and ignored by the reader. It is a marker for people and tools that this resolution is not supported for this variable. |
| `forced` | On. It appears only in the Layers column (14 rows) and is treated as any other non-empty text, so those variables always get a layer dimension. The source comment says so: "it is a variable only available by layer with the 'forced' marker in the csv file" (src/ModelData.cpp:419-421). |
| any other text (for example `y`, `m`, `x`) | On. |

**The reader does not enforce `invalid`.** Nothing in `create_netCDF_output_files` remembers that a cell was `invalid`; if a user overwrites `invalid` with other text, the switch turns on. Whether anything is then written depends on whether the variable's block in `Runner::output_netCDF` has a branch for that combination. The reference pages of this topic say, for every variable, which branches exist.

The other columns:

| Column | Index | Read into | Line |
|---|---|---|---|
| Name | 0 | `name`; becomes the NetCDF variable name and the file name stem | src/ModelData.cpp:376-378, 449-453 |
| Description | 1 | `desc`; written as the variable attribute `long_name` | src/ModelData.cpp:379-381, 642 |
| Units | 2 | `units`; written as the variable attribute `units` after the substitution of section 6 | src/ModelData.cpp:382-384, 628-641 |
| Data Type | 9 | `new_spec.data_type`: `NC_INT` if the text contains `int`, `NC_FLOAT` if it contains `float`, otherwise `NC_DOUBLE` | src/ModelData.cpp:427-439 |

**Finding: the row for `EET` has an empty Data Type cell** (config/output_spec.csv:28 ends `invalid,invalid,invalid,` with nothing after the last comma; it is the only row whose tenth field is empty). An empty token is skipped at src/ModelData.cpp:372-374, so the assignment at src/ModelData.cpp:429-438 never runs for that row. `new_spec.data_type` is not given a default where the other fields are initialized (src/ModelData.cpp:353-360), so for `EET` its value is whatever the uninitialized struct member holds. The source does not define what NetCDF type `EET` is created with.

### 2.2 The time step: the finest one requested wins

The three time-step columns are read in the order Yearly, Monthly, Daily, and each later one overrides the earlier:

- Yearly non-empty: `timestep = "yearly"`, `yearly = true` (src/ModelData.cpp:385-390).
- Monthly non-empty: `timestep = "monthly"`, `monthly = true`, `yearly = false` (src/ModelData.cpp:391-397).
- Daily non-empty: `timestep = "daily"`, `daily = true`, `monthly = false`, `yearly = false` (src/ModelData.cpp:398-405).

So a variable is written at exactly one time step per run, and exactly one of the three booleans is true. To get both yearly and monthly values of a variable the model must be run twice, or the yearly values must be derived from the monthly file (section 5 says when that is valid).

If none of the three is set, no file is created and no `OutputSpec` is stored (src/ModelData.cpp:442-444): the variable is off.

**As shipped, exactly one variable is on:** the `GPP` row has `y` in the Yearly column (config/output_spec.csv:31). Every other row has only empty or `invalid` time-step cells.

### 2.3 Which map the specification is filed in

After the file is created the `OutputSpec` is inserted into `daily_netcdf_outputs` if `daily`, else `monthly_netcdf_outputs` if `monthly`, else `yearly_netcdf_outputs` if `yearly` (src/ModelData.cpp:746-758). The stored `filename_prefix` is `name + "_" + timestep` with no stage (src/ModelData.cpp:449), so the same entry serves every stage; the writer appends the stage suffix.

## 3. File names, stages, and the switches that control them

### 3.1 Name

The file created for a variable is `<NAME>_<timestep>_<stage>.nc`, built as `name + "_" + timestep + "_" + stage + ".nc"` (src/ModelData.cpp:453), inside `output_dir` (src/ModelData.cpp:298, 458). `timestep` is `yearly`, `monthly` or `daily`; `stage` is `eq`, `sp`, `tr` or `sc`, the literal passed by the caller (src/TEM.cpp:352, 358, 361, 364). Example: `GPP_yearly_tr.nc`.

The writer rebuilds the same name as `file_path + filename_prefix + stage_suffix` (src/Runner.cpp:973, 1017, 1061), where the suffix is `_eq.nc`, `_sp.nc`, `_tr.nc` or `_sc.nc`, chosen by searching the stage string for `eq`, `sp`, `tr`, `sc` (src/Runner.cpp:1132-1144). The stage strings passed to the year loop are `"eq-run"`, `"sp-run"`, `"tr-run"`, `"sc-run"` (src/TEM.cpp:729, 795, 853, 916).

### 3.2 Switches in `config/config.js`

| Key in the `IO` block | Shipped value | Read into | Effect |
|---|---|---|---|
| `output_nc_eq` | 0 (config/config.js:27) | `ModelData::nc_eq` (src/ModelData.cpp:108) | NetCDF output for the equilibrium stage |
| `output_nc_sp` | 0 (config/config.js:28) | `nc_sp` (src/ModelData.cpp:109) | NetCDF output for the spin-up stage |
| `output_nc_tr` | 1 (config/config.js:29) | `nc_tr` (src/ModelData.cpp:110) | NetCDF output for the transient stage |
| `output_nc_sc` | 1 (config/config.js:30) | `nc_sc` (src/ModelData.cpp:111) | NetCDF output for the scenario stage |
| `output_interval` | 1 (config/config.js:31) | `output_interval` (src/ModelData.cpp:112) | How many years of values are held in memory between writes (section 4.3) |
| `output_monthly` | 1 (config/config.js:26, commented "JSON specific") | `output_monthly` (src/ModelData.cpp:107) | Controls the monthly calibration JSON files only. The source says "NetCDF output is not controlled by the monthly output flag in the config file" (src/Runner.cpp:139-140). |

Each switch is used twice, and both uses must agree for output to appear:

1. **File creation.** `create_netCDF_output_files` is called for a stage only if the stage has more than zero years and its switch is true (src/TEM.cpp:351, 357, 360, 363).
2. **Writing.** `Runner::monthly_output` and `Runner::yearly_output` call the NetCDF writers only if the stage string contains the stage's two letters and the switch is true (src/Runner.cpp:141-148, 166-172).

**The pre-run stage never writes NetCDF output.** There is no `output_nc_pr` key, no creation call for a `pr` stage (src/TEM.cpp:351-365), and the stage string `"pre-run"` (src/TEM.cpp:661) matches none of the four tests at src/Runner.cpp:141-144.

**Consequence for a calibration to equilibrium.** With the shipped `config/config.js`, an equilibrium-only run writes no NetCDF files at all, because `output_nc_eq` is 0. A calibration that reads its targets from `*_eq.nc` files must set `output_nc_eq` to 1.

Two checks follow file creation. If the equilibrium stage is longer than 100 years and any daily output is requested, a message of severity `fatal` is logged (src/TEM.cpp:353-355); no `exit` follows at those lines. If no file whose path contains `CMTNUM` exists in the output directory, a warning recommends enabling that variable (src/TEM.cpp:367-381).

## 4. What is inside a file

### 4.1 Dimensions

Every file gets three dimensions: `time`, `y`, `x` (src/ModelData.cpp:492-494). `y` and `x` are the row and column counts of the run mask (src/TEM.cpp:227-228, 352). A pixel writes at index `[this->y, this->x]` (src/Runner.cpp:964-965).

The length of `time` is fixed at creation, not unlimited (the comment at src/ModelData.cpp:316 says "unlimited dimension", the code at src/ModelData.cpp:479-492 passes a length): the stage's year count for yearly files, times 12 for monthly, times 365 for daily. The model's year has 365 days (`DINY = 365`, include/timeconst.h:4).

The other dimensions are defined only when the variable uses them:

| Dimension | Length | Defined when | Line |
|---|---|---|---|
| `pft` | `NUM_PFT` = 10 (include/cohortconst.h:5) | `pft` is true | src/ModelData.cpp:511, 543 |
| `pftpart` | `NUM_PFT_PART` = 3 (include/cohortconst.h:7); index 0 leaf, 1 stem, 2 root (`enum VPARTKEY`, include/cohortconst.h:9) | `compartment` is true | src/ModelData.cpp:527, 544 |
| `layer` | `MAX_SOI_LAY` = 22, the sum of 1 moss, 3 shallow organic, 3 deep organic and 15 mineral layers (include/layerconst.h:6-13, 23) | `layer` is true and neither `pft` nor `compartment` is | src/ModelData.cpp:561 |

### 4.2 How the requested resolution decides the variable's shape

`dim_count` starts at 3 and is incremented once for each of PFT, Compartments and Layers that is on (src/ModelData.cpp:360, 409, 415, 424). The shape is then chosen by this chain of tests, in this order (src/ModelData.cpp:497-573):

| Test | Variable dimensions, in order | Written by |
|---|---|---|
| `dim_count == 3` | `(time, y, x)` | `output_nc_3dim` (src/Runner.cpp:957-995) |
| `pft && !compartment` | `(time, pft, y, x)` | `output_nc_4dim` (src/Runner.cpp:999-1036) |
| `!pft && compartment` | `(time, pftpart, y, x)` | `output_nc_4dim` |
| `pft && compartment` | `(time, pftpart, pft, y, x)` | `output_nc_5dim` (src/Runner.cpp:1040-1080) |
| `layer` | `(time, layer, y, x)` | `output_nc_4dim` |

Note the order of the five-dimensional case: compartment before PFT. The writer fills arrays indexed `[ipp][ip]` to match (for example src/Runner.cpp:2172).

`output_nc_4dim` always writes from index 0 of the second dimension and writes `max_var_count` entries along it (src/Runner.cpp:1006, 1012). Three kinds of variable pass a count smaller than the `layer` dimension's 22, so only the first entries of the layer axis are filled:

- `FRONTSDEPTH` and `FRONTSTYPE` pass `MAX_NUM_FNT` = 10 (include/layerconst.h:28; src/Runner.cpp:2114-2122, 2141-2149). The "layer" index of these files is a front number, not a soil layer.
- `SNOWLAYERDZ` and `SNOWLAYERTEMP` pass `MAX_SNW_LAY` = 6 (include/layerconst.h:4; src/Runner.cpp:4918, 4956). The "layer" index is a snow layer number.

### 4.3 Attributes and the time coordinate

Global attributes: `Git_SHA`, `run_name`, `run_description` (src/ModelData.cpp:473-476). Variable attributes: `units` and `long_name` from the table (src/ModelData.cpp:641-642), and `_FillValue` of -9999 in the variable's type (src/ModelData.cpp:644-652; `MISSING_I`, `MISSING_F`, `MISSING_D` at include/errorcode.h:22-24). The grid-mapping variable of the vegetation input file is copied in when one exists (src/ModelData.cpp:654-678).

A `time` coordinate variable exists only in yearly and monthly files of the transient and scenario stages (src/ModelData.cpp:581-622). Its `units` and `calendar` attributes are copied from the historic climate file (transient) or the projected climate file (scenario) (src/ModelData.cpp:594-595, 615-616). Yearly files get the values `365 * i` (src/ModelData.cpp:699-709); monthly files get the first `years * 12` values of the climate file's own `time` variable (src/ModelData.cpp:713-737). **Equilibrium and spin-up files, and all daily files, have a `time` dimension but no `time` coordinate variable**: the index along `time` is the count of years, months or days since the start of the stage.

### 4.4 Buffered and direct writes

The writer has two styles, and each variable's block uses one of them per branch:

- **Buffered.** The value is pushed onto a vector in `outhold` every time step, and the vector is written and cleared only when `output_this_timestep` is true (first use: src/Runner.cpp:1163-1171).
- **Direct.** The value is written immediately at index `year`, `month_timestep` or `day_timestep` with a count of one period (for example src/Runner.cpp:1249, 1257).

`output_this_timestep` is true at the end of a year (`(month_timestep+1)%12==0`, src/Runner.cpp:1111-1114) when either the year count is a multiple of `output_interval` (src/Runner.cpp:1117-1121) or the year is the stage's last (`yearcount==endyr`, src/Runner.cpp:1124-1128). The buffered block is then written starting at `year_start_idx = yearcount - years_to_output` or `month_start_idx = month_timestep - months_to_output + 1` (src/Runner.cpp:1129-1130). The reason for the buffer is given at include/OutputHolder.h:2-8 and src/Runner.cpp:1083-1087: opening a file every time step is a bottleneck in regional runs. Every write opens and closes the file (src/Runner.cpp:980, 993).

The reference pages mark each branch as buffered or direct. The distinction does not change the values in the file.

## 5. When values are written, and what a yearly value is

### 5.1 The schedule

Inside the year loop, each month the model runs `cohort.updateMonthly` and then `monthly_output` (src/Runner.cpp:96-101); after the twelve months it runs `yearly_output` (src/Runner.cpp:116).

- `output_netCDF_monthly` calls the writer twice, once with the monthly map and once with the daily map (src/Runner.cpp:941-948). So monthly variables and daily variables are both handled at the end of each month.
- `output_netCDF_yearly` calls the writer with the yearly map and `month = 11` (src/Runner.cpp:950-953), so yearly variables are handled once, after December.

The indices are `month_timestep = year*12 + month` (src/Runner.cpp:1089), `year`, and `day_timestep = year*365` (src/Runner.cpp:1091). `year` is the loop index of the stage, starting at 0 (src/Runner.cpp:59; src/TEM.cpp:729, 795, 853, 916).

### 5.2 Fluxes are summed; pools are the value at the end of the period

The model keeps three copies of most quantities, prefixed `d_`, `m_` and `y_`. The rule for filling them is stated once, at src/EnvData.cpp:360-361: "at end of day, accumulate/average daily to monthly; accumulate fluxes, average state and diagnostics". The code that implements it differs between the biogeochemistry data and the environmental data, and the difference matters for a calibration.

**Carbon and nitrogen fluxes (class `BgcData`).** The yearly value is the sum of the twelve monthly values. At the end of every month, `y_a2v.gpp[i] += m_a2v.gpp[i]` and likewise for `ingpp`, `innpp`, `npp`, `rg`, `rm`, `nresorb`, `ltrfalc`, `ltrfaln`, `snuptake` and their `...all` totals, `mossdeathc`, `mossdeathn`, `innuptake`, `lnuptake` (src/BgcData.cpp:113-147), under the comment "accumulate yearly flux variables". Soil fluxes are summed the same way under "cumulative annually": `rhwdeb`, `rhsom`, the per-layer respiration terms, `netnmin`, `nimmob`, `avlninput`, `orgnlost`, `avlnlost` (src/BgcData.cpp:310-333). The yearly accumulators are zeroed at the start of each year (src/BgcData.cpp:150-200, 228-279; called from src/Cohort.cpp:705-712).

$$Y_{\text{flux}} = \sum_{m=1}^{12} M_{\text{flux},m}$$

**Carbon and nitrogen pools (class `BgcData`).** The yearly value is the December value, not a mean. For vegetation: `if (currmind==11) { y_vegs.c[i] = m_vegs.c[i]; ... }` for `c`, `strn`, `labn`, `strnall`, `call`, `nall`, `deadc`, `deadn` (src/BgcData.cpp:74-88); the comment in the `else` branch reads "annual values of the pools are meaningful only at the end of the year (december month)" (src/BgcData.cpp:91-92). (The comment on line 75 says "average yearly status variables"; the code assigns, it does not average.) For soil: "Annual value should be the December value, not averaged or summed" (src/BgcData.cpp:403), followed by the assignments for `rawc`, `soma`, `sompr`, `somcr`, `orgn`, `avln`, `wdebrisc`, `wdebrisn`, `shlwc`, `deepc`, `mineac`, `minebc`, `minecc`, the four `...sum` pools, `avlnsum`, `orgnsum` (src/BgcData.cpp:404-433).

$$Y_{\text{pool}} = M_{\text{pool},12}$$

**Water fluxes (class `EnvData`).** Daily values are summed into the month and monthly values into the year: rainfall and snowfall (src/EnvData.cpp:374-375, 730-731), evapotranspiration and its potential (src/EnvData.cpp:386-387, 742-743), transpiration (src/EnvData.cpp:404, 757), runoff, infiltration, drainage (src/EnvData.cpp:675-677, 853-855).

**Environmental states and diagnostics (class `EnvData`).** The monthly value is the mean of the daily values (each day adds `d/dinm`), and the yearly value is the mean of the twelve monthly values (each month adds `m/12`): soil layer temperature (src/EnvData.cpp:467, 784), water table (src/EnvData.cpp:472, 789), snow water equivalent (src/EnvData.cpp:428, 770), per-layer water contents and conductivities (src/EnvData.cpp:542-549, 796-803), and the horizon-mean temperature, water content and conductivities (src/EnvData.cpp:558-577, 809-828).

$$M_{\text{state}} = \frac{1}{D_m}\sum_{d=1}^{D_m} d_{\text{state}}, \qquad Y_{\text{state}} = \frac{1}{12}\sum_{m=1}^{12} M_{\text{state},m}$$

**Structure (class `CohortData`).** Yearly leaf area index is the mean of twelve monthly values, for PFTs with cover (src/CohortData.cpp:180-182). The yearly soil structure is a copy of the monthly one, `y_soil = m_soil` (src/CohortData.cpp:205-206).

**Quantities read from the live model state.** Some blocks do not use the `m_`/`y_` copies at all; they read the layer list or call a function when the writer runs. Their monthly value is the state at the end of the month and their yearly value is the state at the end of December. Examples: horizon thicknesses, snow layers, carbon to a depth, frozen and unfrozen carbon. Two functions read the monthly-mean arrays even on the yearly branch, so their yearly value is the December monthly mean: `getTempAtDepthFromArray` and `getVWCAtDepthFromArray` use `m_sois.ts` and `m_soid.vwc` (src/EnvData.cpp:888-895, 933-940).

**Practical rule.** For a `BgcData` flux, the sum of twelve values of the monthly file equals the value of the yearly file. For a `BgcData` pool, the yearly file equals the twelfth monthly value. The reference pages state the kind for every variable.

### 5.3 Daily output

Daily variables are handled once a month. The model stores each day's value in arrays of 31 entries indexed by day of month (for example `daily_tshlw[dom]`, src/EnvData.cpp:416-417, 680), and the writer uses one of three patterns:

1. **Buffered for the year.** Each month the block pushes that month's days onto a vector, and at the end of the year writes `DINY` values starting at `day_timestep` (for example `EET`, src/Runner.cpp:1981-1994).
2. **Direct per month.** The block writes `dinm` values (the number of days of the month, src/Runner.cpp:1148) starting at `day_timestep` (for example `HKDEEP`, src/Runner.cpp:2311-2312).
3. **The driving data.** The climate object already holds 365 values, written once at the end of the year (for example `DRIVINGTAIR`, src/Runner.cpp:1837-1840).

**Finding on pattern 2.** `day_timestep` is `year*365` and nothing else. The code that would add the days of the preceding months is commented out, with the note "This was needed when we output daily data on a monthly basis. It should likely be removed." (src/Runner.cpp:1091-1096). As the code reads, every month's block of a pattern-2 variable is written starting at the first day of the year, so each month overwrites the positions written by the month before, and after December the first 31 positions of the year hold December's days. The variables that use pattern 2 are listed on the reference pages (the five horizon-mean families `HK*`, `TC*`, `T*`, `VWC*` for the fibric, humic and three mineral zones, the two front variables, `PERCOLATION`, `QDRAINLAYER`, `ROOTWATERUPTAKE`). This wiki did not run the model; treat daily files of those variables as unverified until a run confirms what they contain.

**Finding on daily `TRANSPIRATION`.** Its daily branch pushes one value per call, the last day's `d_v2a.tran`, and at the end of the year writes one time step (src/Runner.cpp:5974-5981, 6005-6012). The source says so: "This will just give a single value" (src/Runner.cpp:5975).

## 6. Units conventions

The `units` attribute is the Units cell of the table, with one substitution: if the text contains `time`, everything from `time` to the end of the string is replaced by `year`, `month` or `day` according to the time step of the file (src/ModelData.cpp:628-639).

| Units cell | Yearly file | Monthly file | Daily file |
|---|---|---|---|
| `g/m2/time` | `g/m2/year` | `g/m2/month` | `g/m2/day` |
| `mm/m2/time` | `mm/m2/year` | `mm/m2/month` | `mm/m2/day` |
| `mm/time` | `mm/year` | `mm/month` | `mm/day` |

So "g/m2/time" means grams per square metre summed over the file's time step, which agrees with section 5.2 for fluxes. Four cautions, all read directly from the table and the writer:

- **Three pools carry a flux unit.** `DEADN`, `DWDC` and `DWDN` have units `g/m2/time` (config/output_spec.csv:18, 26, 27) but are written from state variables whose yearly value is the December value (src/BgcData.cpp:86, 420-421). `DEADC`, the carbon twin of `DEADN`, has `g/m2` (config/output_spec.csv:17).
- **Units that are fixed per-day text are not rescaled.** `TRANSPIRATION` is `mm/day` (config/output_spec.csv:111) at every time step, although the monthly and yearly values are sums over the period (src/EnvData.cpp:404, 757).
- **Some units are placeholders or wrong.** `NRESORPTION` is `??` (config/output_spec.csv:61); `CMTNUM`, a community type number, is `m` (config/output_spec.csv:16); the four `VWC...CM` variables are `g/m2` (config/output_spec.csv:121-124) but are written from volumetric water content (src/Runner.cpp:6493; src/EnvData.cpp:940), while the other `VWC*` variables are `m3/m3`.
- **Empty units.** `FRONTSTYPE`, `LAYERTYPE`, `PERCOLATION`, `PERMAFROST` and `ROOTWATERUPTAKE` have an empty Units cell (config/output_spec.csv:30, 47, 65, 66, 79), which the reader skips, so the attribute is written as an empty string (src/ModelData.cpp:350, 641).

The table does not say whether masses are of carbon or nitrogen; that follows from the variable. The developers' targets file gives `gC/m2/year` and `gN/m2` in its comments (pyddt/src/pyddt/calibration/calibration_targets.py:37-49).

## 7. The output-volume estimate and `--max-output-volume`

Before any pixel runs, the model builds an `OutputEstimate` and logs its table (src/TEM.cpp:385-386). The command-line option `--max-output-volume` takes a string, default `"0.75 GB"` (src/ArgHandler.cpp:34-39). If the option is the special value `-1`, no check is made (src/TEM.cpp:388-389). Otherwise the string is converted to bytes (src/TEM.cpp:392-393); an unparseable size ends the run (src/TEM.cpp:395-398), and if the estimate for all cells exceeds the limit the model logs "TOO MUCH OUTPUT SPECIFIED!" and exits with -1 (src/TEM.cpp:400-406).

How the estimate is formed:

- For each of the five stages (including pre-run) and each entry of the three maps, the estimate is 8 bytes, times 10 if `pft`, times 3 if `compartment`, times 22 if `layer`, times the number of time steps: 1, 12 or 365 per year of the stage (src/OutputEstimate.cpp:82-126). 8 bytes is used whatever the variable's data type.
- The calibration JSON files are added only in calibration mode, from fixed bytes-per-year coefficients per stage (src/OutputEstimate.cpp:21-29, 56-74).
- The total for all cells is the per-cell total times the number of non-zero cells in the run mask (src/OutputEstimate.cpp:31-47, 221-223).

The size string is a number followed by a two-character unit; the unit is taken as the last two characters and must be one of `B`, `kB`, `MB`, `GB`, `TB`, `PB`, `EB`, `ZB`, `YB` (src/OutputEstimate.cpp:251-267), and each step up multiplies by 1024 (src/OutputEstimate.cpp:277-281).

The maps are filled only by `create_netCDF_output_files`, which runs only for stages whose switch is on (section 3.2), but once filled the same maps are applied to the year counts of all five stages (src/OutputEstimate.cpp:51-52, 90). The estimate is therefore an upper bound when some stages have their NetCDF output off.

## 8. Cleanup of the output directory at start

On the first process only (`id==0`, src/TEM.cpp:255), if the output directory exists it is deleted with everything in it (`boost::filesystem::remove_all`, src/TEM.cpp:266-267) and then recreated (src/TEM.cpp:270-271). Two conditions prevent the deletion, each logging a warning instead (src/TEM.cpp:261-264):

- the command-line switch `--no-output-cleanup` (src/ArgHandler.cpp:41-45), or
- a non-empty `restart_from` (src/TEM.cpp:261).

A record of the configuration, `config_record.js`, is written into the fresh directory, holding the original configuration, the command line, the process count and the Git SHA (src/TEM.cpp:276-301). The restart files and the run-status file are created next (src/TEM.cpp:319-345), then the empty NetCDF output files (src/TEM.cpp:347-365).

**Consequence.** Two runs must not share an output directory unless the second is given `--no-output-cleanup`; otherwise the second deletes the first run's files. Files are also created with `NC_CLOBBER` (src/ModelData.cpp:465, 469), so a stage's file is replaced when the same stage is created again.

## 9. Parallel builds

With `WITHMPI`, files are created with `nc_create_par` on `MPI_COMM_WORLD` (src/ModelData.cpp:462-465) and opened for writing with `nc_open_par` on `MPI_COMM_SELF` with independent access (src/Runner.cpp:977-978, 986-988). Every variable's block in the writer is wrapped in an OpenMP `critical` section named after the variable (for example src/Runner.cpp:1167, 1183).

## 10. Findings collected

| Finding | Evidence |
|---|---|
| `invalid` is not enforced by the reader | src/ModelData.cpp:367-369: the token is skipped, nothing is recorded |
| `forced` is ordinary non-empty text | src/ModelData.cpp:419-426 |
| `EET` has no data type in the table, and the reader leaves `data_type` unset | config/output_spec.csv:28; src/ModelData.cpp:353-360, 427-439 |
| Only `GPP` yearly is on as shipped | config/output_spec.csv:31 |
| Equilibrium and spin-up NetCDF output are off as shipped; pre-run has none | config/config.js:27-28; src/Runner.cpp:141-144 |
| The `time` dimension has a fixed length, and only transient and scenario yearly or monthly files have a `time` coordinate | src/ModelData.cpp:479-492, 581-622 |
| Yearly pools are December values, yearly fluxes are sums | src/BgcData.cpp:74-88, 113-147, 403-433 |
| Daily files written "direct per month" start every month at the first day of the year | src/Runner.cpp:1091-1096, 2312 |
| The writer has a block for a name that is not in the table, `NREQ` | src/Runner.cpp:3686-3712; the name is absent from config/output_spec.csv |
| `NDRAIN` has a block that writes nothing | src/Runner.cpp:3361-3395; the table marks it `[UNIMPLEMENTED]` with all three time steps `invalid` (config/output_spec.csv:55) |
