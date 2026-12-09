**Source pin:** DVM-DOS-TEM commit a0d37bcb (v0.8.4-76-ga0d37bcb)
**Scope:** Reference for 29 output variables of `config/output_spec.csv`: 11 of structure and phenology (leaf area, community type, disturbance age, growing season, layer geometry, horizon thickness), 13 of fire, and 5 of driving data, with the model variable and the line of `src/Runner.cpp` each is written from.
**Last verified:** 2026-11-19

# Reference: structure and phenology, fire, driving data

## How to read an entry

Each entry starts with the row of `config/output_spec.csv`, copied by a script from the file. A switch cell is shown as `(empty)` (available, off), `invalid` (not supported) or `forced` (always on); see [output_system.md](output_system.md), section 2.

Line numbers are of `src/Runner.cpp` unless a file is named. `cohort.cd` is the cohort's structural data, `cohort.ground` the live layer stack, `cohort.fd` the fire data of the current month, `cohort.year_fd[im]` the saved fire data of month `im` of the current year, `cohort.climate` the driving data. "Buffered" and "direct" are the two write styles of [output_system.md](output_system.md), section 4.4; they do not change the values.

## Structure and phenology

### LAI

- **Row of `config/output_spec.csv`:** `LAI`, "Leaf area index"; units `m2/m2`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT (empty); Compartments invalid; Layers invalid.
- **Kind:** state. The monthly value is the model's leaf area index of the month, `cd->m_veg.lai[ip]` (set at src/Vegetation.cpp:241 or 244). The yearly value is the mean of the twelve monthly values for PFTs with cover: `y_veg.lai[ip] += m_veg.lai[ip]/12.` under `m_veg.vegcov[ip]>0.` (src/CohortData.cpp:181-182), zeroed at the start of the year (src/CohortData.cpp:97).
- The pixel total is the plain sum over PFTs with cover; it is not weighted by cover (2810-2813).

| Axes | Written from (monthly; yearly uses `y_veg`) | Expression at | Write at (monthly / yearly) | Style |
|---|---|---|---|---|
| PFT | `cohort.cd.m_veg.lai[ip]` | 2784-2785 | 2793 / 2802 | buffered |
| none (pixel total) | sum over `ip` with `cohort.cd.m_veg.vegcov[ip]>0.` of `cohort.cd.m_veg.lai[ip]` | 2810-2813 | 2822 / 2831 | buffered |

### CMTNUM

- **Row of `config/output_spec.csv`:** `CMTNUM`, "Community Type Number"; units `m`; data type `int`. Switch cells: Yearly (empty); Monthly invalid; Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** an identifier, the number of the community type the pixel runs with. **The units cell is `m`**, which is not a unit of a type number.
- The block does not test the time step (1590-1598). The model warns at start if this output is off and recommends enabling it (src/TEM.cpp:367-381); the developers' tool for calibration outputs enables it yearly (pyddt/src/pyddt/util/outspec.py:409).

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| yearly | `temutil::cmtcode2num(this->cohort.chtlu.cmtcode)` (function at src/TEMUtilityFunctions.cpp:1083) | 1591 | 1596 | buffered |

### YSD

- **Row of `config/output_spec.csv`:** `YSD`, "Years since last disturbance"; units `Years`; data type `int`. Switch cells: Yearly (empty); Monthly invalid; Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** a counter, read when the writer runs after December. It is set to 0 when a fire burns (src/Cohort.cpp:818). The block does not test the time step (6835).

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| yearly | `cohort.cd.yrsdist` | 6835 | 6838 | buffered |

### GROWSTART

- **Row of `config/output_spec.csv`:** `GROWSTART`, "Growing season start day"; units `DOY`; data type `int`. Switch cells: Yearly (empty); Monthly invalid; Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** a day of year. `y_soid.rtdpGSoutput` is assigned the day of year on which the top root zone has been unfrozen for five consecutive days, while no growing season is open (src/EnvData.cpp:616-639). The comment at src/EnvData.cpp:636 calls it "the yearly growstart value for output".
- The block does not test the time step (2296).

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| yearly | `cohort.edall->y_soid.rtdpGSoutput` | 2296 | 2296 | direct |

### GROWEND

