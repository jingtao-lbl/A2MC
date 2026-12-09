**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** Entry page of the output variables topic: what the topic covers, its pages, the findings a user must know first, and an alphabetical list of all 131 output variables of `config/output_spec.csv` linking to the page that documents each.
**Last verified:** 2026-11-19

# Output variables

## What this topic covers

DVM-DOS-TEM has no single history file. A run writes one NetCDF file per output variable and per stage, named `<NAME>_<yearly|monthly|daily>_<stage>.nc`, for the variables switched on in a table, `config/output_spec.csv`. The table has 131 variable rows after its header (132 lines). This topic is the registry of those variables: for each one, the description and units exactly as in the table, the time steps and axes the table allows, the model variable or expression the value is written from with the line of `src/Runner.cpp`, and whether the value is a flux summed over the period or a state.

The files this topic is built from:

| File | Lines | Role |
|---|---|---|
| `config/output_spec.csv` | 132 | The table of output variables |
| `src/ModelData.cpp`, function `create_netCDF_output_files` (295-762) | 468 | Reads the table, creates the empty files |
| `src/Runner.cpp` | 6,847 | The driver of one pixel; `output_netCDF` (1088 to the end) writes every variable |
| `include/Runner.h` | 105 | Declares the writer and its three helpers |
| `include/util_structs.h` | 25 | `struct OutputSpec` |
| `include/OutputHolder.h` | 182 | The buffer of values held between writes |
| `src/OutputEstimate.cpp` | 289 | The output-volume estimate |
| `src/TEM.cpp` (255-407) | | Cleanup of the output directory, file creation per stage, the volume check |
| `src/BgcData.cpp`, `src/EnvData.cpp`, `src/CohortData.cpp` | 437, 968, 250 | Where monthly values become yearly ones |

## Pages

| Page | Contents | Variables |
|---|---|---|
| [output_system.md](output_system.md) | How the table is read and what each cell value means; file names and the stage switches of `config/config.js`; dimensions; when values are written; how a yearly value relates to monthly ones; units; `--max-output-volume`; cleanup of the output directory | none (the system) |
| [ref_carbon.md](ref_carbon.md) | Productivity, respiration, litterfall carbon, vegetation and dead carbon, soil carbon by horizon, by pool and by depth | 28 |
| [ref_nitrogen.md](ref_nitrogen.md) | Soil and vegetation nitrogen pools, uptake, resorption, litterfall nitrogen, mineralization, immobilization, inputs and losses | 18 |
| [ref_water.md](ref_water.md) | Evapotranspiration, runoff, infiltration and drainage, precipitation, snow, water table, soil water content, hydraulic conductivity | 36 |
| [ref_thermal_permafrost.md](ref_thermal_permafrost.md) | Active layer depth, permafrost flag, fronts, soil temperature and thermal conductivity | 20 |
| [ref_structure_fire_driving.md](ref_structure_fire_driving.md) | Leaf area, community type, disturbance age, growing season, layer geometry, horizon thickness; fire fluxes; driving data | 29 |
| [calibration_target_variables.md](calibration_target_variables.md) | The twelve variables the developers' calibration uses, mapped from the names of the targets file | 12 (also documented in the reference pages) |

The five reference pages together document 28 + 18 + 36 + 20 + 29 = 131 variables, each once.

## Read these first

These are the points most likely to cause a wrong reading of an output file. Each is documented with its evidence on the page named.

