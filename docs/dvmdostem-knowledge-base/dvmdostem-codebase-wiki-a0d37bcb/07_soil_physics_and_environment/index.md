**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** Index of the soil thermal, hydrology, snow and canopy environment topic: what it covers, its pages, the daily call order, and every routine of the eight source files with one line each.
**Last verified:** 2026-11-19

# Soil physics and environment: index

## 1. What this topic covers

This topic documents the physical environment that DVM-DOS-TEM computes each day and hands to its monthly carbon and nitrogen code: the temperature of the snow, soil and rock column, the position of freezing and thawing fronts, soil water and ice, the snowpack, and the canopy radiation and water balance.

The source files are:

| File | Lines | Role |
|---|---|---|
| `src/Soil_Env.cpp` | 1,377 | driver of the daily ground thermal step and the daily soil water step; runoff, water table, soil evaporation, root uptake factor |
| `src/Stefan.cpp` | 784 | freezing and thawing front positions, frozen fraction, ice and liquid partition |
| `src/TemperatureUpdator.cpp` | 657 | layer temperatures between the surface, the fronts and the column bottom |
| `src/CrankNicholson.cpp` | 189 | the tridiagonal sweeps used by the temperature update, and a Thomas solver used by Richards |
| `src/Richards.cpp` | 496 | percolation and lateral drainage |
| `src/Snow_Env.cpp` | 357 | the daily snow mass step |
| `src/SoilParent_Env.cpp` | 74 | initial and restart state of rock layers |
| `src/Vegetation_Env.cpp` | 393 | canopy radiation, interception, evaporation, transpiration |

It also documents every parameter of `parameters/cmt_envground.txt` and `parameters/cmt_envcanopy.txt` from the side of the code that uses them.

Layer thermal and hydraulic property functions live in `src/Layer.cpp`, `src/SoilLayer.cpp`, `src/SnowLayer.cpp`, `src/MossLayer.cpp`, `src/OrganicLayer.cpp`, `src/MineralLayer.cpp` and `src/ParentLayer.cpp`. They are cited on the pages here where an equation needs them; the layer structure itself (creation, splitting and merging of soil horizons) belongs to the ground structure topic.

## 2. Pages

| Page | Covers |
|---|---|
| `soil_temperature_and_freeze_thaw.md` | the n-factor surface boundary, sub-stepping, the Stefan front algorithm, the temperature solver and its boundary conditions, thermal conductivity and heat capacity by layer type, active layer depth, the root-zone thaw flag |
| `soil_hydrology.md` | drainage layer, water reaching the ground, soil evaporation, water table, runoff, ponding and infiltration, root water uptake, the Richards solution and its fallbacks, lateral drainage, liquid bounds, the moisture scalars used by the carbon and nitrogen code |
| `snow.md` | rain and snow split, accumulation, melt, sublimation, albedo, density and compaction, layer management, outputs |
| `canopy_environment.md` | canopy radiation, interception, stomatal conductance, Penman-Monteith, evaporation and transpiration, potential and actual evapotranspiration, what reaches GPP |
| `environment_parameters.md` | every line of `cmt_envground.txt` (41) and `cmt_envcanopy.txt` (12): member, units, where used, and which are read but unused |

## 3. Daily call order

All of this is driven from the day loop of `Cohort::updateMonthly_Env` (src/Cohort.cpp:480). In order, for each day:

| # | Call | Where |
|---|---|---|
| 1 | choose the n-factor (summer or winter) | src/Cohort.cpp:501-505 |
| 2 | load the day's climate into the environment data | src/Cohort.cpp:520 |
| 3 | zero daily ground diagnostics, including snowmelt | src/Cohort.cpp:524 |
| 4 | per PFT: soil water factor `btran` from `soilenv.getSoilTransFactor` | src/Cohort.cpp:542-544 |
| 5 | per PFT: `vegenv[ip].updateRadiation`, then `vegenv[ip].updateWaterBalance` | src/Cohort.cpp:563-564 |
| 6 | community root fraction and community transpiration | src/Cohort.cpp:568-600 |
| 7 | `soilenv.updateDailyGroundT`: fronts, then temperatures | src/Cohort.cpp:630 |
| 8 | `snowenv.updateDailyM`: snow mass | src/Cohort.cpp:632 |
| 9 | `ground.setDrainL`: drainage layer | src/Cohort.cpp:638 |
| 10 | `soilenv.updateDailySM`: soil water | src/Cohort.cpp:639 |
| 11 | `soilenv.retrieveDailyTM`: copy layer state to the environment data | src/Cohort.cpp:647 |
| 12 | evapotranspiration totals `eet` and `pet` | src/Cohort.cpp:656, 1158-1180 |

The canopy step (5) therefore sees the soil state of the previous day, the thermal step (7) precedes the snow step (8), and the water step (10) comes last.

Parameters are copied into the objects once, in `snowenv.initializeParameter()` and `soilenv.initializeParameter()` (src/Cohort.cpp:257-258) and `vegenv[ip].initializeParameter()` (src/Cohort.cpp:246).

## 4. Routines by file

### 4.1 `src/Soil_Env.cpp`

| Routine | Line | What it does |
|---|---|---|
| `Soil_Env::Soil_Env` | 37 | sets the maximum surface ponding to 4.0 mm |
| `initializeParameter` | 44 | copies `psimax`, `evapmin`, `nfactor_s`, `nfactor_w`, `drainmax`, `rtdp4gdd` into `envpar` |
| `initializeState` | 53 | cold-start temperature, water, frozen state and initial fronts |
| `set_state_from_restartdata` | 208 | soil temperature, liquid, ice and frozen state from restart data |
| `updateDailyGroundT` | 250 | the daily thermal step: surface temperature, sub-steps, fronts, temperatures, derived quantities |
| `updateDailySurfFlux` | 315 | soil surface reflected shortwave and soil evaporation |
| `updateDailySoilThermal4Growth` | 362 | root-zone mean temperature and the daily thaw flag |
| `updateLayerStateAfterThermal` | 415 | unfrozen column thickness, bottom temperature, daily frozen-bottom flag |
| `retrieveDailyFronts` | 440 | fronts to the environment data; daily `ald` and `alc` |
| `updateDailySM` | 491 | the daily water step: uptake, runoff, ponding, infiltration, Richards or fallback |
| `getPenMonET` | 668 | Penman-Monteith rate (same formula as the canopy copy) |
| `getEvaporation` | 700 | soil evaporation from potential rate and days since rain |
| `getWaterTable` | 748 | water table depth from layer saturation, threshold 0.90 |
| `getRunoff` | 818 | surface runoff from saturated fraction and mean saturation |
| `getSoilTransFactor` | 862 | per-PFT soil water factor `btran` and effective root fractions |
| `checkSoilLiquidWaterValidity` | 948 | redistributes liquid to keep each layer between its effective limits |
| `retrieveDailyTM` | 1141 | copies layer temperature, water and diagnostics to the daily environment data |
| `setGround`, `setCohortLookup`, `setCohortData`, `setEnvData` | 1244-1260 | pointer setters; `setGround` also wires the Stefan and temperature objects |
| `getInflFrozen` | 1269 | infiltration into frozen soil; under the banner "NOT used", no caller |
| `updateLayerTemp5Lat` | 1350 | latent heat warming by infiltration; called only from `getInflFrozen` |

### 4.2 `src/Stefan.cpp`