- **Row of `config/output_spec.csv`:** `GROWEND`, "Growing season end day"; units `DOY`; data type `int`. Switch cells: Yearly (empty); Monthly invalid; Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** a day of year. `y_soid.rtdpGEoutput` is assigned the day of year on which the top root zone has been frozen for five consecutive days, after a growing season has started (src/EnvData.cpp:641-656).
- The block does not test the time step (2283).

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| yearly | `cohort.edall->y_soid.rtdpGEoutput` | 2283 | 2283 | direct |

### LAYERDEPTH

- **Row of `config/output_spec.csv`:** `LAYERDEPTH`, "Depth from soil surface to top of layer"; units `m`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers forced.
- **Kind:** state. The yearly structure is a copy of the monthly one, made at the end of every month: `y_soil = m_soil` (src/CohortData.cpp:205-206, with the comment "soil: constant within a year, except for the root distribution"). The yearly file therefore holds the layer geometry as of December.
- Use this variable together with `LAYERDZ` and `LAYERTYPE` to interpret any by-layer output: the 22 positions of the `layer` axis are the model's soil layers in order, and their depths and types change as organic horizons grow, shrink or burn.

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| monthly | `cohort.cd.m_soil.z[il]` | 2854 | 2859 | buffered |
| yearly | `cohort.cd.y_soil.z[il]` | 2866 | 2871 | buffered |

### LAYERDZ

- **Row of `config/output_spec.csv`:** `LAYERDZ`, "Soil layer thickness"; units `m`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers forced.
- **Kind:** state, as `LAYERDEPTH`.

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| monthly | `cohort.cd.m_soil.dz[il]` | 2893 | 2898 | buffered |
| yearly | `cohort.cd.y_soil.dz[il]` | 2905 | 2910 | buffered |

### LAYERTYPE

- **Row of `config/output_spec.csv`:** `LAYERTYPE`, "0:moss 1:shlw 2:deep 3:mineral"; units `(none)`; data type `int`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers forced.
- **Kind:** state, as `LAYERDEPTH`. The codes in the description (0 moss, 1 shlw, 2 deep, 3 mineral) are the ones the model tests when it groups layers into horizons (src/BgcData.cpp:355-359; src/EnvData.cpp:497-507).

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| monthly | `cohort.cd.m_soil.type[il]` | 2932 | 2937 | buffered |
| yearly | `cohort.cd.y_soil.type[il]` | 2944 | 2949 | buffered |

### MOSSDZ

- **Row of `config/output_spec.csv`:** `MOSSDZ`, "Moss thickness"; units `m`; data type `double`. Switch cells: Yearly (empty); Monthly invalid; Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** state, read from the live layer stack when the writer runs after December. The block does not test the time step.

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| yearly | sum of `currL->dz` over layers with `currL->isMoss`, from `cohort.ground.toplayer` | 3337-3346 | 3349 | buffered |

### SHLWDZ

- **Row of `config/output_spec.csv`:** `SHLWDZ`, "Fibric horizon thickness"; units `m`; data type `double`. Switch cells: Yearly (empty); Monthly invalid; Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** state, live, as `MOSSDZ`.

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| yearly | sum of `currL->dz` over layers with `currL->isFibric` | 4834-4842 | 4845 | buffered |

### DEEPDZ

- **Row of `config/output_spec.csv`:** `DEEPDZ`, "Amorphous (humic) horizon thickness"; units `m`; data type `double`. Switch cells: Yearly (empty); Monthly invalid; Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** state, live, as `MOSSDZ`.

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| yearly | sum of `currL->dz` over layers with `currL->isHumic` | 1694-1702 | 1705 | buffered |

## Fire

### How the fire data reach the writer

The fire module fills `cohort.fd` during a month in which a fire burns. At the end of every month's fire step, whether or not there was a fire, the cohort copies it and clears it: `year_fd[midx] = *fd; fd->clear();` (src/Cohort.cpp:830-832). `FirData::clear` replaces the vegetation-to-air, vegetation-to-soil, soil-to-air, vegetation-to-dead and soil diagnostic members with freshly constructed ones (src/FireData.cpp:37-43), whose constructors set every field to `UIN_D` (include/fluxes.h:310, 318, 325; include/diagnostics.h:251), which is 0.0 (include/errorcode.h:41). The air-to-soil member is deliberately not cleared, because "it holds the flux value for transferring N back to the soil" (src/FireData.cpp:44-46); it is zeroed when the months since disturbance reach the fire return interval times 12 (src/Cohort.cpp:770-772).

The monthly branches read `cohort.year_fd[month]`, the saved copy. The yearly branches come in two forms:

- **Form A, a sum of the saved months.** The writer adds `cohort.year_fd[im]` over the twelve months. This is the annual total.
- **Form B, a read of `cohort.fd`.** The writer reads the current-month object after it has been cleared.

**Finding on form B.** The yearly writer runs after December's update (src/Runner.cpp:99-116), by which time `cohort.fd` has been cleared. As the code reads, the yearly files of the seven form-B variables (`BURNVEG2AIRN`, `BURNVEG2DEADC`, `BURNVEG2DEADN`, `BURNVEG2SOILABVC`, `BURNVEG2SOILABVN`, `BURNVEG2SOILBLWC`, `BURNVEG2SOILBLWN`) and of `ROLB` hold 0.0 in every year, including fire years. The source hints at the gap for `ROLB`: "TODO. This will not work if there is more than one fire per year" (4769). This wiki did not run the model. **Use the monthly files of these variables and sum them**; the monthly branches read the saved copies and are not affected.

All variables below are zero in months without fire, by the clearing just described, except `BURNAIR2SOILN`.

### BURNVEG2AIRC

- **Row of `config/output_spec.csv`:** `BURNVEG2AIRC`, "Burned vegetation carbon emissions"; units `g/m2/time`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** flux. Yearly is form A, the sum over `MINY` = 12 months (include/timeconst.h:5).

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| monthly | `cohort.year_fd[month].fire_v2a.orgc` | 1381 | 1384 | buffered |
| yearly | sum over `im` of `cohort.year_fd[im].fire_v2a.orgc` | 1390-1392 | 1397 | buffered |

### BURNVEG2AIRN

- **Row of `config/output_spec.csv`:** `BURNVEG2AIRN`, "Burned vegetation nitrogen emissions"; units `g/m2/time`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** flux. **Yearly is form B** (see the finding above).

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| monthly | `cohort.year_fd[month].fire_v2a.orgn` | 1416 | 1416 | direct |
| yearly | `cohort.fd->fire_v2a.orgn` | 1420 | 1420 | direct |

### BURNVEG2DEADC

- **Row of `config/output_spec.csv`:** `BURNVEG2DEADC`, "Burned vegetation carbon to standing dead"; units `g/m2/time`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** flux. **Yearly is form B.**

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| monthly | `cohort.year_fd[month].fire_v2dead.vegC` | 1437 | 1440 | buffered |
| yearly | `cohort.fd->fire_v2dead.vegC` | 1446 | 1449 | buffered |

### BURNVEG2DEADN

- **Row of `config/output_spec.csv`:** `BURNVEG2DEADN`, "Burned vegetation nitrogen to standing dead"; units `g/m2/time`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** flux. **Yearly is form B.**

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| monthly | `cohort.year_fd[month].fire_v2dead.strN` | 1468 | 1468 | direct |
| yearly | `cohort.fd->fire_v2dead.strN` | 1472 | 1472 | direct |

### BURNVEG2SOILABVC

- **Row of `config/output_spec.csv`:** `BURNVEG2SOILABVC`, "Burned aboveground vegetation carbon flux into the soil surface"; units `g/m2/time`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** flux. **Yearly is form B.**

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| monthly | `cohort.year_fd[month].fire_v2soi.abvc` | 1489 | 1492 | buffered |
| yearly | `cohort.fd->fire_v2soi.abvc` | 1498 | 1501 | buffered |

### BURNVEG2SOILABVN

- **Row of `config/output_spec.csv`:** `BURNVEG2SOILABVN`, "Burned aboveground vegetation nitrogen flux into the soil surface"; units `g/m2/time`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** flux. **Yearly is form B.**

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| monthly | `cohort.year_fd[month].fire_v2soi.abvn` | 1520 | 1520 | direct |
| yearly | `cohort.fd->fire_v2soi.abvn` | 1524 | 1524 | direct |

### BURNVEG2SOILBLWC

- **Row of `config/output_spec.csv`:** `BURNVEG2SOILBLWC`, "Burned below-ground (root) vegetation carbon flux into the soil column"; units `g/m2/time`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** flux. **Yearly is form B.**

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| monthly | `cohort.year_fd[month].fire_v2soi.blwc` | 1541 | 1544 | buffered |
| yearly | `cohort.fd->fire_v2soi.blwc` | 1550 | 1553 | buffered |

### BURNVEG2SOILBLWN

