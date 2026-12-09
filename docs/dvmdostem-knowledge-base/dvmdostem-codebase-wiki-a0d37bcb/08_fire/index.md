**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** Fire and disturbance: the `WildFire` class, the `FirData` container, the fire input files as the fire code reads them, the parameters of `parameters/cmt_firepar.txt` and the fire output variables. Index of the topic.
**Last verified:** 2026-11-19

# Fire and disturbance (topic 08)

## What this topic covers

Fire is the only disturbance the model implements. The disturbance entry point `Cohort::updateMonthly_Dsb` calls `updateMonthly_Fir` and nothing else; a flood routine exists only as a commented-out line (src/Cohort.cpp:756-762).

The fire code is small: `src/WildFire.cpp` (684 lines) and `include/WildFire.h` (147 lines) hold the logic, and `src/FireData.cpp` (75 lines) with `include/FireData.h` (45 lines) hold the container of fire fluxes, class `FirData`. The file header of `WildFire.cpp` states the design: fire occurrence comes either from input or from a fire return interval, carbon and nitrogen pools are updated in place, and the soil layer structure is not changed there but afterwards in the ground module (src/WildFire.cpp:4-17).

Note the spelling: the file is `FireData.h` but the class is `FirData` (include/FireData.h:15).

Fire runs only when the disturbance module switch is on for the current stage. `Cohort::updateMonthly` tests `md->get_dsbmodule()` before calling `updateMonthly_Dsb` (src/Cohort.cpp:403-406). The switch is the per-stage `dsb` key of `config/config.js`, and the shipped configuration sets it to `false` in all five stages (config/config.js:71, config/config.js:81, config/config.js:91, config/config.js:101, config/config.js:111). With the shipped configuration no fire occurs in any stage.

## Pages

| Page | What it answers |
|---|---|
| [index.md](index.md) | This page: scope, routines in call order, data members, input variables, and a list of places where the code and its comments disagree |
| [fire_occurrence_and_effects.md](fire_occurrence_and_effects.md) | When a fire happens in each stage, how severity enters, the burn depth of the organic layers, combustion of soil and vegetation, emissions, standing dead, nitrogen loss and return, and the change of organic layer thickness |
| [fire_parameters_and_outputs.md](fire_parameters_and_outputs.md) | Every parameter of `cmt_firepar.txt` in file order with the member it becomes and where it is used, and every output variable that carries a fire quantity with the model variable it is written from |

Related page in another topic: [../02_parameters/cmt_firepar.md](../02_parameters/cmt_firepar.md) documents the reader side of the parameter file.

## Routines in call order

### Set-up, once per pixel

| Order | Routine | Location | What it does |
|---|---|---|---|
| 1 | `WildFire::WildFire(fri_fname, exp_fname, slope, aspect, elevation, y, x)` | src/WildFire.cpp:38 | Reads the four fire-return-interval scalars and the four explicit-fire time series for the pixel, stores slope, aspect and elevation. Called from the `Cohort` constructor with the historic explicit fire file (src/Cohort.cpp:84-85) |
| 2 | `WildFire::report_fire_inputs()` | src/WildFire.cpp:79 | Returns a text dump of all inputs, logged at the end of the constructor (src/WildFire.cpp:66) |
| 3 | `setCohortLookup`, `setCohortData`, `setAllEnvBgcData`, `setBgcData`, `setFirData` | src/WildFire.cpp:660, :664, :668, :673, :677 | Store pointers to the parameter lookup, the cohort data, the all-PFT environment and biogeochemistry data, each PFT's biogeochemistry data and the `FirData` object. Called from `Cohort::initialize_internal_pointers` (src/Cohort.cpp:189-197) |
| 4 | `FirData::init()` | src/FireData.cpp:49 | Empty body. Called at src/Cohort.cpp:307 |
| 5 | `WildFire::initializeState()` | src/WildFire.cpp:115 | Sets `fd->fire_a2soi.orgn = 0.0`. Called at src/Cohort.cpp:309 |
| 6 | `WildFire::initializeParameter()` | src/WildFire.cpp:99 | Copies the fire parameters from `CohortLookup` into the member `firpar`. Called at src/Cohort.cpp:311 |
| 7 | `WildFire::set_state_from_restartdata(rdata)` | src/WildFire.cpp:120 | Sets `fd->fire_a2soi.orgn` from the restart value `firea2sorgn`. Called at src/Cohort.cpp:1359 |
| 8 | `WildFire::load_projected_explicit_data(exp_fname, y, x)` | src/WildFire.cpp:70 | Replaces the four explicit-fire time series with those of the projected file. Reached through `Cohort::load_proj_explicit_fire` (src/Cohort.cpp:133-135), called once before the scenario stage (src/TEM.cpp:911) |

### Every month, when `dsb` is on