| Routine | Line | What it does |
|---|---|---|
| `setGround` | 9 | pointer setter |
| `initpce` | 13 | zeroes the phase-change energy of every layer |
| `updateFronts` | 23 | one top-down pass: degree seconds, walk down, merge front, update states and water |
| `meltingSnowLayer` | 118 | full or partial melt of one snow layer |
| `processNewFrontSoilLayerDown` | 165 | new front depth in one soil layer, moving or sweeping existing fronts |
| `frontsDequeDown` | 279 | inserts a downward-moving front into the front deques |
| `processNewFrontSoilLayerUp` | 343 | bottom-up counterpart; no caller |
| `frontsDequeUp` | 459 | bottom-up counterpart; no caller |
| `getDegSecNeeded` | 523 | degree seconds to freeze or thaw a thickness |
| `getPartialDepth` | 540 | analytic partial depth; only referenced in commented-out lines |
| `prepareBottomDriving` | 556 | bottom driving temperature; no caller |
| `combineExtraFronts` | 624 | removes the closest pair of fronts while more than `MAX_NUM_FNT` exist |
| `updateLayerFrozenState` | 659 | `frozen` and `frozenfrac` of every layer from the fronts |
| `updateWaterAfterFront` | 754 | ice and liquid split by frozen fraction; phase-change energy |

### 4.3 `src/TemperatureUpdator.cpp`

| Routine | Line | What it does |
|---|---|---|
| `warn_bad_tld` | 15 | logs a warning for a NaN or missing result |
| `TemperatureUpdator::TemperatureUpdator` | 24 | step limits, tolerance 0.01, minimum node thickness 0.01, near-zero constant 0.01 |
| `updateTemps` | 36 | splits the column at the fronts and solves each segment |
| `processColumnNofront` | 132 | whole column, surface to bottom |
| `processAboveFronts` | 196 | surface to the first front |
| `processBetweenFronts` | 298 | between two consecutive fronts |
| `processBelowFronts` | 425 | last front to the column bottom |
| `iterate` | 521 | adaptive stepping over one unit of time |
| `updateOneTimeStep` | 601 | accepts or rejects one step |
| `updateOneIteration` | 639 | one solver pass and the 0.01 degree change test |
| `setGround` | 655 | pointer setter |

Declared in `include/TemperatureUpdator.h` without a definition in `src/`: `interpolate4Invalid` (line 38) and `adjustTempsWithFrozenState` (line 41).

### 4.4 `src/CrankNicholson.cpp`

| Routine | Line | What it does |
|---|---|---|
| `geBackward` | 13 | bottom-up elimination building the `s` and `e` arrays |
| `geForward` | 53 | top-down elimination; no caller |
| `cnForward` | 89 | top-down substitution giving the new temperatures |
| `cnBackward` | 101 | bottom-up substitution; no caller |
| `tridiagonal` | 113 | Thomas algorithm; used by Richards when fewer than two layers are active |

An older version of `tridiagonal` remains as a comment block (src/CrankNicholson.cpp:140-189).

### 4.5 `src/Richards.cpp`

| Routine | Line | What it does |
|---|---|---|
| `Richards::Richards` | 11 | day length, minimum sub-step 10 s, tolerances 0.1 and 0.01, ice impedance 6 |
| `update` | 29 | percolation by adaptive sub-steps, then lateral drainage |
| `prepareSoilColumn` | 283 | fills per-layer arrays and counts active layers |
| `computeHydraulicProperties` | 325 | saturation, ice impedance, conductivity, matric potential and derivatives |
| `computeMoistureFluxesAndDerivs` | 360 | fluxes between layers and their derivatives |
| `computeLHS` | 404 | tridiagonal coefficients |
| `computeRHS` | 430 | forcing term |
| `clearRichardsArrays` | 447 | zeroes all arrays |

Declared in `include/Richards.h` without a definition in `src/`: `setCohortData` (line 39) and `setEnvData` (line 40).

### 4.6 `src/Snow_Env.cpp`

