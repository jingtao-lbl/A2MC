**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** The exact order of operations within a year, within a month and within a day, as numbered sequences with the routine and `file:line` of each step, and which steps each module switch (`env`, `bgc`, `nfeed`, `avlnflg`, `baseline`, `dsb`, `dsl`, `dyn_lai`) removes.
**Last verified:** 2026-11-18

# Time step order

## The three nested loops

The model has three time steps, nested in two routines.

| Loop | Where it is | Range |
|---|---|---|
| Year | `Runner::run_years`, `for (int iy = start_year; iy < end_year; ++iy)` | `src/Runner.cpp:59` |
| Month | `Runner::run_years`, `for (int im = 0; im < 12; ++im)` | `src/Runner.cpp:96` |
| Day | `Cohort::updateMonthly_Env`, `for(int id = 0; id < dinmcurr; id++)` | `src/Cohort.cpp:480` |

The month index `im` (called `currmind` inside the cohort) runs from 0 for January to 11 for December. The number of days in the month, `dinmcurr`, is `DINM[im]` (`src/Runner.cpp:99`), a fixed table with 28 days for February (`include/timeconst.h:6`); there is no leap year. The day of the year is `DOYINDFST[month] + day`, zero-based, so it runs from 0 to 364 (`src/TEMUtilityFunctions.cpp:108-110`, `include/timeconst.h:7`).

There is no separate yearly routine in `Cohort`. Every yearly operation is a branch inside the monthly routine on `currmind == 0` (start of year) or `currmind == 11` (end of year). The sequences below mark these branches as **[January only]** and **[December only]**.

## Sequence 1: one year (`Runner::run_years`)

For each year `iy` of a stage (`src/Runner.cpp:55-123`):

1. **Prepare the daily driving data of the year.** `cohort.climate.prepare_daily_driving_data(iy, stage)` for the pre-run and equilibrium stages (`src/Runner.cpp:64-67`) and for the transient and scenario stages (`src/Runner.cpp:74-77`). The spin-up stage passes `iy%30`, so it cycles through the first 30 years of the climate record; the source marks the constant with "FIX - 30 should not be hardcoded" (`src/Runner.cpp:69-72`).
2. **Calibration hooks, only in calibration mode.** Write the daily drivers for debugging, run pre-configured directives, and check for an interrupt signal (`src/Runner.cpp:80-92`).
3. **Twelve months.** For each month: `cohort.updateMonthly(iy, im, DINM[im], stage)` (`src/Runner.cpp:99`; Sequence 2 below), then `monthly_output(iy, im, stage, end_year)` (`src/Runner.cpp:101`), then a check of the per-cell wall-clock limit that throws `temutil::CellTimeExceeded` when `md.cell_timelimit` is positive and exceeded (`src/Runner.cpp:105-111`).
4. **Yearly output.** `yearly_output(iy, stage, start_year, end_year)` (`src/Runner.cpp:116`).

Output is therefore written after the whole month, or the whole year, has been computed and accumulated, never in the middle of a step.

## Sequence 2: one month (`Cohort::updateMonthly`)

`Cohort::updateMonthly(yrcnt, currmind, dinmcurr, stage)` is at `src/Cohort.cpp:363-426`.