| Order | Routine | Location | What it does |
|---|---|---|---|
| 1 | `Cohort::updateMonthly_Dsb(yrind, currmind, stage)` | src/Cohort.cpp:756 | Calls `updateMonthly_Fir` only |
| 2 | `Cohort::updateMonthly_Fir(year, midx, stage)` | src/Cohort.cpp:765 | Zeroes the nitrogen return flux once `mthsdist >= FRI*12` (src/Cohort.cpp:770-772), calls `fd->beginOfYear()` in month index 0 (src/Cohort.cpp:773-775), asks `should_ignite`, burns, then copies `*fd` into `year_fd[midx]` and clears `fd` (src/Cohort.cpp:831-832) |
| 3 | `WildFire::getFRI()` | src/WildFire.cpp:681 | Returns the member `fri` |
| 4 | `FirData::beginOfYear()` | src/FireData.cpp:57 | Zeroes `burnthick` and the eight emission and return fluxes; does not touch `fire_a2soi`, `fire_v2dead` or `rolb` (src/FireData.cpp:58-66) |
| 5 | `WildFire::should_ignite(yr, midx, stage)` | src/WildFire.cpp:139 | Returns true when a fire is due this month; sets the member `fri_derived` according to the stage |
| 6 | `WildFire::burn(year)` | src/WildFire.cpp:180 | The whole fire: soil combustion, vegetation combustion and mortality, flux bookkeeping. Called at src/Cohort.cpp:785 |
| 6a | `FirData::burn()` then `FirData::clear()` | src/FireData.cpp:73, src/FireData.cpp:37 | First statement of `burn` (src/WildFire.cpp:186). Resets every flux structure except `fire_a2soi` (src/FireData.cpp:38-46) |
| 6b | `WildFire::getBurnOrgSoilthick(year)` | src/WildFire.cpp:540 | Returns the thickness of organic soil to burn and stores it in `fd->fire_soid.burnthick` (src/WildFire.cpp:654). Called at src/WildFire.cpp:192 |
| 6c | `WildFire::getBurnAbgVegetation(ipft, year)` | src/WildFire.cpp:496 | Sets the members `r_burn2ag_cn`, `r_dead2ag_cn` and `r_live_cn` for one PFT from the severity tables. Called inside the PFT loop at src/WildFire.cpp:332 |
| 7 | `Soil_Bgc::assignCarbonBd2LayerMonthly()` | called at src/Cohort.cpp:806 | Pushes the post-burn pools into the layer objects of the ground (owned by the soil topic) |
| 8 | `Ground::adjustSoilAfterburn()` | src/Ground.cpp:1694 | Removes snow and the emptied organic layers, turns the remaining fibric layers into humic layers, recomputes humic thickness from carbon. Called at src/Cohort.cpp:809 |
| 9 | `Soil_Bgc::assignCarbonLayer2BdMonthly()`, `Cohort::assignSoilBd2pfts_monthly()` | called at src/Cohort.cpp:812, src/Cohort.cpp:815 | Copy the adjusted layers back into the data structures |
| 10 | resets in `updateMonthly_Fir` | src/Cohort.cpp:818-824 | `cd.yrsdist = 0`, `cd.mthsdist = 0`, re-read snow and soil dimensions from the ground, recompute fine root fractions |

Steps 6 to 10 run only in a month where `should_ignite` returned true (src/Cohort.cpp:778).

### Routines of `FirData` that nothing calls

`FirData::beginOfMonth()` (src/FireData.cpp:53) has a declaration (include/FireData.h:37) and a definition, and `git grep beginOfMonth` over `src` and `include` finds no call on a `FirData` object. `FirData::endOfYear()` is an empty body (src/FireData.cpp:69-71). `FirData::report_to_string(msg)` (src/FireData.cpp:14) is used only for debug logging inside `burn` (src/WildFire.cpp:184, src/WildFire.cpp:187, src/WildFire.cpp:193).

## Data members of `WildFire`