| Routine | Line | What it does |
|---|---|---|
| `updateDailyM` | 9 | the daily snow mass step |
| `updateDailySurfFlux` | 78 | snow surface reflected shortwave and sublimation |
| `getAlbedoVis` | 128 | temperature-dependent snow albedo |
| `getAlbedoNir` | 144 | returns the visible albedo |
| `meltSnowLayersAfterT` | 154 | collects liquid in snow layers as melt |
| `updateSnowEd` | 188 | copies snow state to the environment data; zeroes soil surface fluxes under snow |
| `initializeParameter` | 231 | copies `snwalbmax` and `snwalbmin` |
| `initializeNewSnowState` | 236 | state of a newly created top snow layer |
| `set_state_from_restartdata` | 255 | snow temperature and ice from restart data |
| `getSublimation` | 290 | sublimation from absorbed radiation, capped by snow water |
| `checkSnowLayersT` | 324 | resets warm snow layers to -0.01; no caller |
| `setGround`, `setCohortLookup`, `setCohortData`, `setEnvData` | 341-355 | pointer setters |

### 4.7 `src/SoilParent_Env.cpp`

| Routine | Line | What it does |
|---|---|---|
| `initializeState` | 6 | rock layers: no water, temperature -1 |
| `set_state_from_restartdata` | 28 | rock temperatures from restart data |
| `retrieveDailyTM` | 52 | would copy the last soil layer's temperature to every rock entry; not called from `Cohort.cpp` |
| `setEnvData`, `setGround` | 67-73 | pointer setters |

### 4.8 `src/Vegetation_Env.cpp`

| Routine | Line | What it does |
|---|---|---|
| `initializeParameter` | 36 | copies ten canopy parameters into `envpar` |
| `initializeState` | 50 | canopy water and snow stores from the parameter file |
| `set_state_from_restartdata` | 55 | canopy stores from restart data |
| `updateRadiation` | 61 | reflected, absorbed and transmitted shortwave; PAR; light multiplier |
| `updateWaterBalance` | 83 | interception, evaporation, transpiration, their potential forms, sublimation, drip |
| `getPenMonET` | 238 | Penman-Monteith rate |
| `getCanopySubl` | 270 | canopy snow sublimation |
| `getLeafStomaCond` | 299 | stomatal conductance from light, vapour pressure deficit, temperature and soil water |
| `getRainInterception` | 343 | rain interception from literal coefficients |
| `getSnowInterception` | 364 | snow interception from `iscoef` and leaf area |
| `setCohortLookup`, `setEnvData`, `setFirData` | 383-393 | pointer setters |

## 5. Findings worth knowing before reading further

Each is documented with its evidence on the page named.

| Finding | Page |
|---|---|
| The n-factor choice tests a temperature variable that is assigned later in the same loop iteration, so it lags a day | `soil_temperature_and_freeze_thaw.md`, section 2 |
| The `meltsnow` flag of the thermal step reads a melt value zeroed earlier the same day | `soil_temperature_and_freeze_thaw.md`, section 3 |
| The front layer temperature is set from the frozen fraction, not solved | `soil_temperature_and_freeze_thaw.md`, section 6.2 |
| Bottom-up front code exists and is not called | `soil_temperature_and_freeze_thaw.md`, section 5.7 |
| `Richards` holds its own `EnvData` object, so its early-return branch does not change the cohort's ponding or runoff | `soil_hydrology.md`, section 11 |
| A unit-conversion loop over `root_water_up` runs one element past the declared array length | `soil_hydrology.md`, section 8 |
| Potential soil evaporation is never assigned, so PET omits it while EET includes actual soil evaporation | `soil_hydrology.md`, section 4; `canopy_environment.md`, section 5 |
| Rain interception ignores both leaf area and the parameter `ircoef` | `canopy_environment.md`, section 3.2 |
| Snow albedo below -10 degrees is a literal 0.9, above the shipped `snwalbmax` | `snow.md`, section 6 |
| 25 of the 41 lines of `cmt_envground.txt` and 1 of the 12 lines of `cmt_envcanopy.txt` do not affect a run | `environment_parameters.md` |