1. **Only one variable is on as shipped, and equilibrium output is off.** The table switches on `GPP` yearly and nothing else (config/output_spec.csv:31), and `config/config.js` has `output_nc_eq` and `output_nc_sp` at 0 (config/config.js:27-28). See [output_system.md](output_system.md), sections 2.2 and 3.2.
2. **One time step per variable per run.** If more than one of Yearly, Monthly, Daily has text, the finest wins (src/ModelData.cpp:385-405). See [output_system.md](output_system.md), section 2.2.
3. **A yearly flux is the sum of twelve months; a yearly carbon or nitrogen pool is the December value** (src/BgcData.cpp:74-88, 113-147, 403-433). Environmental states are means instead (src/EnvData.cpp:779-828). See [output_system.md](output_system.md), section 5.2.
4. **The cell value `invalid` is a convention, not a lock.** The reader skips it and records nothing (src/ModelData.cpp:367-369). See [output_system.md](output_system.md), section 2.1.
5. **`NDRAIN` is never written.** Its block in the writer is all stubs (src/Runner.cpp:3361-3395). It is the only one of the 131 with no write. See [ref_nitrogen.md](ref_nitrogen.md).
6. **Eight fire variables have a yearly branch that reads an object already cleared**, so their yearly files hold 0.0 as the code reads; their monthly files are sound (src/Cohort.cpp:830-832; src/Runner.cpp:1420). See [ref_structure_fire_driving.md](ref_structure_fire_driving.md).
7. **Daily files of the "direct per month" variables start every month at the first day of the year** as the code reads (src/Runner.cpp:1091-1096). See [output_system.md](output_system.md), section 5.3.
8. **The four `TSOIL...CM` and four `VWC...CM` yearly values are December monthly means**, not annual means (src/EnvData.cpp:895, 940). See [ref_thermal_permafrost.md](ref_thermal_permafrost.md) and [ref_water.md](ref_water.md).
9. **Some unit strings are wrong or placeholders**: `DEADN`, `DWDC`, `DWDN` are pools with a flux unit; `CMTNUM` has `m`; the `VWC...CM` variables have `g/m2`; `NRESORPTION` has `??`; `TRANSPIRATION` keeps `mm/day` at every time step. See [output_system.md](output_system.md), section 6.
10. **`EET` has no data type in the table** and the reader leaves its NetCDF type unset (config/output_spec.csv:28; src/ModelData.cpp:427-439). See [output_system.md](output_system.md), section 2.1.
11. **The writer handles a name the table does not have, `NREQ`** (src/Runner.cpp:3686-3712). See [ref_nitrogen.md](ref_nitrogen.md).
12. **The targets file's NetCDF name for structural nitrogen is `VEGN`; the output variable is `VEGNSTR`.** See [calibration_target_variables.md](calibration_target_variables.md), section 4.

## What was verified, and what was not

Every one of the 131 names of the table is looked up by name in `Runner::output_netCDF`; the list of names in the table and the list of names the writer looks up were compared by script, and the only difference is the extra name `NREQ` in the writer. For 130 names at least one branch calls `output_nc_3dim`, `output_nc_4dim` or `output_nc_5dim`; the exception is `NDRAIN`.

This topic was written from the source alone. The model was not run and no output file was inspected. Statements about what a file would contain where the code looks faulty (items 6 and 7 above, and the dimension question for `FRONTSDEPTH` and `FRONTSTYPE`) are readings of the code and are marked as such where they appear.

## Alphabetical list of all 131 output variables

The columns Y, M, D give the Yearly, Monthly and Daily cells of the table: `-` for an empty cell (available, off), `x` for `invalid`, and the cell's text otherwise. The columns P, C, L give the PFT, Compartments and Layers cells the same way, with `F` for `forced`.