- **Row of `config/output_spec.csv`:** `BURNVEG2SOILBLWN`, "Burned below-ground (root) vegetation nitrogen flux into the soil column"; units `g/m2/time`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** flux. **Yearly is form B.**

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| monthly | `cohort.year_fd[month].fire_v2soi.blwn` | 1572 | 1572 | direct |
| yearly | `cohort.fd->fire_v2soi.blwn` | 1576 | 1576 | direct |

### BURNSOIL2AIRC

- **Row of `config/output_spec.csv`:** `BURNSOIL2AIRC`, "Burned soil carbon emissions"; units `g/m2/time`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** flux. Yearly is form A. The by-layer branch is a stub that writes nothing, with the note "By-layer may not be feasible yet" (1273-1276), which agrees with the `invalid` Layers cell.

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| monthly | `cohort.year_fd[month].fire_soi2a.orgc` | 1281 | 1284 | buffered |
| yearly | sum over `im` of `cohort.year_fd[im].fire_soi2a.orgc` | 1289-1293 | 1296 | buffered |

### BURNSOIL2AIRN

- **Row of `config/output_spec.csv`:** `BURNSOIL2AIRN`, "Burned soil nitrogen emissions"; units `g/m2/time`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** flux. Yearly is form A. The by-layer branch is a stub (1315-1317).

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| monthly | `cohort.year_fd[month].fire_soi2a.orgn` | 1322 | 1322 | direct |
| yearly | sum over `im` of `cohort.year_fd[im].fire_soi2a.orgn` | 1326-1328 | 1330 | direct |

### BURNAIR2SOILN

- **Row of `config/output_spec.csv`:** `BURNAIR2SOILN`, "Nitrogen deposit from fire emission"; units `g/m2/time`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** flux. Yearly is form A. This is the one fire member that is not cleared each month (src/FireData.cpp:44-46), so it is non-zero in every month between a fire and the time the months since disturbance reach the return interval times 12 (src/Cohort.cpp:770-772).

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| monthly | `cohort.year_fd[month].fire_a2soi.orgn` | 1249 | 1249 | direct |
| yearly | sum over `im` of `cohort.year_fd[im].fire_a2soi.orgn` | 1253-1255 | 1257 | direct |

### BURNTHICK

- **Row of `config/output_spec.csv`:** `BURNTHICK`, "Soil depth of burn"; units `m`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** a depth per fire. Yearly is form A: the sum of the twelve monthly depths, which is the depth of the one fire when a year has one fire.

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| monthly | `cohort.year_fd[month].fire_soid.burnthick` | 1348 | 1350 | buffered |
| yearly | sum over `im` of `cohort.year_fd[im].fire_soid.burnthick` | 1356-1360 | 1362 | buffered |

### ROLB

- **Row of `config/output_spec.csv`:** `ROLB`, "[CAUTION]Relative organic horizon burned ratio C"; units `g/g`; data type `double`. Switch cells: Yearly (empty); Monthly (empty); Daily invalid; PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** a ratio per fire. The description carries the marker `[CAUTION]`. **Yearly is form B**, with the source's own doubt: "What does yearly ROLB even mean with multiple fires?" (4770).

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| monthly | `cohort.year_fd[month].fire_soid.rolb` | 4765 | 4765 | direct |
| yearly | `cohort.fd->fire_soid.rolb` | 4771 | 4771 | direct |

## Driving data

The five variables are marked `[FOR DEBUGGING]` in their descriptions. They are written from the daily arrays of the climate object, `std::vector<float>` members of 365 values for the current year (include/Climate.h:55-60), which is why their data type is `float`. The source explains why they need no buffer: "the driving data is already holding a year's worth of values and daily outputs are not held for multiple years" (1721-1723). Every daily branch writes `DINY` = 365 values at `day_timestep` when `end_of_year` is true.

These are the inputs after the model's preparation of daily driving data (`prepare_daily_driving_data`, called at src/Runner.cpp:64-77). In the spin-up stage that call is made with `iy%30` (src/Runner.cpp:69-71), so the driving data of spin-up repeat with a period of 30 years.

### DRIVINGTAIR

- **Row of `config/output_spec.csv`:** `DRIVINGTAIR`, "[FOR DEBUGGING]Air temperature driving input"; units `degree_C`; data type `float`. Switch cells: Yearly invalid; Monthly invalid; Daily (empty); PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** daily state. Daily only; the block has no monthly or yearly branch.