1. **[January only] Reset the yearly dimension accumulators.** `cd.beginOfYear()` (`src/Cohort.cpp:371-373`, `src/CohortData.cpp:81-136`).
2. **Reset the monthly snow dimension accumulators.** `cd.beginOfMonth()` (`src/Cohort.cpp:376`, `src/CohortData.cpp:139-151`).
3. **Environmental module, if `env` is on.** `updateMonthly_Env(currmind, dinmcurr)` (`src/Cohort.cpp:377-389`). This contains the whole daily loop; see Sequence 3.
4. **Vegetation dimension.** `updateMonthly_DIMveg(currmind, md->get_dynamic_lai_module())` (`src/Cohort.cpp:392`). Always called; see Sequence 4.
5. **Ground dimension.** `updateMonthly_DIMgrd(currmind, md->get_dslmodule())` (`src/Cohort.cpp:393`). Always called; see Sequence 5.
6. **Biogeochemical module, if `bgc` is on.** `updateMonthly_Bgc(currmind)` (`src/Cohort.cpp:395-401`). See Sequence 6.
7. **Disturbance module, if `dsb` is on.** `updateMonthly_Dsb(yrcnt, currmind, stage)` (`src/Cohort.cpp:403-406`), which only calls `updateMonthly_Fir` (`src/Cohort.cpp:756-762`); a flood disturbance is a commented-out placeholder (`src/Cohort.cpp:761`). See Sequence 7.
8. **Accumulate the monthly dimensions into yearly ones.** `cd.endOfMonth()`, which also increments the months since disturbance `mthsdist` (`src/Cohort.cpp:409`, `src/CohortData.cpp:174-213`).
9. **Recompute the soil pool sums.** `this->bdall->soil_updatePools(currmind)` (`src/Cohort.cpp:415`). The comment gives the reason: the call "clears m_soid and updates it to the proper summed values from m_sois. This is especially important after fire, because otherwise the model enters the next month's integration with old values" (`src/Cohort.cpp:411-414`).
10. **[December only] Close the year for the dimensions.** `cd.endOfYear()`, which increments the years since disturbance `yrsdist` and pushes the year's phenology values onto the four ten-year queues (`src/Cohort.cpp:417-421`, `src/CohortData.cpp:215-249`).
11. **Synchronize the restart data.** `this->set_restartdata_from_state()` (`src/Cohort.cpp:424`, `src/Cohort.cpp:1383`).

The order of steps 3 to 7 is the order of information flow inside a month: the physical environment of the month is computed first, then the vegetation and soil structure, then carbon and nitrogen using that environment and structure, then fire acting on the pools the biogeochemistry has just produced.

## Sequence 3: the environmental module and its daily loop (`updateMonthly_Env`)

`Cohort::updateMonthly_Env(currmind, dinmcurr)` is at `src/Cohort.cpp:433-694`.

### Before the day loop

1. **Per-PFT accumulator resets.** For every PFT with `cd.m_veg.vegcov[ip] > 0.0`: **[January only]** `ed[ip].atm_beginOfYear()`, `veg_beginOfYear()`, `grnd_beginOfYear()` (`src/Cohort.cpp:454-458`); then every month `ed[ip].atm_beginOfMonth()`, `veg_beginOfMonth()`, `grnd_beginOfMonth()` (`src/Cohort.cpp:460-462`).
2. **Pixel accumulator resets.** **[January only]** `edall->atm_beginOfYear()`, `veg_beginOfYear()`, `grnd_beginOfYear()` (`src/Cohort.cpp:467-471`); then every month the three `beginOfMonth` routines of `edall` (`src/Cohort.cpp:473-475`).

### For each day `id` of the month