| Member | Declared | Meaning in the code |
|---|---|---|
| `fri` | include/WildFire.h:87 | Fire return interval, an integer read from variable `fri` (src/WildFire.cpp:46). Unit not stated in the C++ source; it is compared with the year index (src/WildFire.cpp:152) |
| `fri_jday_of_burn` | include/WildFire.h:88 | Day of year of the interval fire (src/WildFire.cpp:48); converted to a month with `temutil::doy2month` (src/WildFire.cpp:153) |
| `fri_area_of_burn` | include/WildFire.h:89 | Area of the interval fire (src/WildFire.cpp:49); used only in the fallback branch of the burn-depth rule (src/WildFire.cpp:571) |
| `fri_severity` | include/WildFire.h:90 | Severity class of the interval fire (src/WildFire.cpp:47) |
| `slope`, `asp`, `elev` | include/WildFire.h:91-93 | Cell slope, aspect and elevation (src/WildFire.cpp:61-63). `slope` and `asp` enter the fallback burn-depth regressions (src/WildFire.cpp:590-594); `elev` is stored and not read again in `WildFire.cpp` |
| `fri_derived` | include/WildFire.h:95 | True in the pre-run, equilibrium and spin-up stages, false in transient and scenario (src/WildFire.cpp:149, src/WildFire.cpp:161) |
| `exp_burn_mask`, `exp_jday_of_burn`, `exp_fire_severity`, `exp_area_of_burn` | include/WildFire.h:97-100 | One value per year of the explicit fire file (src/WildFire.cpp:55-58) |
| `firpar` | include/WildFire.h:104 | The fire parameters, a `firepar_bgc` structure (include/parameters.h:262-285) |
| `r_live_cn`, `r_dead2ag_cn`, `r_burn2ag_cn` | include/WildFire.h:107-109 | Surviving, killed and combusted fractions of the PFT being processed |
| `folb` | include/WildFire.h:106 | Declared as "Fraction of OL burned" but never assigned: `getBurnOrgSoilthick` declares a local variable of the same name (src/WildFire.cpp:563) |

## The fire input files as the fire code reads them

Paths come from three keys of the `IO` block of the configuration: `fri_fire_file`, `hist_exp_fire_file` and `proj_exp_fire_file` (src/ModelData.cpp:95-97; config/config.js:20-22).

| File key | Variable | Read as | Read at |
|---|---|---|---|
| `fri_fire_file` | `fri` | one `int` per pixel | src/WildFire.cpp:46 |
| `fri_fire_file` | `fri_severity` | one `int` per pixel | src/WildFire.cpp:47 |
| `fri_fire_file` | `fri_jday_of_burn` | one `int` per pixel | src/WildFire.cpp:48 |
| `fri_fire_file` | `fri_area_of_burn` | one `int` per pixel | src/WildFire.cpp:49 |
| `hist_exp_fire_file`, later `proj_exp_fire_file` | `exp_burn_mask` | `int` time series | src/WildFire.cpp:55, src/WildFire.cpp:72 |
| same | `exp_fire_severity` | `int` time series | src/WildFire.cpp:56, src/WildFire.cpp:73 |
| same | `exp_jday_of_burn` | `int` time series | src/WildFire.cpp:57, src/WildFire.cpp:74 |
| same | `exp_area_of_burn` | `int64_t` time series | src/WildFire.cpp:58, src/WildFire.cpp:75 |

The scalars are read with `temutil::get_scalar` and the series with `temutil::get_timeseries` (src/TEMUtilityFunctions.cpp:448, src/TEMUtilityFunctions.cpp:535). The explicit series are indexed by the year index of the stage, so element 0 is the first year of the transient or scenario stage (src/WildFire.cpp:164-165, with `run_years(0, ...)` at src/TEM.cpp:853 and src/TEM.cpp:916).

The header comment of the class describes the intent: the interval approach gives the same fire every time it recurs, the explicit approach gives a time series that may come from sample data, from the ALFRESCO model or from historical data (include/WildFire.h:60-85). The units of the area variables are not stated in the C++ source; one comment in the regression says "AOB in km-2" (src/WildFire.cpp:591) and a threshold comment reads the interval area as a percentage, "less that 1% of the area burned" (src/WildFire.cpp:571).

## Where the code and its comments or labels disagree

These are readings of the pinned source, not results of running the model. Each is detailed on the page named.

1. Severity indexes two tables differently. The vegetation tables use `severity - 1` (src/WildFire.cpp:512-513, src/WildFire.cpp:518-525); the organic layer table uses the severity value itself (src/WildFire.cpp:567, src/WildFire.cpp:585). A severity of 5 therefore reads element 5 of an array of `NUM_FSEVR = 5` elements (include/parameters.h:265, include/cohortconst.h:15). See [fire_occurrence_and_effects.md](fire_occurrence_and_effects.md) and [../02_parameters/cmt_firepar.md](../02_parameters/cmt_firepar.md).
2. Dead root nitrogen is added to a carbon pool. The comment says dead below-ground N is "put into original layer", and the statement adds it to `somcr`, the chemically resistant carbon pool (src/WildFire.cpp:389-396).
3. The standing dead values of a PFT with no cover are inherited from the previous PFT. `veg_2_dead_C` and `veg_2_dead_N` are declared before the PFT loop (src/WildFire.cpp:320-321), assigned only inside the cover test (src/WildFire.cpp:348-349), and written to every PFT after that test closes (src/WildFire.cpp:413-425).
4. The combusted old standing dead appears in no emission flux. `comb_deadc` enters only the retained share (src/WildFire.cpp:429), and the vegetation emission is `comb_vegc - reta_vegc` (src/WildFire.cpp:452).
5. The nitrogen return is gated by `cd->fri` in the soil code (src/Soil_Bgc.cpp:202), a member declared at include/CohortData.h:46 for which `git grep -n "\bfri\b" -- src include` finds no assignment. The interval that `WildFire` reads is a different member (include/WildFire.h:87).
6. Seven yearly fire outputs and yearly `ROLB` are written from `cohort.fd`, which `updateMonthly_Fir` clears at the end of every month (src/Cohort.cpp:832), before the yearly output call (src/Runner.cpp:116). See [fire_parameters_and_outputs.md](fire_parameters_and_outputs.md).
7. `FirData::useseverity` is set to false twice and printed once and never read as a condition (src/FireData.cpp:7, src/FireData.cpp:17, src/FireData.cpp:38); the configuration key that would have fed the `ModelData` flag of the same name is commented out (src/ModelData.cpp:132, config/config.js:132).
8. The header comment of the parameter file describes a different file: "soil microbial activity (BGC) parameters and default initial conditions" (parameters/cmt_firepar.txt:2).