| Time step | Written from | Write at | Style |
|---|---|---|---|
| daily | `cohort.climate.tair_d[0]` onward, 365 values | 1839 | once a year |

### DRIVINGNIRR

- **Row of `config/output_spec.csv`:** `DRIVINGNIRR`, "[FOR DEBUGGING]Near-infrared radiation driving input"; units `W/m2`; data type `float`. Switch cells: Yearly invalid; Monthly invalid; Daily (empty); PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** daily state. Daily only.

| Time step | Written from | Write at | Style |
|---|---|---|---|
| daily | `cohort.climate.nirr_d[0]` onward, 365 values | 1726 | once a year |

### DRIVINGVAPO

- **Row of `config/output_spec.csv`:** `DRIVINGVAPO`, "[FOR DEBUGGING]Vapor pressure driving input"; units `hPa`; data type `float`. Switch cells: Yearly invalid; Monthly invalid; Daily (empty); PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** daily state. Daily only.

| Time step | Written from | Write at | Style |
|---|---|---|---|
| daily | `cohort.climate.vapo_d[0]` onward, 365 values | 1861 | once a year |

### DRIVINGRAINFALL

- **Row of `config/output_spec.csv`:** `DRIVINGRAINFALL`, "[FOR DEBUGGING]Rain driving input after precipitation partitioning"; units `mm`; data type `float`. Switch cells: Yearly (empty); Monthly (empty); Daily (empty); PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** flux, summed in the writer. The monthly value adds the month's days starting at `doy = temutil::day_of_year(month, 0)` (1099; function at src/TEMUtilityFunctions.cpp:108-110); the yearly value adds all 365 days.

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| daily | `cohort.climate.rain_d[0]` onward, 365 values | 1747 | 1747 | once a year |
| monthly | sum over `id < dinm` of `cohort.climate.rain_d[doy+id]` | 1752-1756 | 1759 | buffered |
| yearly | sum over `id < DINY` of `cohort.climate.rain_d[id]` | 1765-1769 | 1772 | buffered |

### DRIVINGSNOWFALL

- **Row of `config/output_spec.csv`:** `DRIVINGSNOWFALL`, "[FOR DEBUGGING]Snow driving input after precipitation partitioning"; units `mm`; data type `float`. Switch cells: Yearly (empty); Monthly (empty); Daily (empty); PFT invalid; Compartments invalid; Layers invalid.
- **Kind:** flux, summed in the writer, as `DRIVINGRAINFALL`.

| Time step | Written from | Expression at | Write at | Style |
|---|---|---|---|---|
| daily | `cohort.climate.snow_d[0]` onward, 365 values | 1792 | 1792 | once a year |
| monthly | sum over `id < dinm` of `cohort.climate.snow_d[doy+id]` | 1797-1799 | 1804 | buffered |
| yearly | sum over `id < DINY` of `cohort.climate.snow_d[id]` | 1810-1812 | 1817 | buffered |

## Summary of the fire variables' yearly form

| Variable | Yearly written from | Form |
|---|---|---|
| `BURNVEG2AIRC` | sum of `year_fd[im]` (1390-1392) | A, annual total |
| `BURNSOIL2AIRC` | sum of `year_fd[im]` (1289-1293) | A |
| `BURNSOIL2AIRN` | sum of `year_fd[im]` (1326-1328) | A |
| `BURNAIR2SOILN` | sum of `year_fd[im]` (1253-1255) | A |
| `BURNTHICK` | sum of `year_fd[im]` (1356-1360) | A |
| `BURNVEG2AIRN` | `cohort.fd` (1420) | B, cleared before the write |
| `BURNVEG2DEADC` | `cohort.fd` (1446) | B |
| `BURNVEG2DEADN` | `cohort.fd` (1472) | B |
| `BURNVEG2SOILABVC` | `cohort.fd` (1498) | B |
| `BURNVEG2SOILABVN` | `cohort.fd` (1524) | B |
| `BURNVEG2SOILBLWC` | `cohort.fd` (1550) | B |
| `BURNVEG2SOILBLWN` | `cohort.fd` (1576) | B |
| `ROLB` | `cohort.fd` (4771) | B |

Note the asymmetry inside a pair: the carbon emitted from burned vegetation, `BURNVEG2AIRC`, is an annual total in the yearly file, while its nitrogen twin, `BURNVEG2AIRN`, is read from the cleared object.