3. **Day of year and day length.** `doy = temutil::day_of_year(currmind, id)` and `daylength = temutil::length_of_day(this->lat, doy)` (`src/Cohort.cpp:481`, `src/Cohort.cpp:488`).
4. **Choose the n-factor.** `edall->d_soid.nfactor` is set to the summer value `soilenv.envpar.nfactor_s`, and replaced by the winter value `soilenv.envpar.nfactor_w` when `tdrv <= 0.0` (`src/Cohort.cpp:501-505`). See the first observation below about `tdrv`.
5. **Load the day's climate into the pixel container.** `this->edall->update_from_climate(climate, currmind, id)` (`src/Cohort.cpp:520`). It copies carbon dioxide, air temperature, rainfall, snowfall, precipitation (rain plus snow), photosynthetically active radiation, incoming radiation, vapor pressure, saturated vapor pressure and vapor pressure deficit of that day, and updates the days-since-rain counter (`src/EnvData.cpp:858-879`).
6. **Start-of-day resets.** `cd.beginOfDay()` copies the monthly vegetation and soil dimensions to the daily ones (`src/Cohort.cpp:523`, `src/CohortData.cpp:154-159`); `edall->grnd_beginOfDay()` and `ed[ip].grnd_beginOfDay()` for all ten PFT slots zero the snow melt, the potential soil evaporation and the per-layer root uptake fractions (`src/Cohort.cpp:524-527`, `src/EnvData.cpp:349-357`).
7. **Give the atmosphere to every PFT.** `assignAtmEd2pfts_daily()` (`src/Cohort.cpp:529`, `src/Cohort.cpp:1044-1052`).
8. **Canopy processes, per active PFT** (`src/Cohort.cpp:531-566`). For a vascular PFT, the soil moisture limitation of transpiration `ed[ip].d_vegd.btran` is computed by `soilenv.getSoilTransFactor` from the PFT's root fractions on the soil layers (`src/Cohort.cpp:533-544`, `src/Soil_Env.cpp:862`). For a non-vascular PFT, `btran` is 1 when relative humidity is at least 0.60 or the liquid saturation of the top soil layer is above 0.60, and 0 otherwise; the comment says this "needs further algorithm development" (`src/Cohort.cpp:551-560`). Then `vegenv[ip].updateRadiation(...)` and `vegenv[ip].updateWaterBalance(daylength, ...)` are called with the monthly leaf area index and foliage cover (`src/Cohort.cpp:563-564`, `src/Vegetation_Env.cpp:61`, `src/Vegetation_Env.cpp:83`).
9. **Effective root fraction and weighted transpiration of the pixel.** The per-layer effective root fraction `edall->d_soid.r_e_i[il]` is the average of the per-PFT values weighted by transpiration times foliage cover, and `weighted_veg_tran` is the sum over PFTs of transpiration times foliage cover; the comments cite CLM3 equations 7.82 and 7.81 (`src/Cohort.cpp:568-603`).
10. **Sum the canopy members of all PFTs into the pixel.** `getEd4allveg_daily()` and `getSoilTransfactor4all_daily()` (`src/Cohort.cpp:610`, `src/Cohort.cpp:613`).
11. **Set the driving temperature.** `tdrv = edall->d_atms.ta` (`src/Cohort.cpp:620`).
12. **Ground temperature.** `soilenv.updateDailyGroundT(tdrv, daylength)`: snow and soil temperature including snow melt and soil water phase change (`src/Cohort.cpp:630`, `src/Soil_Env.cpp:250`). The comment explains the order: the thermal process treats snow and soil as one continuous column and "is carried out before hydrological process" (`src/Cohort.cpp:623-629`).
13. **Snow water and thickness.** `snowenv.updateDailyM(tdrv)`, "must be done after 'T' because of melting" (`src/Cohort.cpp:631-632`, `src/Snow_Env.cpp:9`). The day's snow water equivalent and snow thickness are stored for daily output (`src/Cohort.cpp:634-635`).
14. **Drainage layer.** `ground.setDrainL()` (`src/Cohort.cpp:638`, `src/Ground.cpp:1898`).
15. **Soil moisture.** `soilenv.updateDailySM(weighted_veg_tran)` (`src/Cohort.cpp:639`, `src/Soil_Env.cpp:491`). Per-layer root water uptake and percolation are stored for daily output (`src/Cohort.cpp:641-644`).
16. **Copy the layer values into the pixel container.** `soilenv.retrieveDailyTM(ground.toplayer, ground.lstsoill)` (`src/Cohort.cpp:647`, `src/Soil_Env.cpp:1141`), then `getEd4allgrnd_daily()` for the freezing and thawing fronts (`src/Cohort.cpp:651`).
17. **Give the ground to every PFT.** `assignGroundEd2pfts_daily()` (`src/Cohort.cpp:654`).
18. **Evapotranspiration of the land.** `getEd4land_daily()` (`src/Cohort.cpp:656`, `src/Cohort.cpp:1158-1180`).
19. **Snow dimension.** `ground.retrieveSnowDimension(&cd.d_snow)`, written twice on consecutive lines (`src/Cohort.cpp:660-661`).
20. **Accumulate the day into the month.** `cd.endOfDay(dinmcurr)` first, "because it's needed below" (`src/Cohort.cpp:663`). Then for every active PFT `ed[ip].atm_endOfDay(dinmcurr, id)`, `veg_endOfDay(dinmcurr)` and `grnd_endOfDay(dinmcurr, doy)` (`src/Cohort.cpp:666-670`), and the same three for `edall` (`src/Cohort.cpp:682-684`).
21. **[Last day of the month only] Accumulate the month into the year.** When `id == dinmcurr-1`: `atm_endOfMonth()`, `veg_endOfMonth(currmind)` and `grnd_endOfMonth()` for every active `ed[ip]` (`src/Cohort.cpp:673-677`) and for `edall` (`src/Cohort.cpp:687-691`).