## The `FirData` container through one year

`FirData` holds six small structures (include/FireData.h:25-32):

| Member | Type | Fields | Declared |
|---|---|---|---|
| `fire_soid` | `soidiag_fir` | `burnthick`, `rolb` | include/diagnostics.h:248-252 |
| `fire_v2a` | `veg2atm_fir` | `orgc`, `orgn` | include/fluxes.h:307-311 |
| `fire_v2soi` | `veg2soi_fir` | `abvc`, `abvn`, `blwc`, `blwn` | include/fluxes.h:313-319 |
| `fire_v2dead` | `veg2dead_fir` | `vegC`, `strN` | include/fluxes.h:322-326 |
| `fire_soi2a` | `soi2atm_fir` | `orgc`, `orgn` | include/fluxes.h:301-305 |
| `fire_a2soi` | `atm2soi_fir` | `orgn` | include/fluxes.h:296-299 |

Every field defaults to `UIN_D`, which is 0.0 (include/errorcode.h:41). There is one `FirData` object per runner, `chtfd` (include/Runner.h:95, src/Runner.cpp:45), handed to the cohort as `fd` (src/Runner.cpp:48, src/Cohort.cpp:215-218), and the cohort keeps twelve copies for output (include/Cohort.h:87).

The sequence in a year with `dsb` on, as the code is written:

1. Month index 0: `beginOfYear` zeroes the burn thickness and the emission and return fluxes (src/Cohort.cpp:773-775, src/FireData.cpp:57-67).
2. Each month: if a fire is due, `burn` first clears `fd` and then fills it (src/WildFire.cpp:186, src/WildFire.cpp:444-466).
3. Each month, fire or not: `fd` is copied to `year_fd[midx]` and cleared, except for `fire_a2soi` (src/Cohort.cpp:831-832, src/FireData.cpp:37-47).
4. Each month, in the soil nitrogen code of the following months: one twelfth of `fire_a2soi.orgn` is taken as organic nitrogen input while the gate of src/Soil_Bgc.cpp:202 holds.
5. Once `mthsdist` reaches twelve times the fire return interval, `fire_a2soi.orgn` is set to zero (src/Cohort.cpp:770-772).

Because of step 3, a fire's fluxes live in `year_fd` for the month of the fire only, and `fd` itself holds zeros between fires apart from the nitrogen return flux.

With `dsb` off, `updateMonthly_Fir` is not called (src/Cohort.cpp:403-406), so none of the steps above run and `year_fd` is not refreshed in that stage.

## Terms used on these pages

| Term | Meaning here |
|---|---|
| FRI | Fire return interval, the member `fri`; the source also writes "fire recurrence interval" (src/WildFire.cpp:127) |
| Explicit fire | A fire given year by year in the explicit fire file through `exp_burn_mask` |
| Severity | An integer class read from input. The source lists the ALFRESCO classes as 0 no burning, 1 low, 2 moderate, 3 high with low surface, 4 high with high surface (src/WildFire.cpp:502-507), and a later comment doubts that numbering (src/WildFire.cpp:549) |
| `bd[ip]`, `bdall` | Biogeochemistry data of PFT `ip` and of the whole cohort (include/WildFire.h:116-117) |
| `fd` | The `FirData` object of the current month (include/WildFire.h:114, include/Cohort.h:88) |
| `year_fd[12]` | The twelve monthly copies of `fd` kept by the cohort for output (include/Cohort.h:87) |
| Organic layer types | Soil layer type 0 moss, 1 shallow peat, 2 deep peat, 3 mineral (src/WildFire.cpp:209) |
| `dsb` | The per-stage disturbance module switch, member `dsbmodule` (include/ModelData.h:170) |