| Variable | Y | M | D | P | C | L | Units | Page |
|---|---|---|---|---|---|---|---|---|
| `ALD` | - | x | x | x | x | x | m | [ref_thermal_permafrost.md](ref_thermal_permafrost.md#ald) |
| `AVLN` | - | - | x | x | x | - | g/m2 | [ref_nitrogen.md](ref_nitrogen.md#avln) |
| `BURNAIR2SOILN` | - | - | x | x | x | x | g/m2/time | [ref_structure_fire_driving.md](ref_structure_fire_driving.md#burnair2soiln) |
| `BURNSOIL2AIRC` | - | - | x | x | x | x | g/m2/time | [ref_structure_fire_driving.md](ref_structure_fire_driving.md#burnsoil2airc) |
| `BURNSOIL2AIRN` | - | - | x | x | x | x | g/m2/time | [ref_structure_fire_driving.md](ref_structure_fire_driving.md#burnsoil2airn) |
| `BURNTHICK` | - | - | x | x | x | x | m | [ref_structure_fire_driving.md](ref_structure_fire_driving.md#burnthick) |
| `BURNVEG2AIRC` | - | - | x | x | x | x | g/m2/time | [ref_structure_fire_driving.md](ref_structure_fire_driving.md#burnveg2airc) |
| `BURNVEG2AIRN` | - | - | x | x | x | x | g/m2/time | [ref_structure_fire_driving.md](ref_structure_fire_driving.md#burnveg2airn) |
| `BURNVEG2DEADC` | - | - | x | x | x | x | g/m2/time | [ref_structure_fire_driving.md](ref_structure_fire_driving.md#burnveg2deadc) |
| `BURNVEG2DEADN` | - | - | x | x | x | x | g/m2/time | [ref_structure_fire_driving.md](ref_structure_fire_driving.md#burnveg2deadn) |
| `BURNVEG2SOILABVC` | - | - | x | x | x | x | g/m2/time | [ref_structure_fire_driving.md](ref_structure_fire_driving.md#burnveg2soilabvc) |
| `BURNVEG2SOILABVN` | - | - | x | x | x | x | g/m2/time | [ref_structure_fire_driving.md](ref_structure_fire_driving.md#burnveg2soilabvn) |
| `BURNVEG2SOILBLWC` | - | - | x | x | x | x | g/m2/time | [ref_structure_fire_driving.md](ref_structure_fire_driving.md#burnveg2soilblwc) |
| `BURNVEG2SOILBLWN` | - | - | x | x | x | x | g/m2/time | [ref_structure_fire_driving.md](ref_structure_fire_driving.md#burnveg2soilblwn) |
| `CMTNUM` | - | x | x | x | x | x | m | [ref_structure_fire_driving.md](ref_structure_fire_driving.md#cmtnum) |
| `DEADC` | - | - | x | x | x | x | g/m2 | [ref_carbon.md](ref_carbon.md#deadc) |
| `DEADN` | - | - | x | x | x | x | g/m2/time | [ref_nitrogen.md](ref_nitrogen.md#deadn) |
| `DEEPC` | - | - | x | x | x | x | g/m2 | [ref_carbon.md](ref_carbon.md#deepc) |
| `DEEPDZ` | - | x | x | x | x | x | m | [ref_structure_fire_driving.md](ref_structure_fire_driving.md#deepdz) |
| `DRIVINGNIRR` | x | x | - | x | x | x | W/m2 | [ref_structure_fire_driving.md](ref_structure_fire_driving.md#drivingnirr) |
| `DRIVINGRAINFALL` | - | - | - | x | x | x | mm | [ref_structure_fire_driving.md](ref_structure_fire_driving.md#drivingrainfall) |
| `DRIVINGSNOWFALL` | - | - | - | x | x | x | mm | [ref_structure_fire_driving.md](ref_structure_fire_driving.md#drivingsnowfall) |
| `DRIVINGTAIR` | x | x | - | x | x | x | degree_C | [ref_structure_fire_driving.md](ref_structure_fire_driving.md#drivingtair) |
| `DRIVINGVAPO` | x | x | - | x | x | x | hPa | [ref_structure_fire_driving.md](ref_structure_fire_driving.md#drivingvapo) |
| `DWDC` | - | - | x | x | x | x | g/m2/time | [ref_carbon.md](ref_carbon.md#dwdc) |
| `DWDN` | - | - | x | x | x | x | g/m2/time | [ref_nitrogen.md](ref_nitrogen.md#dwdn) |
| `EET` | - | - | - | x | x | x | mm/m2/time | [ref_water.md](ref_water.md#eet) |
| `FRONTSDEPTH` | - | - | - | x | x | - | mm | [ref_thermal_permafrost.md](ref_thermal_permafrost.md#frontsdepth) |
| `FRONTSTYPE` | - | - | - | x | x | - |  | [ref_thermal_permafrost.md](ref_thermal_permafrost.md#frontstype) |
| `GPP` | y | - | x | - | - | x | g/m2/time | [ref_carbon.md](ref_carbon.md#gpp) |
| `GROWEND` | - | x | x | x | x | x | DOY | [ref_structure_fire_driving.md](ref_structure_fire_driving.md#growend) |
| `GROWSTART` | - | x | x | x | x | x | DOY | [ref_structure_fire_driving.md](ref_structure_fire_driving.md#growstart) |
| `HKDEEP` | - | - | - | x | x | x | mm/day | [ref_water.md](ref_water.md#hkdeep) |
| `HKLAYER` | - | - | x | x | x | F | mm/day | [ref_water.md](ref_water.md#hklayer) |
| `HKMINEA` | - | - | - | x | x | x | mm/day | [ref_water.md](ref_water.md#hkminea) |
| `HKMINEB` | - | - | - | x | x | x | mm/day | [ref_water.md](ref_water.md#hkmineb) |
| `HKMINEC` | - | - | - | x | x | x | mm/day | [ref_water.md](ref_water.md#hkminec) |
| `HKSHLW` | - | - | - | x | x | x | mm/day | [ref_water.md](ref_water.md#hkshlw) |
| `INGPP` | - | - | x | - | - | x | g/m2/time | [ref_carbon.md](ref_carbon.md#ingpp) |
| `INNPP` | - | - | x | - | - | x | g/m2/time | [ref_carbon.md](ref_carbon.md#innpp) |
| `INNUPTAKE` | - | - | x | - | x | x | g/m2/time | [ref_nitrogen.md](ref_nitrogen.md#innuptake) |
| `IWCLAYER` | - | - | x | x | x | F | m3/m3 | [ref_water.md](ref_water.md#iwclayer) |
| `LAI` | - | - | x | - | x | x | m2/m2 | [ref_structure_fire_driving.md](ref_structure_fire_driving.md#lai) |
| `LAYERDEPTH` | - | - | x | x | x | F | m | [ref_structure_fire_driving.md](ref_structure_fire_driving.md#layerdepth) |
| `LAYERDZ` | - | - | x | x | x | F | m | [ref_structure_fire_driving.md](ref_structure_fire_driving.md#layerdz) |
| `LAYERTYPE` | - | - | x | x | x | F |  | [ref_structure_fire_driving.md](ref_structure_fire_driving.md#layertype) |
| `LFNVC` | - | - | x | x | x | x | g/m2/time | [ref_carbon.md](ref_carbon.md#lfnvc) |
| `LFNVN` | - | - | x | x | x | x | g/m2/time | [ref_nitrogen.md](ref_nitrogen.md#lfnvn) |
| `LFVC` | - | - | x | - | - | x | g/m2/time | [ref_carbon.md](ref_carbon.md#lfvc) |
| `LFVN` | - | - | x | - | - | x | g/m2/time | [ref_nitrogen.md](ref_nitrogen.md#lfvn) |
| `LWCLAYER` | - | - | x | x | x | F | m3/m3 | [ref_water.md](ref_water.md#lwclayer) |
| `MINEC` | - | - | x | x | x | x | g/m2 | [ref_carbon.md](ref_carbon.md#minec) |
| `MOSSDZ` | - | x | x | x | x | x | m | [ref_structure_fire_driving.md](ref_structure_fire_driving.md#mossdz) |
| `NDRAIN` | x | x | x | x | x | x | g/m2/time | [ref_nitrogen.md](ref_nitrogen.md#ndrain) |
| `NETNMIN` | - | - | x | x | x | - | g/m2/time | [ref_nitrogen.md](ref_nitrogen.md#netnmin) |
| `NIMMOB` | - | - | x | x | x | - | g/m2/time | [ref_nitrogen.md](ref_nitrogen.md#nimmob) |
| `NINPUT` | - | - | x | x | x | x | g/m2/time | [ref_nitrogen.md](ref_nitrogen.md#ninput) |
| `NLOST` | - | - | x | x | x | x | g/m2/time | [ref_nitrogen.md](ref_nitrogen.md#nlost) |
| `NPP` | - | - | x | - | - | x | g/m2/time | [ref_carbon.md](ref_carbon.md#npp) |
| `NRESORPTION` | - | - | x | - | - | x | ?? | [ref_nitrogen.md](ref_nitrogen.md#nresorption) |
| `NUPTAKELAB` | - | - | x | - | x | x | g/m2/time | [ref_nitrogen.md](ref_nitrogen.md#nuptakelab) |
| `NUPTAKEST` | - | - | x | - | - | x | g/m2/time | [ref_nitrogen.md](ref_nitrogen.md#nuptakest) |
| `ORGN` | - | - | x | x | x | - | g/m2 | [ref_nitrogen.md](ref_nitrogen.md#orgn) |
| `PERCOLATION` | x | x | - | x | x | F |  | [ref_water.md](ref_water.md#percolation) |
| `PERMAFROST` | - | x | x | x | x | x |  | [ref_thermal_permafrost.md](ref_thermal_permafrost.md#permafrost) |
| `PET` | - | - | - | x | x | x | mm/m2/time | [ref_water.md](ref_water.md#pet) |
| `QDRAINAGE` | - | - | x | x | x | x | mm/time | [ref_water.md](ref_water.md#qdrainage) |
| `QDRAINLAYER` | x | x | - | x | x | F | mm/time | [ref_water.md](ref_water.md#qdrainlayer) |
| `QINFILTRATION` | - | - | x | x | x | x | mm/time | [ref_water.md](ref_water.md#qinfiltration) |
| `QRUNOFF` | - | - | x | x | x | x | mm/time | [ref_water.md](ref_water.md#qrunoff) |
| `RAINFALL` | - | - | x | x | x | x | mm | [ref_water.md](ref_water.md#rainfall) |
| `RECO` | - | - | x | x | x | x | g/m2/time | [ref_carbon.md](ref_carbon.md#reco) |
| `RG` | - | - | x | - | - | x | g/m2/time | [ref_carbon.md](ref_carbon.md#rg) |
| `RHDWD` | - | - | x | x | x | x | g/m2/time | [ref_carbon.md](ref_carbon.md#rhdwd) |
| `RHSOM` | - | - | x | x | x | - | g/m2/time | [ref_carbon.md](ref_carbon.md#rhsom) |
| `RM` | - | - | x | - | - | x | g/m2/time | [ref_carbon.md](ref_carbon.md#rm) |
| `ROLB` | - | - | x | x | x | x | g/g | [ref_structure_fire_driving.md](ref_structure_fire_driving.md#rolb) |
| `ROOTWATERUPTAKE` | x | x | - | x | x | F |  | [ref_water.md](ref_water.md#rootwateruptake) |
| `SHLWC` | - | - | x | x | x | x | g/m2 | [ref_carbon.md](ref_carbon.md#shlwc) |
| `SHLWDZ` | - | x | x | x | x | x | m | [ref_structure_fire_driving.md](ref_structure_fire_driving.md#shlwdz) |
| `SNOWEND` | - | x | x | x | x | x | DOY | [ref_water.md](ref_water.md#snowend) |
| `SNOWFALL` | - | - | x | x | x | x | mm | [ref_water.md](ref_water.md#snowfall) |
| `SNOWLAYERDZ` | - | - | x | x | x | F | m | [ref_water.md](ref_water.md#snowlayerdz) |
| `SNOWLAYERTEMP` | - | - | x | x | x | F | degree_C | [ref_water.md](ref_water.md#snowlayertemp) |
| `SNOWSTART` | - | x | x | x | x | x | DOY | [ref_water.md](ref_water.md#snowstart) |
| `SNOWTHICK` | - | - | - | x | x | x | m | [ref_water.md](ref_water.md#snowthick) |
| `SOC` | - | - | x | x | x | - | g/m2 | [ref_carbon.md](ref_carbon.md#soc) |
| `SOC0TO100CM` | - | - | x | x | x | x | g/m2 | [ref_carbon.md](ref_carbon.md#soc0to100cm) |
| `SOC0TO200CM` | - | - | x | x | x | x | g/m2 | [ref_carbon.md](ref_carbon.md#soc0to200cm) |
| `SOC0TO300CM` | - | - | x | x | x | x | g/m2 | [ref_carbon.md](ref_carbon.md#soc0to300cm) |
| `SOC0TO30CM` | - | - | x | x | x | x | g/m2 | [ref_carbon.md](ref_carbon.md#soc0to30cm) |
| `SOCFROZEN` | - | - | x | x | x | x | g/m2 | [ref_carbon.md](ref_carbon.md#socfrozen) |
| `SOCUNFROZEN` | - | - | x | x | x | x | g/m2 | [ref_carbon.md](ref_carbon.md#socunfrozen) |
| `SOMA` | - | - | x | x | x | - | g/m2 | [ref_carbon.md](ref_carbon.md#soma) |
| `SOMCR` | - | - | x | x | x | - | g/m2 | [ref_carbon.md](ref_carbon.md#somcr) |
| `SOMPR` | - | - | x | x | x | - | g/m2 | [ref_carbon.md](ref_carbon.md#sompr) |
| `SOMRAWC` | - | - | x | x | x | - | g/m2 | [ref_carbon.md](ref_carbon.md#somrawc) |
| `SWE` | - | - | - | x | x | x | kg/m2 | [ref_water.md](ref_water.md#swe) |
| `TCDEEP` | - | - | - | x | x | x | W/m/K | [ref_thermal_permafrost.md](ref_thermal_permafrost.md#tcdeep) |
| `TCLAYER` | - | - | x | x | x | F | W/m/K | [ref_thermal_permafrost.md](ref_thermal_permafrost.md#tclayer) |
| `TCMINEA` | - | - | - | x | x | x | W/m/K | [ref_thermal_permafrost.md](ref_thermal_permafrost.md#tcminea) |
| `TCMINEB` | - | - | - | x | x | x | W/m/K | [ref_thermal_permafrost.md](ref_thermal_permafrost.md#tcmineb) |
| `TCMINEC` | - | - | - | x | x | x | W/m/K | [ref_thermal_permafrost.md](ref_thermal_permafrost.md#tcminec) |
| `TCSHLW` | - | - | - | x | x | x | W/m/K | [ref_thermal_permafrost.md](ref_thermal_permafrost.md#tcshlw) |
| `TDEEP` | - | - | - | x | x | x | degree_C | [ref_thermal_permafrost.md](ref_thermal_permafrost.md#tdeep) |
| `TLAYER` | - | - | x | x | x | F | degree_C | [ref_thermal_permafrost.md](ref_thermal_permafrost.md#tlayer) |
| `TMINEA` | - | - | - | x | x | x | degree_C | [ref_thermal_permafrost.md](ref_thermal_permafrost.md#tminea) |
| `TMINEB` | - | - | - | x | x | x | degree_C | [ref_thermal_permafrost.md](ref_thermal_permafrost.md#tmineb) |
| `TMINEC` | - | - | - | x | x | x | degree_C | [ref_thermal_permafrost.md](ref_thermal_permafrost.md#tminec) |
| `TRANSPIRATION` | - | - | - | x | x | x | mm/day | [ref_water.md](ref_water.md#transpiration) |
| `TSHLW` | - | - | - | x | x | x | degree_C | [ref_thermal_permafrost.md](ref_thermal_permafrost.md#tshlw) |
| `TSOIL100CM` | - | - | x | x | x | x | degree_C | [ref_thermal_permafrost.md](ref_thermal_permafrost.md#tsoil100cm) |
| `TSOIL200CM` | - | - | x | x | x | x | degree_C | [ref_thermal_permafrost.md](ref_thermal_permafrost.md#tsoil200cm) |
| `TSOIL300CM` | - | - | x | x | x | x | degree_C | [ref_thermal_permafrost.md](ref_thermal_permafrost.md#tsoil300cm) |
| `TSOIL30CM` | - | - | x | x | x | x | degree_C | [ref_thermal_permafrost.md](ref_thermal_permafrost.md#tsoil30cm) |
| `VEGC` | - | - | x | - | - | x | g/m2 | [ref_carbon.md](ref_carbon.md#vegc) |
| `VEGNLAB` | - | - | x | x | x | x | g/m2 | [ref_nitrogen.md](ref_nitrogen.md#vegnlab) |
| `VEGNSTR` | - | - | x | - | - | x | g/m2 | [ref_nitrogen.md](ref_nitrogen.md#vegnstr) |
| `VEGNTOT` | - | - | x | x | x | x | g/m2 | [ref_nitrogen.md](ref_nitrogen.md#vegntot) |
| `VWC100CM` | - | - | x | x | x | x | g/m2 | [ref_water.md](ref_water.md#vwc100cm) |
| `VWC200CM` | - | - | x | x | x | x | g/m2 | [ref_water.md](ref_water.md#vwc200cm) |
| `VWC300CM` | - | - | x | x | x | x | g/m2 | [ref_water.md](ref_water.md#vwc300cm) |
| `VWC30CM` | - | - | x | x | x | x | g/m2 | [ref_water.md](ref_water.md#vwc30cm) |
| `VWCDEEP` | - | - | - | x | x | x | m3/m3 | [ref_water.md](ref_water.md#vwcdeep) |
| `VWCLAYER` | - | - | x | x | x | F | m3/m3 | [ref_water.md](ref_water.md#vwclayer) |
| `VWCMINEA` | - | - | - | x | x | x | m3/m3 | [ref_water.md](ref_water.md#vwcminea) |
| `VWCMINEB` | - | - | - | x | x | x | m3/m3 | [ref_water.md](ref_water.md#vwcmineb) |
| `VWCMINEC` | - | - | - | x | x | x | m3/m3 | [ref_water.md](ref_water.md#vwcminec) |
| `VWCSHLW` | - | - | - | x | x | x | m3/m3 | [ref_water.md](ref_water.md#vwcshlw) |
| `WATERTAB` | - | - | - | x | x | x | m | [ref_water.md](ref_water.md#watertab) |
| `YSD` | - | x | x | x | x | x | Years | [ref_structure_fire_driving.md](ref_structure_fire_driving.md#ysd) |