Canopy water (step 8) is computed before the ground (steps 12 to 15) on the same day, so on a given day the canopy sees the soil moisture left by the previous day, and the soil receives the throughfall and transpiration demand of the current day.

### Two observations on the daily loop

**`tdrv` is read before it is assigned on the first day of every month.** `tdrv` is a local variable of `updateMonthly_Env`, declared without an initial value (`src/Cohort.cpp:478`). The n-factor selection reads it at `src/Cohort.cpp:503`, and it is first assigned at `src/Cohort.cpp:620`, later in the same loop iteration. On day 0 of each call the comparison therefore uses an indeterminate value, and on every later day it uses the air temperature of the previous day, not of the current one. The comment above the selection says "If airtemp is freezing, use winter nfactor" (`src/Cohort.cpp:502`).

**The snow dimension is retrieved twice.** `ground.retrieveSnowDimension(&cd.d_snow)` appears on two consecutive lines (`src/Cohort.cpp:660-661`).

## Sequence 4: vegetation dimension (`updateMonthly_DIMveg`)

`Cohort::updateMonthly_DIMveg(currmind, dynamic_lai_module)` is at `src/Cohort.cpp:836-875`. It runs every month regardless of any switch.

1. **Select the leaf area index mode.** If the `dyn_lai` module switch is on, `veg.update_LAI_from_vegc = md->dynamic_LAI`; otherwise it is `false` (`src/Cohort.cpp:844-852`).
2. **Stand age.** For every active PFT, `cd.m_veg.vegage[ip] = cd.yrsdist`, the years since disturbance; when the age is zero or less, the running maximum of the foliage index `cd.m_vegd.foliagemx[ip]` is reset to 0 (`src/Cohort.cpp:857-865`). The comment says the common age is tentative and "should have more varability based on PFT types" (`src/Cohort.cpp:854-856`).
3. **Phenology.** `veg.phenology(currmind)` (`src/Cohort.cpp:868`, `src/Vegetation.cpp:319`).
4. **Leaf area index.** `veg.updateLai(currmind)`, "this must be done after phenology" (`src/Cohort.cpp:869`, `src/Vegetation.cpp:237`).
5. **Foliage cover, vegetation cover, root fractions.** `veg.updateFpc()`, `veg.updateVegcov()`, `veg.updateFrootfrac()` (`src/Cohort.cpp:872-874`, `src/Vegetation.cpp:256`, `src/Vegetation.cpp:292`, `src/Vegetation.cpp:516`).

The task of this page includes "yearly updates of dynamic vegetation". In the pinned code there is no yearly vegetation routine: the vegetation dimension is updated monthly by the five calls above, and the only yearly vegetation operations are the queue updates of `cd.endOfYear()` (Sequence 2, step 10) and the year-end adjustment of the carbon-to-nitrogen ratio (Sequence 6, step 2).

## Sequence 5: ground dimension (`updateMonthly_DIMgrd`)

`Cohort::updateMonthly_DIMgrd(currmind, dslmodule)` is at `src/Cohort.cpp:878-925`. It runs every month; the part that changes the soil structure runs once a year.

1. **Copy the soil carbon of `bdall` onto the layers.** `soilbgc.assignCarbonBd2LayerMonthly()` (`src/Cohort.cpp:884`, `src/Soil_Bgc.cpp:56`).
2. **[January only, and only if `dsl` is on] Update the soil structure** (`src/Cohort.cpp:887-912`). The comment explains the frequency: "only update the thickness at begin of year, since it is a slow process" (`src/Cohort.cpp:886`).
   1. `ground.updateOslThickness5Carbon(ground.fstsoill)` recomputes the thickness of the organic layers from their carbon content (`src/Cohort.cpp:889`, `src/Ground.cpp:2028`).
   2. If the community has a non-vascular PFT and the moss type of the ground is not yet set (`ground.moss.type<=0`), the moss type is taken from a non-vascular PFT with cover above zero (`src/Cohort.cpp:895-907`). The variable `prvpft` that the loop compares cover against is initialized to 0.0 and never updated (`src/Cohort.cpp:896`, `src/Cohort.cpp:902`), so the type of the last non-vascular PFT with positive cover is the one kept; a `FIX` comment says the choice "should be refined by at least taking the moss type with the largest percent cover" (`src/Cohort.cpp:900-901`).
   3. `ground.redivideSoilLayers()` splits or combines layers that have become too thick or too thin (`src/Cohort.cpp:909`).
   4. `soilbgc.assignCarbonLayer2BdMonthly()` copies the carbon of the re-divided layers back to `bdall` (`src/Cohort.cpp:911`, `src/Soil_Bgc.cpp:81`).
3. **Copy the layer geometry into the monthly soil dimension.** `ground.retrieveSoilDimension(&cd.m_soil)` (`src/Cohort.cpp:915`, `src/Ground.cpp:1926`).
4. **Redistribute the roots onto the layers.** `getSoilFineRootFrac_Monthly()` (`src/Cohort.cpp:917`).
5. **Set the daily soil dimension.** `cd.d_soil = cd.m_soil`, "soil dimension remains constant in a month" (`src/Cohort.cpp:919`).
6. **Give the soil to every PFT.** `assignSoilBd2pfts_monthly()` (`src/Cohort.cpp:922`).

The yearly soil structure update happens in January before that month's biogeochemistry, using the carbon pools left by the preceding December.

## Sequence 6: biogeochemical module (`updateMonthly_Bgc`)

`Cohort::updateMonthly_Bgc(currmind)` is at `src/Cohort.cpp:699-754`.

1. **[January only] Reset the yearly accumulators.** `veg_beginOfYear()`, `soil_beginOfYear()` and `land_beginOfYear()` for every active `bd[ip]` (`src/Cohort.cpp:702-709`) and for `bdall` (`src/Cohort.cpp:711-713`).
2. **Vegetation, for every active PFT in index order** (`src/Cohort.cpp:717-730`):
   1. `vegbgc[ip].prepareIntegration(md->get_nfeed())` (`src/Cohort.cpp:719`, `src/Vegetation_Bgc.cpp:175`).
   2. `vegintegrator[ip].updateMonthlyVbgc()` integrates the PFT's vegetation pools over the month (`src/Cohort.cpp:720`, `src/Integrator.cpp:193`).
   3. `vegbgc[ip].afterIntegration()` computes the totals over compartments and the per-layer nitrogen extraction (`src/Cohort.cpp:721`, `src/Vegetation_Bgc.cpp:765`).
   4. `bd[ip].veg_endOfMonth(currmind)` accumulates the month into the year (`src/Cohort.cpp:722`, `src/BgcData.cpp:64`).
   5. **[December only]** `vegbgc[ip].adapt_c2n_ratio_with_co2(ed->y_l2a.eet, ed->y_l2a.pet, 0.0, ed->y_atms.co2)` and `bd[ip].veg_endOfYear()` (`src/Cohort.cpp:724-728`, `src/Vegetation_Bgc.cpp:982`). `BgcData::veg_endOfYear` has an empty body (`src/BgcData.cpp:202-203`).
3. **Sum the PFTs into the pixel.** `getBd4allveg_monthly()` (`src/Cohort.cpp:732`), then `bdall->veg_endOfMonth(currmind)` (`src/Cohort.cpp:733`), and **[December only]** `bdall->veg_endOfYear()` (`src/Cohort.cpp:735-737`).
4. **Soil** (`src/Cohort.cpp:742-748`):
   1. `soilbgc.prepareIntegration(md->get_nfeed(), md->get_avlnflg(), md->get_baseline())` (`src/Cohort.cpp:742-743`, `src/Soil_Bgc.cpp:108`).
   2. `soilbgc.clear_del_structs()` (`src/Cohort.cpp:744`, `src/Soil_Bgc.cpp:239`).
   3. `solintegrator.updateMonthlySbgc(MAX_SOI_LAY)` integrates the soil pools over the month for all 22 layer slots (`src/Cohort.cpp:745`, `src/Integrator.cpp:212`).
   4. `soilbgc.afterIntegration()` (`src/Cohort.cpp:746`, `src/Soil_Bgc.cpp:215`).
   5. `bdall->soil_endOfMonth(currmind)` and `bdall->land_endOfMonth()` accumulate the month into the year and compute net ecosystem production (`src/Cohort.cpp:747-748`, `src/BgcData.cpp:281`, `src/BgcData.cpp:51`).
5. **Give the soil to every PFT.** `assignSoilBd2pfts_monthly()` (`src/Cohort.cpp:751`).

Step 3 sits between vegetation and soil on purpose: the soil integration takes the month's litterfall and plant nitrogen uptake from `bdall` as totals already integrated over the month, not as rates evolving with the soil pools. This sequential coupling is described on [integrator.md](integrator.md).

### An observation on the year-end call

At `src/Cohort.cpp:725` the arguments are written `ed->y_l2a.eet`, `ed->y_l2a.pet` and `ed->y_atms.co2`. `ed` is the array `EnvData ed[NUM_PFT]` (`include/Cohort.h:82`), so `ed->` denotes its first element, `ed[0]`. The call is inside the loop over `ip` but does not index by `ip`, so every PFT's carbon-to-nitrogen adjustment receives the yearly evapotranspiration, potential evapotranspiration and carbon dioxide of PFT 0. Whether PFT 0 is active in a given community is decided by its cover; the yearly accumulators of an inactive PFT's `ed` are not reset or accumulated (`src/Cohort.cpp:453`, `src/Cohort.cpp:667`).

The yearly values are complete at this point because the environmental module of December has already run and its last day has closed the year's accumulators (Sequence 3, step 21). If the `env` switch is off they are not updated.

## Sequence 7: fire (`updateMonthly_Fir`)

`Cohort::updateMonthly_Fir(year, midx, stage)` is at `src/Cohort.cpp:765-833`.

1. **Stop the re-deposition of fire-emitted nitrogen after one fire return interval.** If `cd.mthsdist >= fire.getFRI()*12`, `fd->fire_a2soi.orgn` is set to 0 (`src/Cohort.cpp:770-772`).
2. **[January only]** `fd->beginOfYear()` (`src/Cohort.cpp:773-775`).
3. **Test for ignition.** `fire.should_ignite(year, midx, stage)` (`src/Cohort.cpp:778`, `src/WildFire.cpp:139`). If it returns false, nothing more happens before step 5.
4. **If the pixel burns** (`src/Cohort.cpp:780-824`):
   1. `fire.burn(year)` updates the carbon and nitrogen pools of each PFT through `bd`, "but not soil structure" (`src/Cohort.cpp:782-785`, `src/WildFire.cpp:180`).
   2. The burned per-PFT vegetation pools are added to `bdall->m_vegs` (`src/Cohort.cpp:790-803`). Unlike `getBd4allveg_monthly`, this loop does not zero `bdall->m_vegs` first.
   3. `soilbgc.assignCarbonBd2LayerMonthly()`, then `ground.adjustSoilAfterburn()`, then `soilbgc.assignCarbonLayer2BdMonthly()`: the pools go onto the layers, the layer structure is adjusted, and the pools come back (`src/Cohort.cpp:806-812`, `src/Ground.cpp:1694`).
   4. `assignSoilBd2pfts_monthly()` (`src/Cohort.cpp:815`).
   5. The time since disturbance is reset, `cd.yrsdist = 0` and `cd.mthsdist = 0`; the snow and soil dimensions are retrieved; the daily and yearly soil dimensions are set to the monthly one; and the roots are redistributed (`src/Cohort.cpp:818-824`).
5. **Store the month's fire data and clear the working copy.** `year_fd[midx] = *fd; fd->clear();`, "regardless of burn" (`src/Cohort.cpp:830-832`).

## Which steps each module switch removes

The eight switches are members of `ModelData` read through getters (`include/ModelData.h:119-147`, `src/ModelData.cpp:176-262`). Their per-stage values come from the `stage_settings` block of the configuration file (`src/ModelData.cpp:45-49` for the pre-run, and the corresponding lines for the other stages), and `advance_model` copies the stage's values into the active switches at the start of each stage (`src/TEM.cpp:649-656`, `src/TEM.cpp:695-702`, `src/TEM.cpp:760-767`, `src/TEM.cpp:821-828`, `src/TEM.cpp:879-886`). The `ModelData` constructor sets `envmodule`, `bgcmodule`, `dynamic_lai_module`, `dslmodule` and `dsbmodule` to false (`src/ModelData.cpp:167-173`).

| Switch (configuration name) | Getter | Where it is tested | What is removed when it is off |
|---|---|---|---|
| `env` | `get_envmodule()` | `src/Cohort.cpp:377` | All of Sequence 3: the daily loop, the loading of climate into `edall` and `ed`, all canopy, snow and soil physics, and all resets and accumulations of `EnvData`. The monthly and yearly members of `ed` and `edall` keep whatever they held. `cd.beginOfDay` and `cd.endOfDay` are also inside that loop, so the daily dimension copies and the monthly snow means are not updated. |
| `bgc` | `get_bgcmodule()` | `src/Cohort.cpp:395` | All of Sequence 6: both integrations, `prepareIntegration` and `afterIntegration` of vegetation and soil, the year-end carbon-to-nitrogen adjustment, and every reset and accumulation of `BgcData` done by `veg_`, `soil_` and `land_` routines. Still executed: the vegetation and ground dimension updates (Sequences 4 and 5), and `bdall->soil_updatePools` at `src/Cohort.cpp:415`. |
| `nfeed` | `get_nfeed()` | passed at `src/Cohort.cpp:719` and `src/Cohort.cpp:742` | No call is removed from the sequence. Inside the modules the nitrogen feedback computations are gated: the body of `Vegetation_Bgc::deltanfeed` (`src/Vegetation_Bgc.cpp:492`), the nitrogen state derivatives (`src/Vegetation_Bgc.cpp:750`), the nitrogen totals after integration (`src/Vegetation_Bgc.cpp:773-835`), and the whole body of `Soil_Bgc::deltan` (`src/Soil_Bgc.cpp:677`). In the integrator, the negative-pool test and the error test skip the nitrogen variables (`src/Integrator.cpp:653`, `src/Integrator.cpp:664`, `src/Integrator.cpp:694`, `src/Integrator.cpp:787`, `src/Integrator.cpp:919`). |
| `avlnflg` | `get_avlnflg()` | passed at `src/Cohort.cpp:742` | No call is removed. It selects, inside `Soil_Bgc::deltan` and only when `nfeed` is on, how the loss of available nitrogen is computed. On: loss with drainage and surface runoff, bounded by the nitrogen budget (`src/Soil_Bgc.cpp:712-739`). Off: the loss is the budget residual, input minus plant extraction plus net mineralization (`src/Soil_Bgc.cpp:740-744`). |
| `baseline` | `get_baseline()` | passed at `src/Cohort.cpp:743` | No call is removed. Inside `Soil_Bgc::deltan` and only when `nfeed` is on: off sets the organic nitrogen loss to 0 (`src/Soil_Bgc.cpp:746-748`); on computes an organic nitrogen input or loss that moves the soil organic nitrogen toward total soil carbon divided by the parameter `nmincnsoil` (`src/Soil_Bgc.cpp:749-764`). |
| `dsb` | `get_dsbmodule()` | `src/Cohort.cpp:403` | All of Sequence 7. No fire occurs, `cd.yrsdist` and `cd.mthsdist` are never reset, `fd->beginOfYear()` is not called, and `year_fd[midx]` is not refreshed. The same getter also changes the length of the equilibrium stage: when on, the number of equilibrium years is adjusted to end two years before a multiple of the fire return interval (`src/TEM.cpp:706-725`). |
| `dsl` | `get_dslmodule()` | `src/Cohort.cpp:887` | Step 2 of Sequence 5 only: the January update of organic layer thickness from carbon, the moss type assignment, the re-division of soil layers, and the copy of layer carbon back to `bdall`. The rest of Sequence 5 still runs every month. |
| `dyn_lai` | `get_dynamic_lai_module()` | `src/Cohort.cpp:844` | No call is removed. When off, `veg.update_LAI_from_vegc` is false and `Vegetation::updateLai` sets the leaf area index to the static monthly parameter `chtlu->static_lai[currmind][ip]` (`src/Vegetation.cpp:240-241`). When on, the flag takes the value of `md->dynamic_LAI`, read from `model_settings.dynamic_lai` of the configuration (`src/ModelData.cpp:119`), and if that is true the leaf area index is computed from leaf carbon (`src/Vegetation.cpp:243-244`). |

`dyn_lai` is therefore a two-level switch: dynamic leaf area index requires both the per-stage module switch and the global `dynamic_lai` setting to be on. The source comments on this itself: "it would be possible to have the module enabled, but the user has set the config file to use static LAI. Seems funky" (`src/Cohort.cpp:845-848`).

`nfeed`, `avlnflg` and `baseline` are nested: `avlnflg` and `baseline` are read only inside the `if (this->nfeed == 1)` block of `Soil_Bgc::deltan` (`src/Soil_Bgc.cpp:677-765`), so they have no effect in that routine when `nfeed` is off.

## Yearly operations at a glance

Collected from the sequences above, in the order they execute.

| When | Operation | Lines |
|---|---|---|
| January, before the environment | `cd.beginOfYear()`: yearly dimension accumulators reset | `src/Cohort.cpp:371-373` |
| January, start of the environment | `atm_`, `veg_`, `grnd_beginOfYear()` of each active `ed[ip]` and of `edall` | `src/Cohort.cpp:454-458`, `src/Cohort.cpp:467-471` |
| January, ground dimension, if `dsl` | organic layer thickness from carbon, moss type, re-division of layers | `src/Cohort.cpp:887-912` |
| January, start of the biogeochemistry | `veg_`, `soil_`, `land_beginOfYear()` of each active `bd[ip]` and of `bdall` | `src/Cohort.cpp:702-714` |
| January, fire | `fd->beginOfYear()` | `src/Cohort.cpp:773-775` |
| December, last day of the environment | the twelfth `atm_`, `veg_`, `grnd_endOfMonth()` completes the yearly environmental values | `src/Cohort.cpp:673-677`, `src/Cohort.cpp:687-691` |
| December, vegetation biogeochemistry | yearly pools take the December value; carbon-to-nitrogen ratio adjusted | `src/BgcData.cpp:74-88`, `src/Cohort.cpp:724-728` |
| December, soil biogeochemistry and end of month | yearly soil pools and diagnostics take the December value | `src/BgcData.cpp:404-433` |
| December, end of month | `cd.endOfYear()`: `yrsdist` incremented, ten-year queues updated | `src/Cohort.cpp:417-421`, `src/CohortData.cpp:215-249` |
